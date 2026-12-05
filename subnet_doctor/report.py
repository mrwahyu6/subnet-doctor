"""Renderers: text, markdown, json, prometheus."""

from __future__ import annotations

import json
from typing import Any

from .analyze import Report

ICON = {"error": "✖", "warn": "▲", "info": "•"}


def _uids(u: list[int], limit: int = 12) -> str:
    if not u:
        return ""
    s = ", ".join(str(x) for x in u[:limit])
    return s + (f" … (+{len(u) - limit})" if len(u) > limit else "")


def text(r: Report) -> str:
    lines = [
        f"subnet-doctor · netuid {r.netuid} {('(' + r.name + ')') if r.name else ''} · {r.network} · block {r.block}",
        f"health score: {r.health_score}/100   worst: {r.worst()}",
        "",
        "summary:",
    ]
    for k, v in r.summary.items():
        lines.append(f"  {k:<38} {v}")
    lines.append("")
    if not r.findings:
        lines.append("no findings ✔")
    for f in r.findings:
        lines.append(f"{ICON[f.severity]} [{f.code}] {f.severity.upper()}: {f.title}")
        lines.append(f"    {f.detail}")
        if f.uids:
            lines.append(f"    uids: {_uids(f.uids)}")
    return "\n".join(lines)


def markdown(r: Report) -> str:
    out = [f"# Subnet health: netuid {r.netuid} {r.name}".rstrip(),
           "", f"Network **{r.network}**, block **{r.block}**, health score **{r.health_score}/100**.", "",
           "| metric | value |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in r.summary.items()]
    out += ["", "## Findings", ""]
    if not r.findings:
        out.append("No findings.")
    for f in r.findings:
        out.append(f"- **{f.code} {f.severity}** {f.title}: {f.detail}" + (f" (uids {_uids(f.uids)})" if f.uids else ""))
    return "\n".join(out) + "\n"


def as_json(obj: Any) -> str:
    if isinstance(obj, Report):
        obj = obj.to_dict()
    return json.dumps(obj, indent=2, default=str)


def prometheus(r: Report) -> str:
    """Prometheus text exposition, ready for node_exporter's textfile collector."""
    lbl = f'netuid="{r.netuid}",network="{r.network}"'
    out = [
        "# HELP bittensor_subnet_health_score subnet-doctor health score (0-100)",
        "# TYPE bittensor_subnet_health_score gauge",
        f"bittensor_subnet_health_score{{{lbl}}} {r.health_score}",
        "# HELP bittensor_subnet_block block height of the snapshot",
        "# TYPE bittensor_subnet_block gauge",
        f"bittensor_subnet_block{{{lbl}}} {r.block}",
    ]
    for k, v in r.summary.items():
        if isinstance(v, bool):
            v = int(v)
        if isinstance(v, (int, float)):
            out.append(f"bittensor_subnet_{k}{{{lbl}}} {v}")
    out.append("# HELP bittensor_subnet_finding findings by check code")
    out.append("# TYPE bittensor_subnet_finding gauge")
    for f in r.findings:
        out.append(f'bittensor_subnet_finding{{{lbl},code="{f.code}",severity="{f.severity}"}} {max(1, len(f.uids))}')
    for uid, a in sorted(r.alignment.items()):
        out.append(f'bittensor_validator_estimated_vtrust{{{lbl},uid="{uid}"}} {a:.4f}')
    return "\n".join(out) + "\n"
