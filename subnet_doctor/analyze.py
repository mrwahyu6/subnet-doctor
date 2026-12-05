"""Health checks. Each check is a small pure function: Snapshot -> list[Finding]."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from . import metrics as M
from .model import Neuron, Snapshot

SEVERITY_ORDER = {"info": 0, "warn": 1, "error": 2}
SEVERITY_PENALTY = {"info": 0, "warn": 5, "error": 15}


@dataclass
class Finding:
    code: str
    severity: str  # info | warn | error
    title: str
    detail: str
    uids: list[int] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Thresholds:
    stale_warn_tempos: float = 2.0  # validator weights older than N tempos -> warn
    copy_cosine: float = 0.995  # pairwise weight similarity that looks copied
    copy_min_targets: int = 3  # ignore trivial weight vectors (e.g. all to uid 0)
    low_alignment: float = 0.5  # estimated vtrust below this -> warn
    nakamoto_warn: int = 1  # warn when <= N coldkeys hold >50% of validator stake
    coldkey_share_warn: float = 0.30  # one coldkey holding > X of miner incentive
    dereg_candidates: int = 5  # how many dereg candidates to list
    kappa: float = 0.5


@dataclass
class Report:
    netuid: int
    network: str
    block: int
    name: str
    health_score: int
    summary: dict[str, Any]
    findings: list[Finding]
    consensus: dict[int, float] = field(default_factory=dict)
    alignment: dict[int, float] = field(default_factory=dict)

    def worst(self) -> str:
        if not self.findings:
            return "ok"
        return max(self.findings, key=lambda f: SEVERITY_ORDER[f.severity]).severity

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["consensus"] = {str(k): round(v, 6) for k, v in self.consensus.items()}
        d["alignment"] = {str(k): round(v, 4) for k, v in self.alignment.items()}
        return d


# ---------------------------------------------------------------- context
@dataclass
class Ctx:
    snap: Snapshot
    th: Thresholds
    validators: list[Neuron]
    miners: list[Neuron]
    vweights: dict[int, dict[int, float]]
    vstake: dict[int, float]
    consensus: dict[int, float]
    alignment: dict[int, float]


def _build_ctx(snap: Snapshot, th: Thresholds) -> Ctx:
    validators = [n for n in snap.neurons if n.validator_permit]
    vuids = {n.uid for n in validators}
    miners = [n for n in snap.neurons if n.uid not in vuids]
    vweights = {n.uid: M.normalize(n.weights) for n in validators if n.weights}
    vstake = {n.uid: n.stake for n in validators}
    cons = M.yuma_lite_consensus(vweights, vstake, th.kappa)
    align = {u: M.clipped_alignment(w, cons) for u, w in vweights.items()}
    return Ctx(snap, th, validators, miners, vweights, vstake, cons, align)


def _short(hk: str) -> str:
    return hk[:6] + "…" + hk[-4:] if len(hk) > 12 else hk


# ---------------------------------------------------------------- checks
def check_stale_validators(c: Ctx) -> list[Finding]:
    out = []
    cutoff = c.snap.activity_cutoff
    warn_after = int(c.th.stale_warn_tempos * max(1, c.snap.tempo))
    dead, slow = [], []
    for n in c.validators:
        age = c.snap.block - n.last_update
        if age > cutoff:
            dead.append((n.uid, age))
        elif age > warn_after:
            slow.append((n.uid, age))
    if dead:
        out.append(Finding(
            "SD001", "error", "Validators past activity cutoff",
            f"{len(dead)} permitted validator(s) have not set weights for more than activity_cutoff="
            f"{cutoff} blocks; their weights no longer count and they earn no dividends.",
            [u for u, _ in dead], {"blocks_since_update": dict(dead)}))
    if slow:
        out.append(Finding(
            "SD002", "warn", "Validators with stale weights",
            f"{len(slow)} validator(s) last set weights more than {c.th.stale_warn_tempos:g} tempos "
            f"({warn_after} blocks) ago.",
            [u for u, _ in slow], {"blocks_since_update": dict(slow)}))
    return out


def check_validators_without_weights(c: Ctx) -> list[Finding]:
    cutoff = c.snap.activity_cutoff
    empty = [n.uid for n in c.validators
             if not n.weights and n.stake > 0 and c.snap.block - n.last_update <= cutoff]
    if not empty:
        return []
    return [Finding("SD003", "warn", "Permitted validators with no weights",
                    f"{len(empty)} staked validator(s) hold a permit but have no weights on chain "
                    "(not validating, or weights still sealed by commit-reveal).", empty)]


def check_weight_copying(c: Ctx) -> list[Finding]:
    """Flag validator pairs (different coldkeys) with near-identical weights.

    Concentrated vectors (everyone weights the same 1-2 winners) are naturally
    similar, so we require an *effective* number of targets >= copy_min_targets.
    Pairs that also match the current consensus are classic "consensus copying":
    a warning when commit-reveal is off (copying is cheap and profitable), only
    informational when commit-reveal is on (copiers would only see stale weights).
    """
    by_uid = c.snap.by_uid()
    items = [(u, w) for u, w in c.vweights.items() if M.effective_count(w) >= c.th.copy_min_targets]
    cons_sim = {u: M.cosine(w, c.consensus) for u, w in items}
    suspicious, consensus_like = [], []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            (ua, wa), (ub, wb) = items[i], items[j]
            if by_uid[ua].coldkey == by_uid[ub].coldkey:
                continue  # same owner running several validators is not copying
            s = M.cosine(wa, wb)
            if s < c.th.copy_cosine:
                continue
            pair = (ua, ub, round(s, 5))
            if cons_sim[ua] >= c.th.copy_cosine and cons_sim[ub] >= c.th.copy_cosine:
                consensus_like.append(pair)
            else:
                suspicious.append(pair)
    out = []
    if suspicious:
        out.append(Finding(
            "SD004", "warn", "Possible weight copying",
            f"{len(suspicious)} validator pair(s) owned by different coldkeys have near-identical weight vectors "
            f"(cosine >= {c.th.copy_cosine}) that differ from consensus: one likely copies the other, or they share "
            "an operator / weight delegation that is not visible on chain as one coldkey.",
            sorted({u for p in suspicious for u in p[:2]}), {"pairs": suspicious}))
    if consensus_like:
        sev = "info" if c.snap.commit_reveal else "warn"
        why = ("commit-reveal is on, so copying the live consensus is not possible; likely honest identical scoring"
               if c.snap.commit_reveal else
               "commit-reveal is OFF, so these may be copying consensus; consider enabling commit-reveal")
        out.append(Finding(
            "SD011", sev, "Validators mirroring consensus",
            f"{len(consensus_like)} cross-owner validator pair(s) match each other and the consensus almost "
            f"exactly; {why}.",
            sorted({u for p in consensus_like for u in p[:2]}), {"pairs": consensus_like}))
    return out


def check_alignment(c: Ctx) -> list[Finding]:
    low = {u: round(a, 3) for u, a in c.alignment.items() if a < c.th.low_alignment and c.vstake.get(u, 0) > 0}
    if not low:
        return []
    return [Finding("SD005", "warn", "Validators diverging from consensus",
                    f"{len(low)} validator(s) keep less than {c.th.low_alignment:.0%} of their weight after "
                    "Yuma-style consensus clipping (estimated vtrust); they lose dividends.",
                    sorted(low), {"estimated_vtrust": low})]


def check_stake_concentration(c: Ctx) -> list[Finding]:
    stakes = [s for s in c.vstake.values() if s > 0]
    if len(stakes) < 2:
        return []
    # group by coldkey: one owner with many validators is one entity
    by_ck: dict[str, float] = defaultdict(float)
    for n in c.validators:
        by_ck[n.coldkey] += n.stake
    nk = M.nakamoto(by_ck.values(), 0.5)
    if nk <= c.th.nakamoto_warn:
        return [Finding("SD006", "warn", "Validator stake is highly concentrated",
                        f"{nk} coldkey(s) control more than 50% of validator stake, so they alone set "
                        "consensus (Nakamoto coefficient).", data={"nakamoto": nk})]
    return []


def check_coldkey_clusters(c: Ctx) -> list[Finding]:
    inc_by_ck: dict[str, float] = defaultdict(float)
    uids_by_ck: dict[str, list[int]] = defaultdict(list)
    for n in c.miners:
        inc_by_ck[n.coldkey] += n.incentive
        uids_by_ck[n.coldkey].append(n.uid)
    total = sum(inc_by_ck.values())
    if total <= 0:
        return []
    out = []
    for ck, inc in sorted(inc_by_ck.items(), key=lambda kv: -kv[1]):
        share = inc / total
        if share > c.th.coldkey_share_warn and len(uids_by_ck[ck]) > 1:
            out.append(Finding("SD007", "warn", "One coldkey dominates miner incentive",
                               f"Coldkey {_short(ck)} runs {len(uids_by_ck[ck])} miner uids and earns "
                               f"{share:.0%} of all miner incentive.",
                               sorted(uids_by_ck[ck]), {"coldkey": ck, "share": round(share, 4)}))
    return out


def check_unweighted_miners(c: Ctx) -> list[Finding]:
    if not c.vweights:
        return []
    weighted = set()
    for w in c.vweights.values():
        weighted.update(w.keys())
    blk = c.snap.block
    ignored = [n.uid for n in c.miners if n.uid not in weighted
               and blk - n.block_at_registration > c.snap.immunity_period]
    if not ignored:
        return []
    return [Finding("SD008", "info", "Miners receiving no weight",
                    f"{len(ignored)} miner(s) past immunity get no weight from any validator "
                    "(offline, failing the task, or not reachable).", sorted(ignored))]


def check_dereg_candidates(c: Ctx) -> list[Finding]:
    blk = c.snap.block
    exposed = [n for n in c.miners if blk - n.block_at_registration > c.snap.immunity_period]
    if not exposed:
        return []
    exposed.sort(key=lambda n: (n.pruning_score, n.incentive, n.uid))
    top = exposed[: c.th.dereg_candidates]
    return [Finding("SD009", "info", "Next deregistration candidates",
                    "Lowest pruning scores among miners outside immunity; the next registration "
                    "replaces one of these: " + ", ".join(f"uid {n.uid}" for n in top) + ".",
                    [n.uid for n in top])]


def check_unserved(c: Ctx) -> list[Finding]:
    earning = [n.uid for n in c.miners if n.incentive > 0 and not n.axon]
    if not earning:
        return []
    return [Finding("SD010", "info", "Earning miners without a served axon",
                    f"{len(earning)} miner(s) earn incentive but advertise no axon; the subnet likely "
                    "uses an off-chain channel (API, commitments, storage) to deliver work.", earning)]


CHECKS: list[Callable[[Ctx], list[Finding]]] = [
    check_stale_validators,
    check_validators_without_weights,
    check_weight_copying,
    check_alignment,
    check_stake_concentration,
    check_coldkey_clusters,
    check_unweighted_miners,
    check_dereg_candidates,
    check_unserved,
]


def analyze(snap: Snapshot, th: Thresholds | None = None) -> Report:
    th = th or Thresholds()
    c = _build_ctx(snap, th)
    findings: list[Finding] = []
    for chk in CHECKS:
        findings.extend(chk(c))
    findings.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.code))

    blk = snap.block
    miner_inc = [n.incentive for n in c.miners]
    ages = sorted(blk - n.last_update for n in c.validators if n.weights)
    served = sum(1 for n in snap.neurons if n.axon)
    ck_counts = Counter(n.coldkey for n in snap.neurons)
    summary = {
        "neurons": len(snap.neurons),
        "validators": len(c.validators),
        "validators_setting_weights": len(c.vweights),
        "miners": len(c.miners),
        "served_axons": served,
        "unique_coldkeys": len(ck_counts),
        "max_uids_per_coldkey": max(ck_counts.values()) if ck_counts else 0,
        "median_validator_weight_age_blocks": ages[len(ages) // 2] if ages else None,
        "miner_incentive_gini": round(M.gini(miner_inc), 4),
        "miner_incentive_hhi": round(M.hhi(miner_inc), 4),
        "top_miner_incentive_share": round(max(miner_inc) / sum(miner_inc), 4) if sum(miner_inc) > 0 else 0.0,
        "validator_stake_nakamoto": M.nakamoto(c.vstake.values()),
        "mean_estimated_vtrust": round(sum(c.alignment.values()) / len(c.alignment), 4) if c.alignment else None,
        "tempo": snap.tempo,
        "commit_reveal": snap.commit_reveal,
    }
    score = max(0, 100 - sum(SEVERITY_PENALTY[f.severity] for f in findings))
    return Report(snap.netuid, snap.network, blk, snap.name, score, summary, findings, c.consensus, c.alignment)


# ---------------------------------------------------------------- per-neuron
def inspect_neuron(snap: Snapshot, key: str | int, th: Thresholds | None = None) -> dict[str, Any]:
    """Explain one neuron: where it ranks, who weights it, how close it is to deregistration."""
    th = th or Thresholds()
    c = _build_ctx(snap, th)
    n = None
    if isinstance(key, int) or (isinstance(key, str) and key.isdigit()):
        n = snap.by_uid().get(int(key))
    else:
        n = snap.by_hotkey().get(key)
    if n is None:
        raise KeyError(f"neuron {key!r} not found on netuid {snap.netuid}")
    blk = snap.block
    out: dict[str, Any] = {
        "uid": n.uid, "hotkey": n.hotkey, "coldkey": n.coldkey,
        "role": "validator" if n.validator_permit else "miner",
        "stake": n.stake, "incentive": n.incentive, "dividends": n.dividends, "emission": n.emission,
        "blocks_since_registration": blk - n.block_at_registration,
        "immune": blk - n.block_at_registration <= snap.immunity_period,
        "blocks_since_weight_update": blk - n.last_update,
        "axon": n.axon,
    }
    if n.validator_permit:
        out["estimated_vtrust"] = round(c.alignment.get(n.uid, 0.0), 4)
        out["weights_set"] = len(n.weights)
        out["past_activity_cutoff"] = blk - n.last_update > snap.activity_cutoff
    else:
        inc = [m.incentive for m in c.miners]
        out["incentive_percentile"] = round(M.percentile_rank(n.incentive, inc), 4)
        backers = []
        for v in c.validators:
            w = c.vweights.get(v.uid, {}).get(n.uid, 0.0)
            if w > 0:
                backers.append({"uid": v.uid, "hotkey": v.hotkey, "stake": v.stake, "weight": round(w, 6)})
        backers.sort(key=lambda b: -b["stake"])
        out["weighted_by_validators"] = backers
        total_vstake = sum(c.vstake.values()) or 1.0
        out["stake_share_weighting_me"] = round(sum(b["stake"] for b in backers) / total_vstake, 4)
        out["consensus_weight"] = round(c.consensus.get(n.uid, 0.0), 6)
        exposed = sorted((m for m in c.miners if blk - m.block_at_registration > snap.immunity_period),
                         key=lambda m: (m.pruning_score, m.incentive, m.uid))
        pos = next((i for i, m in enumerate(exposed) if m.uid == n.uid), None)
        out["dereg_queue_position"] = None if pos is None else pos + 1  # 1 = next to be replaced
    return out
