#!/usr/bin/env bash
# subnet-doctor demo: ~2 minutes, read-only, no wallet, no TAO.
# Usage: ./demo.sh          (offline, uses bundled real-chain snapshots)
#        ./demo.sh --live   (also reads finney + testnet through the public RPC)
set -euo pipefail
cd "$(dirname "$0")"
say() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; sleep "${DEMO_PAUSE:-1}"; }

say "1. Health check of SN1 from a real finney snapshot"
subnet-doctor check -s examples/sn1-finney.json

say "2. SN19 as Markdown (paste into Discord / GitHub issues)"
subnet-doctor check -s examples/sn19-finney.json -f md | head -30

say "3. Why is my miner not earning? Explain one uid"
subnet-doctor inspect -s examples/sn1-finney.json --uid 85

say "4. CI gate: fail the pipeline if any error-level finding exists"
if subnet-doctor check -s examples/sn3-test.json --fail-on error > /dev/null; then echo "exit 0 (healthy)"; else echo "exit $? -> pipeline would fail"; fi

say "5. Prometheus metrics for Grafana alerts"
subnet-doctor check -s examples/sn64-finney.json -f prom | head -15

if [[ "${1:-}" == "--live" ]]; then
  say "6. Live: snapshot SN1 twice and diff (public RPC)"
  subnet-doctor snapshot --netuid 1 -o /tmp/sd-a.json
  sleep 24
  subnet-doctor snapshot --netuid 1 -o /tmp/sd-b.json
  subnet-doctor diff /tmp/sd-a.json /tmp/sd-b.json
  say "7. Live testnet check"
  subnet-doctor check --netuid 3 --network test | head -25
fi
say "done"
