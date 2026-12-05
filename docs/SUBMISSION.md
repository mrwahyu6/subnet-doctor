# HackQuest submission — 2026 Bittensor Global Hackathon

**Track:** Track 2 — Bittensor Developer Tools & Infrastructure (sub-areas: Monitoring and analytics; Testnet explorers and debugging; Performance evaluation)

**Project name:** subnet-doctor

**Tagline (≤ 1 line):** Read-only health checks, weight-copy detection, Yuma-style vtrust estimates and diffs for any Bittensor subnet — from your terminal, CI or Grafana.

## Short description (for the form)
subnet-doctor is an open-source CLI and Python library that reads a subnet's metagraph (live via the bittensor SDK or from a saved snapshot) and runs 11 checks: validators past the activity cutoff or with stale weights, permitted validators without weights, cross-owner weight copying (aware of commit-reveal and winner-take-all subnets), validators diverging from a Yuma-style stake-weighted consensus (estimated vtrust), validator-stake and miner-incentive centralization, unweighted miners and the next deregistration candidates. It explains individual neurons (`inspect`), diffs snapshots between tempos, and outputs text, Markdown, JSON or Prometheus metrics with CI exit codes. It never needs a wallet or keys.

## Problem
Subnet owners, validators and miners lose emissions silently: a crashed validator drops past `activity_cutoff`, scoring drifts from consensus and gets clipped, weight copiers free-ride, and miners can't see why they earn nothing or when they will be deregistered. Today this requires custom notebooks or eyeballing dashboards that don't alert, explain or gate CI.

## Solution
- `subnet-doctor check --netuid N` → health score + findings with severity, uids and data
- `subnet-doctor inspect --uid U` → who weights this neuron, percentile, estimated vtrust, dereg queue position
- `subnet-doctor diff a.json b.json` / `watch` → deregistrations, incentive movers, permit changes, validators going quiet; Prometheus textfile
- `--fail-on error` / `--min-score` → CI and cron gates; ready GitHub Action + Grafana alert rules

## How it uses Bittensor
- Reads chain state through the official bittensor SDK (≥ 11): `Subtensor.subnets.metagraph()` for neuron/subnet fields (tempo, activity_cutoff, immunity_period, commit-reveal) and `Subtensor.neurons.all(lite=False)` for the weight matrix and validator trust. Works on finney, testnet, local chains or any `ws://` endpoint.
- Re-implements the core of Yuma consensus transparently (stake-weighted κ-quantile clipping) to estimate vtrust and consensus weights per miner.
- Converts classic `bt.metagraph` objects too (`from_legacy_metagraph`), so existing notebooks can reuse every check.
- Validated on real data: bundled snapshots of finney SN1, SN19, SN64 and testnet SN3 (findings include validators past cutoff, a 3-validator identical-weights cluster with different coldkeys on SN19, and one coldkey earning 60% of SN1 miner incentive).

## Technical quality
- Pure-Python core with zero dependencies; checks are pure functions over a versioned JSON snapshot schema.
- 39 offline tests (metrics, every check, diff, renderers, CLI exit codes, SDK adapters with fakes, real-chain snapshots) + 1 live testnet test.
- Retries with backoff for RPC hiccups; clear errors and exit codes (0 ok / 1 findings / 2 error).
- Security: read-only; no wallet, keys or signing anywhere in the code path.

## Pre-existing work disclosure
None. Written from scratch during the hackathon; first commit 6 Dec 2026.

## Links
- GitHub repo: https://github.com/mrwahyu6/subnet-doctor
- Demo video: https://github.com/mrwahyu6/subnet-doctor/blob/main/docs/demo/subnet-doctor-demo.mp4 (also release asset: https://github.com/mrwahyu6/subnet-doctor/releases/download/v0.1.0/subnet-doctor-demo.mp4)
- Pitch / go-to-market: docs/pitch.md in the repo (https://github.com/mrwahyu6/subnet-doctor/blob/main/docs/pitch.md)
- Team: <PLACEHOLDER — HackQuest profile>
