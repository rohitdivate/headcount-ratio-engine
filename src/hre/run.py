"""Orchestrate exports, retaining the exact assumptions needed for drift."""

import json
from pathlib import Path

import pandas as pd

from hre import SCOPE
from hre.assurance import brief, fingerprint, reconcile
from hre.engine.portfolio import portfolio
from hre.export import pack
from hre.io import inputs
from hre.synthetic import synthetic


def run(folder, c, out, scenario="all"):
    return build(inputs(folder), c, out, scenario)


def build(tables, c, out, scenario="all", quick=False):
    c = dict(c)
    c["imported_history"] = bool(tables.get("history"))
    c.setdefault("driver_growth_basis", c["scenarios"]["base"]["growth"])
    cases = [k for k in c["scenarios"] if scenario in ("all", k)]
    c["run_id"] = fingerprint(c, tables, cases)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    if scenario != "all" and scenario not in c["scenarios"]:
        raise ValueError("Unknown scenario " + scenario)
    lines = [
        "# Workforce plan",
        "",
        ("Synthetic demonstration" if c.get("synthetic") else "Planning run")
        + " | "
        + SCOPE
        + " | Run "
        + c["run_id"],
        "",
    ]
    if c.get("starter"):
        lines.extend(
            [
                "First estimate | Flat prior ARR, stable prior staffing and constant exchange rates. Review illustrative tax, benefits and hiring assumptions before approval.",
                "",
            ]
        )
    for name in c["scenarios"]:
        if scenario not in ("all", name):
            continue
        r = results[name] = portfolio(tables, c, name)
        r["checks"] = reconcile(r)
        r["brief"] = brief(name, r, c)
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
                if k == "approval_register" and df.empty:
                    df = pd.DataFrame(
                        columns=[
                            *df.columns,
                            "status",
                            "plan_cash",
                            "owner",
                            "decision",
                            "scope",
                        ]
                    )
                df.to_csv(target / (k + ".csv"), index=False)
        view = r["brief"]
        lines.extend(
            [
                f"## {name.title()}",
                "",
                view["title"] + ". " + view["driver"],
                "  ".join(f"{k} {v}" for k, v in view["stats"]),
                "",
                view["decision"],
                "",
                view["info"][1],
                "",
                view["info"][3],
                "",
            ]
        )
    review = [
        "# Input and payroll checks",
        "",
        f"Run {c['run_id']} | {SCOPE}",
        "",
        view["info"][0],
        "",
    ]
    review += [
        f"{len(tables['roster']):,} roster records, {len(tables['drivers']):,} driver observations and {len(tables['fx']):,} FX rates.",
        "",
        "Company totals use base, variable pay, employer taxes and benefits. Contractors are separate. A tie confirms arithmetic only. Verify the rates, forecast and productivity evidence independently.",
        "",
    ]
    review.extend(
        [
            "| Case | Largest USD gap | Peak held seats | Peak queue | Below full capacity | Benchmark flags |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for name, result in results.items():
        rows = [x for x in result["monthly"] if x["org"] == result["root"]]
        review.append(
            f"| {name.title()} | {max(result['checks']['max_gap_usd'].values()):.9f} | {max(x['held'] for x in rows):.0f} | {max(x['queued'] for x in rows):.0f} | {sum(x['capacity'] + 1e-8 < x['required'] for x in rows)} months | {sum(x['flag'] == 'Review' for x in result['benchmarks'])} |"
        )
    review += [
        "",
        "Use checks.json for full precision. Open each case’s approval_register.csv for proposed starts and unresolved requests. The owner and decision columns are blank for review. See benchmarks.csv for reference flags.",
        "",
    ]
    (out / "quality.md").write_text("\n".join(review))
    (out / "checks.json").write_text(
        json.dumps(
            dict(
                run_id=c["run_id"],
                cases={name: r["checks"] for name, r in results.items()},
            ),
            indent=2,
        )
    )
    lines.extend(
        [
            view["info"][0],
            "",
            view["info"][2],
            "",
            "Review checks.json and the CSV files. Run without --quick for the board pack."
            if quick
            else "Open report.html to check the numbers. See workforce.xlsx for the schedules.",
        ]
    )
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    (out / "run.log").write_text(r["note"] + "\n")
    (out / "run.json").write_text(
        json.dumps(
            dict(config=c, tables=tables, scenarios=list(results)), allow_nan=False
        )
    )
    if not quick:
        pack(results, c, out)
    return results


def demo(out, fixture="normal"):
    folder = Path(out) / "synthetic"
    c = synthetic(folder, fixture)
    return run(folder, c, out)


def refresh(run, workbook, out):
    """Rebuild the original case set from the four editable policy columns."""
    from math import isfinite

    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    run = Path(run)
    out = Path(out)
    if run.resolve() == out.resolve() or out.exists() and any(out.iterdir()):
        raise ValueError(
            "Choose a new empty output folder. Keep the source plan intact."
        )
    source = json.loads((run / "run.json").read_text())
    cases = source["scenarios"]
    c = source["config"]
    tables = source["tables"]
    workbook = workbook or run / "workforce.xlsx"
    book = load_workbook(workbook, read_only=True, data_only=False)
    try:
        if "Inputs" not in book.sheetnames:
            raise ValueError("Choose an output workbook with an Inputs sheet")
        sheet = book["Inputs"]
        run_id = fingerprint(c, tables, cases)
        if c.get("run_id") != run_id or not str(sheet["A34"].value).startswith(
            f"Run {run_id} "
        ):
            raise ValueError(
                "Inputs!A34 does not match run.json. Use the original plan and its workbook."
            )
        for i, name in enumerate(cases, 6):
            row = next(
                sheet.iter_rows(min_row=i, max_row=i, max_col=9, values_only=True)
            )
            if row[0] != name.title():
                raise ValueError(f"Inputs!A{i}: restore the original scenario order")
            if any(type(x) not in (int, float) or x != 1 for x in row[1:5]):
                raise ValueError(
                    f"Inputs!B{i}:E{i} are sensitivity indices. Reset them to 1 before refreshing."
                )
            for j, k in enumerate(("growth", "productivity", "ai", "attrition"), 6):
                v = row[j - 1]
                if (
                    type(v) not in (int, float)
                    or not isfinite(v)
                    or not dict(
                        growth=v > -1,
                        productivity=v >= 0,
                        ai=0 <= v < 1,
                        attrition=0 <= v <= 1,
                    )[k]
                ):
                    raise ValueError(
                        f"Inputs!{get_column_letter(j)}{i}: invalid {k} percentage. Enter a number, such as 10%."
                    )
                if abs(v - c["scenarios"][name][k]) > 1e-10:
                    c["scenarios"][name][k] = v
    finally:
        book.close()
    return build(tables, c, out, "all" if len(cases) > 1 else cases[0])
