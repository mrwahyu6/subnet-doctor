# subnet-doctor

🎬 **Demo & pitch video (2:53):** [watch in browser](https://github.com/mrwahyu6/subnet-doctor/blob/main/docs/demo/subnet-doctor-demo.mp4) · [download from release v0.1.0](https://github.com/mrwahyu6/subnet-doctor/releases/download/v0.1.0/subnet-doctor-demo.mp4)

**Read-only health checks, weight-copy detection, Yuma-style vtrust estimates and snapshot diffs for any Bittensor subnet.**
One command answers the questions subnet owners, validators and miners ask every day:
*Are my validators still counted? Is someone copying weights? Why is my miner not earning? Who is next to be deregistered? What changed since the last tempo?*

- 🔍 **11 checks** (SD001–SD011) with severities, uids and machine-readable data
- 🧮 **Yuma-lite consensus**: stake-weighted median clipping → estimated vtrust per validator
- 🕵️ **Weight-copy detection** that does not cry wolf on winner-take-all subnets and knows about commit-reveal
- 🧑‍🔧 **`inspect`**: explain one miner/validator (who weights it, percentile, dereg queue position)
- 🔁 **`diff` / `watch`**: deregistrations, incentive movers, permit changes, validators going quiet
- 📈 Output as **text, Markdown, JSON, Prometheus**; **CI exit codes** (`--fail-on`, `--min-score`)
- 🔒 **Read-only by design**: no wallet, no keys, no signing, no TAO. Uses the public RPC or a saved snapshot
- 🪶 Core has **zero dependencies**; the bittensor SDK is only needed for live reads

> Hackathon disclosure: subnet-doctor was written from scratch during the 2026 Bittensor Global Hackathon (first commit 6 Dec 2026). It is not a pre-existing project.

## Quickstart

```bash
git clone https://github.com/mrwahyu6/subnet-doctor && cd subnet-doctor
python -m venv .venv && . .venv/bin/activate
pip install -e '.[live,dev]'          # drop "live" for offline-only use

subnet-doctor check --netuid 1                     # live, finney public RPC
subnet-doctor check --netuid 3 --network test      # testnet
subnet-doctor check -s examples/sn19-finney.json   # offline, bundled real snapshot
./demo.sh                                          # 2-minute guided tour (add --live for chain reads)
```

Real output (finney SN19, block 9,658,951):

```text
subnet-doctor · netuid 19 (blockmachine) · finney · block 9658951
health score: 70/100   worst: error

summary:
  neurons                                256
  validators                             15
  validators_setting_weights             10
  miners                                 241
  served_axons                           10
  unique_coldkeys                        199
  max_uids_per_coldkey                   31
  median_validator_weight_age_blocks     381
  miner_incentive_gini                   0.9635
  miner_incentive_hhi                    0.1188
  top_miner_incentive_share              0.199
  validator_stake_nakamoto               2
  mean_estimated_vtrust                  0.8767
  tempo                                  7200
  commit_reveal                          False

✖ [SD001] ERROR: Validators past activity cutoff
    6 permitted validator(s) have not set weights for more than activity_cutoff=7200 blocks; their weights no longer count and they earn no dividends.
    uids: 41, 65, 174, 201, 216, 224
▲ [SD004] WARN: Possible weight copying
    3 validator pair(s) owned by different coldkeys have near-identical weight vectors (cosine >= 0.995) that differ from consensus: one likely copies the other, or they share an operator / weight delegation that is not visible on chain as one coldkey.
    uids: 20, 61, 173
▲ [SD005] WARN: Validators diverging from consensus
    1 validator(s) keep less than 50% of their weight after Yuma-style consensus clipping (estimated vtrust); they lose dividends.
    uids: 65
▲ [SD011] WARN: Validators mirroring consensus
    15 cross-owner validator pair(s) match each other and the consensus almost exactly; commit-reveal is OFF, so these may be copying consensus; consider enabling commit-reveal.
    uids: 67, 103, 124, 202, 221, 241
• [SD008] INFO: Miners receiving no weight
    211 miner(s) past immunity get no weight from any validator (offline, failing the task, or not reachable).
    uids: 0, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13 … (+199)
• [SD009] INFO: Next deregistration candidates
    Lowest pruning scores among miners outside immunity; the next registration replaces one of these: uid 0, uid 2, uid 3, uid 4, uid 5.
    uids: 0, 2, 3, 4, 5
• [SD010] INFO: Earning miners without a served axon
    28 miner(s) earn incentive but advertise no axon; the subnet likely uses an off-chain channel (API, commitments, storage) to deliver work.
    uids: 1, 10, 47, 59, 66, 74, 87, 93, 107, 116, 121, 129 … (+16)
```

## Commands

| command | what it does |
|---|---|
| `snapshot --netuid N [-n test] [-o file]` | save the full subnet state (incl. weights) to a portable JSON file |
| `check (--netuid N \| -s file) [-f text\|md\|json\|prom]` | run every check, print a report with a 0–100 health score |
| `check ... --fail-on warn\|error`, `--min-score 80` | exit code 1 for CI / cron alerting |
| `inspect (--netuid N \| -s file) --uid U \| --hotkey HK` | explain one neuron: role, percentile, backers, estimated vtrust, dereg queue position |
| `diff old.json new.json` | dereg+replaced uids, incentive movers, permit gained/lost, validators that went quiet, stake moves |
| `watch --netuid N --interval S [--prom-file f]` | snapshot + check on a loop; writes Prometheus textfile metrics |

Thresholds are tunable: `--copy-cosine`, `--low-alignment`, `--nakamoto-warn`, `--coldkey-share-warn`, `--stale-warn-tempos`.

## Checks

| code | severity | meaning |
|---|---|---|
| SD001 | error | permitted validator has not set weights for more than `activity_cutoff` blocks — its weights no longer count |
| SD002 | warn | validator weights older than N tempos (default 2) |
| SD003 | warn | staked validator with a permit but no weights on chain |
| SD004 | warn | two validators with **different coldkeys** have near-identical weight vectors that **differ from consensus** (copying, or a hidden shared operator / weight delegation) |
| SD011 | info/warn | cross-owner validators mirroring the consensus exactly; **warn when commit-reveal is off** (copying is cheap), info when on |
| SD005 | warn | validator keeps < 50% of its weight after consensus clipping (estimated vtrust) → loses dividends |
| SD006 | warn | ≤ N coldkeys control > 50% of validator stake (Nakamoto coefficient) |
| SD007 | warn | one coldkey runs several miner uids and earns > 30% of miner incentive |
| SD008 | info | miners outside immunity that no validator weights |
| SD009 | info | next deregistration candidates (lowest pruning score outside immunity) |
| SD010 | info | earning miners with no served axon (off-chain delivery channel) |

Health score = 100 − 15 per error − 5 per warning (floor 0).

### How the estimates work

* **Consensus** (`metrics.yuma_lite_consensus`): for each miner j, `c_j` is the largest weight that at least κ (=0.5) of validator stake assigns to j — the stake-weighted median clip used by Yuma consensus.
* **Estimated vtrust** (`metrics.clipped_alignment`): `Σ_j min(w_ij, c_j) / Σ_j w_ij`, the share of a validator's weight that survives clipping.
* **Copy detection**: cosine similarity between normalized weight vectors of validators with different coldkeys, only for vectors whose *effective* number of targets (1/HHI) ≥ 3, so subnets where everyone weights the same single winner do not trigger false alarms. Pairs similar to consensus are reported separately (SD011) and graded by whether commit-reveal is enabled.

These are transparent approximations for monitoring, not a re-implementation of the on-chain epoch (no bonds/EMA, liquid alpha or Yuma3 specifics).

## Python API

```python
from subnet_doctor import Snapshot, analyze
from subnet_doctor.fetch import fetch_snapshot, from_legacy_metagraph
from subnet_doctor.analyze import inspect_neuron, Thresholds

snap = fetch_snapshot(1, "finney")                 # bittensor SDK >= 11, read-only
# snap = from_legacy_metagraph(bt.metagraph(1, lite=False))   # classic SDK object
report = analyze(snap, Thresholds(copy_cosine=0.99))
print(report.health_score, [f.code for f in report.findings])
print(inspect_neuron(snap, uid_or_hotkey))
```

Every check is a pure function `Ctx -> list[Finding]` in `subnet_doctor/analyze.py`; append your own to `CHECKS`.
Snapshots are plain JSON (`schema_version: 1`), so any indexer or local chain can feed the same checks.

## Integrations

* GitHub Actions hourly health gate: [`docs/ci/github-action-example.yml`](docs/ci/github-action-example.yml)
* Prometheus/Grafana alerts: [`docs/ci/prometheus-textfile.md`](docs/ci/prometheus-textfile.md)

## Tests

```bash
pytest            # offline unit + real-snapshot tests
pytest -m live    # also reads testnet through the public RPC
```

## Limitations

* With commit-reveal enabled, on-chain weights are the last *revealed* weights, so freshness and copy checks lag by the reveal period.
* `stake` is the chain's total stake for the hotkey on that subnet as returned by the SDK; units follow the SDK (alpha-denominated).
* Live reads depend on the public RPC (`entrypoint-finney` / test); the tool retries with backoff.

## License

MIT
