"""Command line entry point: `subnet-doctor`."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import __version__, report
from .analyze import SEVERITY_ORDER, Thresholds, analyze, inspect_neuron
from .diff import diff
from .fetch import FetchError, fetch_snapshot
from .model import Snapshot

EXIT_OK, EXIT_FINDINGS, EXIT_ERROR = 0, 1, 2


def _source(a: argparse.Namespace) -> Snapshot:
    if getattr(a, "snapshot", None):
        return Snapshot.load(a.snapshot)
    if getattr(a, "netuid", None) is None:
        raise SystemExit("error: give --netuid N (live) or --snapshot FILE (offline)")
    return fetch_snapshot(a.netuid, a.network)


def _add_source(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("data source")
    g.add_argument("--netuid", type=int, help="subnet to read live from chain")
    g.add_argument("--network", "-n", default="finney", help="finney | test | local | ws://… (default finney)")
    g.add_argument("--snapshot", "-s", help="read a saved snapshot JSON instead of the chain")


def _thresholds(a: argparse.Namespace) -> Thresholds:
    th = Thresholds()
    for k in ("copy_cosine", "low_alignment", "nakamoto_warn", "coldkey_share_warn", "stale_warn_tempos"):
        v = getattr(a, k, None)
        if v is not None:
            setattr(th, k, v)
    return th


def cmd_snapshot(a: argparse.Namespace) -> int:
    snap = fetch_snapshot(a.netuid, a.network)
    out = a.output or f"sn{a.netuid}-{a.network}-{snap.block}.json"
    snap.save(out)
    print(f"saved {len(snap.neurons)} neurons of netuid {a.netuid} at block {snap.block} -> {out}")
    return EXIT_OK


def cmd_check(a: argparse.Namespace) -> int:
    r = analyze(_source(a), _thresholds(a))
    render = {"text": report.text, "md": report.markdown, "json": report.as_json, "prom": report.prometheus}[a.format]
    print(render(r))
    if a.fail_on and r.findings and SEVERITY_ORDER[r.worst()] >= SEVERITY_ORDER[a.fail_on]:
        return EXIT_FINDINGS
    if a.min_score is not None and r.health_score < a.min_score:
        return EXIT_FINDINGS
    return EXIT_OK


def cmd_inspect(a: argparse.Namespace) -> int:
    key = a.uid if a.uid is not None else a.hotkey
    if key is None:
        raise SystemExit("error: give --uid or --hotkey")
    print(report.as_json(inspect_neuron(_source(a), key)))
    return EXIT_OK


def cmd_diff(a: argparse.Namespace) -> int:
    print(report.as_json(diff(Snapshot.load(a.old), Snapshot.load(a.new), top=a.top)))
    return EXIT_OK


def cmd_watch(a: argparse.Namespace) -> int:
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    prev: Snapshot | None = None
    i = 0
    while a.iterations == 0 or i < a.iterations:
        snap = fetch_snapshot(a.netuid, a.network)
        path = out_dir / f"sn{a.netuid}-{snap.block}.json"
        snap.save(path)
        r = analyze(snap, _thresholds(a))
        line = f"[block {snap.block}] score {r.health_score} worst={r.worst()} findings={len(r.findings)}"
        if prev is not None:
            d = diff(prev, snap, top=3)
            line += (f" | dereg+replaced={len(d['deregistered_and_replaced'])}"
                     f" quiet_validators={len(d['validators_went_quiet'])}")
        print(line, flush=True)
        if a.prom_file:
            Path(a.prom_file).write_text(report.prometheus(r))
        prev, i = snap, i + 1
        if a.iterations == 0 or i < a.iterations:
            time.sleep(a.interval)
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="subnet-doctor",
                                description="Read-only health checks, anomaly detection and diffs for Bittensor subnets.")
    p.add_argument("--version", action="version", version=f"subnet-doctor {__version__}")
    sp = p.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("snapshot", help="save a subnet's state to JSON")
    s.add_argument("--netuid", type=int, required=True)
    s.add_argument("--network", "-n", default="finney")
    s.add_argument("--output", "-o")
    s.set_defaults(func=cmd_snapshot)

    c = sp.add_parser("check", help="run all health checks")
    _add_source(c)
    c.add_argument("--format", "-f", choices=["text", "md", "json", "prom"], default="text")
    c.add_argument("--fail-on", choices=["info", "warn", "error"], help="exit 1 if a finding at this level exists (CI)")
    c.add_argument("--min-score", type=int, help="exit 1 if health score is below this")
    t = c.add_argument_group("thresholds")
    t.add_argument("--copy-cosine", type=float)
    t.add_argument("--low-alignment", type=float)
    t.add_argument("--nakamoto-warn", type=int)
    t.add_argument("--coldkey-share-warn", type=float)
    t.add_argument("--stale-warn-tempos", type=float)
    c.set_defaults(func=cmd_check)

    i = sp.add_parser("inspect", help="explain one miner or validator")
    _add_source(i)
    i.add_argument("--uid", type=int)
    i.add_argument("--hotkey")
    i.set_defaults(func=cmd_inspect)

    d = sp.add_parser("diff", help="compare two snapshots")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--top", type=int, default=10)
    d.set_defaults(func=cmd_diff)

    w = sp.add_parser("watch", help="snapshot + check on an interval, optional Prometheus textfile")
    w.add_argument("--netuid", type=int, required=True)
    w.add_argument("--network", "-n", default="finney")
    w.add_argument("--interval", type=float, default=360 * 12, help="seconds between reads (default 4320 = one 360-block tempo at 12s blocks)")
    w.add_argument("--iterations", type=int, default=0, help="0 = forever")
    w.add_argument("--out-dir", default="snapshots")
    w.add_argument("--prom-file", help="write Prometheus metrics here each round")
    w.set_defaults(func=cmd_watch)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return a.func(a)
    except (FetchError, ValueError, KeyError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
