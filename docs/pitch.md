# subnet-doctor — one-page pitch & go-to-market

**One line:** `subnet-doctor` is the "lint + uptime monitor" for Bittensor subnets: a read-only CLI/SDK that turns raw metagraph state into actionable findings (dead validators, weight copying, low vtrust, stake/miner centralization, dereg risk) with CI exit codes and Prometheus metrics.

## Problem
Bittensor has 128+ subnets, each with up to 256 neurons. Subnet owners, validators and miners lose money silently:
- a validator crashes and drops past `activity_cutoff` → zero dividends until someone notices;
- a validator's scoring drifts from consensus → clipped weights, lower vtrust and dividends;
- weight copiers free-ride on honest validators; owners have no simple way to see it;
- miners don't know *why* they earn nothing or how close they are to deregistration.
Today this needs custom notebooks against the SDK, or eyeballing explorer dashboards that do not alert, do not explain and cannot gate CI.

## Solution
- `check`: 11 checks with severities, uids and a 0–100 health score; text/Markdown/JSON/Prometheus.
- `inspect`: per-neuron explanation (who weights you, percentile, estimated vtrust, dereg queue).
- `diff` / `watch`: what changed between tempos; continuous monitoring with alerts.
- Pure-Python, zero-dependency core; pluggable data sources (SDK ≥ 11, classic metagraph, JSON).
- Read-only: no keys, no signing — safe to run anywhere, including CI.

## Users (initial target)
1. **Subnet owners/teams** (~128 subnets): health gate in CI, Discord/Grafana alerts, copy detection evidence before tuning commit-reveal.
2. **Validators** (multi-subnet operators): one alert when any of their hotkeys goes stale or loses vtrust.
3. **Miners**: "why am I not earning?" in one command.
4. **Analysts/dashboards** (taostats-like sites, researchers): importable library and JSON schema.

## Distribution
- Open source (MIT) on GitHub + PyPI (`pip install subnet-doctor`).
- Ready-made GitHub Action and Grafana alert rules (in `docs/ci`).
- Share reports in subnet Discords and the Bittensor dev community; propose as a reference tool in docs for new subnet owners.

## Sustainability / monetization (post-hackathon)
- Free OSS CLI forever.
- Hosted "subnet-doctor cloud": watches all subnets every tempo, Discord/Telegram/webhook alerts per hotkey, history and weekly reports — subscription for validators/subnet teams (paid in TAO or fiat).
- Paid audits: incentive-mechanism health reviews for new subnets before mainnet launch.

## Roadmap
- v0.2: per-mechanism (mechid) support, child-key awareness, Discord/Telegram notifier, history store (SQLite).
- v0.3: full epoch replay (bonds/EMA, liquid alpha) for exact dividend forecasts; web dashboard.
- v0.4: plugin checks contributed by subnet owners (subnet-specific invariants).
