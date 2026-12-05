"""Compare two snapshots of the same subnet (e.g. one per tempo from cron)."""

from __future__ import annotations

from typing import Any

from .model import Snapshot


def diff(old: Snapshot, new: Snapshot, top: int = 10) -> dict[str, Any]:
    if old.netuid != new.netuid:
        raise ValueError(f"netuid mismatch: {old.netuid} vs {new.netuid}")
    if new.block < old.block:
        old, new = new, old
    o, n = old.by_uid(), new.by_uid()
    replaced = []  # uid kept, hotkey changed => deregistered + new registration
    for uid in sorted(set(o) & set(n)):
        if o[uid].hotkey != n[uid].hotkey:
            replaced.append({"uid": uid, "old_hotkey": o[uid].hotkey, "new_hotkey": n[uid].hotkey})
    added = sorted(set(n) - set(o))
    removed = sorted(set(o) - set(n))

    movers = []
    for uid in set(o) & set(n):
        if o[uid].hotkey != n[uid].hotkey:
            continue
        d = n[uid].incentive - o[uid].incentive
        if abs(d) > 1e-9:
            movers.append({"uid": uid, "hotkey": n[uid].hotkey, "old": round(o[uid].incentive, 6),
                           "new": round(n[uid].incentive, 6), "delta": round(d, 6)})
    movers.sort(key=lambda m: -abs(m["delta"]))

    permit_gained = sorted(u for u in set(o) & set(n)
                           if n[u].validator_permit and not o[u].validator_permit and o[u].hotkey == n[u].hotkey)
    permit_lost = sorted(u for u in set(o) & set(n)
                         if o[u].validator_permit and not n[u].validator_permit and o[u].hotkey == n[u].hotkey)
    stale_after = 2 * new.tempo  # fresh in `old`, stale in `new`
    went_quiet = sorted(u for u in set(o) & set(n)
                        if n[u].validator_permit and o[u].hotkey == n[u].hotkey
                        and old.block - o[u].last_update <= stale_after
                        and new.block - n[u].last_update > stale_after)
    stake_moves = []
    for uid in set(o) & set(n):
        if o[uid].hotkey == n[uid].hotkey and abs(n[uid].stake - o[uid].stake) > 0:
            stake_moves.append({"uid": uid, "delta": round(n[uid].stake - o[uid].stake, 4)})
    stake_moves.sort(key=lambda s: -abs(s["delta"]))
    return {
        "netuid": new.netuid,
        "from_block": old.block,
        "to_block": new.block,
        "blocks": new.block - old.block,
        "deregistered_and_replaced": replaced,
        "uids_added": added,
        "uids_removed": removed,
        "incentive_movers": movers[:top],
        "validator_permit_gained": permit_gained,
        "validator_permit_lost": permit_lost,
        "validators_went_quiet": went_quiet,
        "largest_stake_changes": stake_moves[:top],
    }
