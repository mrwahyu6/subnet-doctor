# Demo video script (target 2:30, screen recording of a terminal)

Recording: `asciinema rec demo.cast -c "DEMO_PAUSE=2 ./demo.sh --live"` then convert (e.g. `agg demo.cast demo.gif`) or record the screen with OBS. Voice-over text below (English).

| time | screen | voice-over |
|---|---|---|
| 0:00–0:15 | README title | "Bittensor subnets lose money silently: validators fall past the activity cutoff, scoring drifts from consensus, weights get copied, miners don't know why they earn nothing. subnet-doctor turns the metagraph into answers." |
| 0:15–0:50 | `subnet-doctor check -s examples/sn1-finney.json` | "One command, read-only, no wallet. Here is SN1 on finney: health score, summary metrics, and findings — two validators past the activity cutoff, one coldkey earning 60% of miner incentive, and the next deregistration candidates." |
| 0:50–1:15 | Markdown output for SN19 | "On SN19 it found three validators with different coldkeys and identical weight vectors that differ from consensus — a weight-copy signal — and because commit-reveal is off, consensus-mirroring is graded as a warning." |
| 1:15–1:40 | `inspect --uid 85` | "For miners: inspect explains one uid — who weights it, percentile, consensus weight and its position in the deregistration queue." |
| 1:40–2:00 | `--fail-on error` + Prometheus output | "For ops: CI exit codes and Prometheus metrics, so you get a Grafana alert when a validator stops counting or vtrust drops." |
| 2:00–2:20 | live snapshot + diff, testnet check | "Live mode reads finney or testnet through the public RPC; diff shows deregistrations, incentive movers and validators going quiet between tempos." |
| 2:20–2:30 | pytest green, repo URL | "Zero-dependency core, 39 tests, MIT licensed. subnet-doctor — the uptime monitor and linter for Bittensor subnets." |
