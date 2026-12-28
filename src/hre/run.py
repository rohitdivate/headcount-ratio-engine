"""Orchestrate exports, retaining the exact assumptions needed for drift."""

import json
from pathlib import Path

import pandas as pd

from hre import SCOPE
from hre.engine.portfolio import portfolio
from hre.export import pack
from hre.export.exhibits import money
from hre.io import inputs
from hre.synthetic import synthetic


def run(folder, c, out, scenario="all"):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tables = inputs(folder)
    results = {}
    if scenario != "all" and scenario not in c["scenarios"]:
        raise ValueError("Unknown scenario " + scenario)
    lines = [
        "# Workforce plan",
        "",
        ("Synthetic demonstration" if c.get("synthetic") else "Planning run")
        + " | "
        + SCOPE,
        "",
    ]
    for name in c["scenarios"]:
        if scenario not in ("all", name):
            continue
        r = results[name] = portfolio(tables, c, name)
        target = out / name
        target.mkdir(exist_ok=True)
        for k, rows in r.items():
            if isinstance(rows, list):
                df = pd.DataFrame(rows)
                if not len(df.columns):
                    df = pd.DataFrame(
                        columns=[
                            "month",
                            "employee_id",
                            "request",
                            "due",
                            "bucket",
                            "delay",
                            "reason",
                        ]
                    )
                df.to_csv(target / (k + ".csv"), index=False)
        b = r["bridge"][0]
        x = [x for x in r["monthly"] if x["org"] == r["root"]]
        lines.extend(
            [
                f"## {name.title()}",
                "",
                f"Payroll moves from {money(b['opening'])} to {money(b['closing'])} ({money(b['net'], True)}). "
                f"Volume contributes {money(b['Volume'], True)} and productivity contributes {money(b['AI'], True)}. "
                f"Year-end headcount is {x[-1]['fte']:.1f} FTE with {x[-1]['queued']:.0f} requests waiting. "
                f"Separate contractor spend is {money(sum(a['contractors'] for a in x))}.",
                "",
            ]
        )
    lines.append("Baseline | " + r["note"])
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    (out / "run.log").write_text(r["note"] + "\n")
    (out / "run.json").write_text(
        json.dumps(
            dict(config=c, tables=tables, scenarios=list(results)), allow_nan=False
        )
    )
    pack(results, c, out)
    return results


def demo(out, fixture="normal"):
    folder = Path(out) / "synthetic"
    c = synthetic(folder, fixture)
    return run(folder, c, out)
