"""Join closed payroll by person and period. Reopen the model only after the close."""

import json
from collections import defaultdict
from math import fsum
from pathlib import Path

import pandas as pd

from hre import ORG, SCOPE
from hre.assurance import PARTS, dollars
from hre.engine import Model, key, path
from hre.engine.portfolio import ancestors, orgsum
from hre.engine.rules import gain
from hre.export import html
from hre.io import table

CAUSES = ("timing", "unbudgeted", "mix", "rate_fx")


def variance(plan, actual, closed, fx=None):
    known = {p["employee_id"] for p in plan}

    def index(rows):
        return {(p["month"], p["employee_id"]): p for p in rows if p["month"] <= closed}

    old, new = index(plan), index(actual)
    sums = defaultdict(lambda: dict.fromkeys(["plan", "actual", *CAUSES], 0.0))
    for k in sorted(old.keys() | new.keys()):
        a = old.get(k)
        b = new.get(k)

        def post(p, item, value):
            for org in ancestors(p):
                sums[k[0], org][item] += value

        if a:
            post(a, "plan", a["cash"])
        if b:
            post(b, "actual", b["cash"])
        if not a:
            post(b, "timing" if k[1] in known else "unbudgeted", b["cash"])
        elif not b:
            post(a, "timing", -a["cash"])
        else:
            timed = a["local"] * a["fx"] * (b["fte"] - a["fte"])
            post(a, "timing", timed)
            changed = any(
                a[x] != b[x] for x in (*ORG, "level", "role", "country", "currency")
            )
            if changed:
                base_fx = (fx or {}).get(
                    (k[0], b["currency"]),
                    a["fx"] if a["currency"] == b["currency"] else b["fx"],
                )
                matched = b["local"] * b["fte"] * base_fx
                post(a, "mix", -a["cash"] - timed)
                post(b, "mix", matched)
            else:
                matched = a["cash"] + timed
            post(b, "rate_fx", b["cash"] - matched)
    result = []
    for (month, org), r in sorted(sums.items()):
        residual = r["actual"] - r["plan"] - fsum(r[k] for k in CAUSES)
        if abs(residual) >= 0.005:
            raise ArithmeticError("Drift outside half-cent tolerance")
        result.append(
            dict(
                month=month,
                org=org,
                level=ORG[org.count("/")],
                **r,
                residual=residual,
                scope=SCOPE,
            )
        )
    return result


def closed_cost(x, planned, row, number):
    """Respect reported totals and disclose the basis of any component estimates."""
    x["cash"] = x["local"] * x["fx"] * x["fte"]
    x["unallocated_cash"] = 0.0
    error = f"actuals row {number} column base_cash"
    supplied = [k for k in PARTS if k in row]
    if supplied and len(supplied) != len(PARTS):
        raise ValueError(
            error + ": supply all four monthly USD components or omit them"
        )
    if supplied:
        if abs(fsum(row[k] for k in PARTS) - x["cash"]) < 0.005:
            x["component_source"] = "reported"
            return
        if not planned or any(abs(row[k] - planned[k]) >= 0.005 for k in PARTS):
            raise ValueError(
                error + ": monthly USD components do not match local x fx x fte"
            )
    if planned.get("cash"):
        x["component_source"] = "estimated from plan proportions"
        for k in PARTS:
            x[k] = planned[k] * (x["cash"] / planned["cash"])
    else:
        x["component_source"] = "unallocated"
        x.update(dict.fromkeys(PARTS, 0.0))
        x["unallocated_cash"] = x["cash"]
    if abs(fsum(x[k] for k in PARTS) + x["unallocated_cash"] - x["cash"]) >= 0.005:
        raise ArithmeticError("Closed payroll detail does not reconcile")


def splice(model, actual, closed, updates=None):
    if closed not in model.months:
        raise ValueError("Close must be inside the planned year")
    plan, _, states, _ = model.run()
    state = states[closed]
    known = {(p["month"], p["employee_id"]): p for p in plan}
    history = []
    for number, row in enumerate(actual, 2):
        if row["month"] > closed:
            continue
        row = row.copy()
        p = known.get((row["month"], row["employee_id"]), {})
        defaults = dict(
            track="IC",
            start_date=row["month"],
            base=row["local"] * 12,
            variable=0.0,
            status="active",
            end_date="",
            fte=1.0,
            ytd=0.0,
        )
        x = defaults | p | row
        closed_cost(x, p, row, number)
        history.append(x)
    if set(x["month"] for x in history) != {m for m in model.months if m <= closed}:
        raise ValueError("actuals row 2 column month: supply each closed month")
    variance_rows = variance(plan, history, closed, model.fx)
    state["people"] = [x.copy() for x in history if x["month"] == closed]
    # Actual hires can introduce a job or market absent from the budget.
    for p in state["people"]:
        for field in (*PARTS, "component_source", "unallocated_cash", "cash", "month"):
            p.pop(field, None)
        k = key(p)
        if k not in model.templates:
            model.templates[k] = p.copy()
            model.teams[path(p)].append(model.templates[k])
            model.counts[k] = p["fte"]
            model.ratios[k] = 0
    advanced = {x["employee_id"] for x in history}
    state["reserved"].extend(sorted(advanced))
    state["queue"] = [
        x
        for x in state["queue"]
        if x.get("person", {}).get("employee_id") not in advanced
    ]
    model.demand_cache.clear()
    for x in (updates or {}).get("drivers", []):
        model.drivers[x.get("scope", ""), x["driver"], x["month"]] = x["value"]
    for x in (updates or {}).get("fx", []):
        if x["month"] > closed:
            model.fx[x["month"], x["currency"]] = x["rate"]
    future = model.run(state=state, after=closed)[0]
    for row in future:
        row.update(component_source="forecast", unallocated_cash=0.0)
    return plan, history, history + future, variance_rows


def realization(model, observations, closed):
    """Compare measured workload reduction with the AI assumption for the same role."""
    result = []
    roles = {p["role"] for p in model.templates.values() if model.kind(p) == "ratio"}
    for n, row in enumerate(observations, 2):
        role, m, v = row["role"], row["month"], row["value"]
        if role not in roles:
            raise ValueError(
                f"realization row {n} column role: expected a ratio-driven role"
            )
        if m not in model.months or m > closed:
            raise ValueError(
                f"realization row {n} column month: expected a closed plan month"
            )
        if not 0 <= v < 1:
            raise ValueError(
                f"realization row {n} column value: expected a fraction below 1"
            )
        planned = gain(role, m, model.c, model.s)[1]
        result.append(
            dict(
                month=m,
                role=role,
                planned_fraction=planned,
                observed_fraction=v,
                percentage_point_gap=100 * (v - planned),
            )
        )
    return result


def drift(plan, actuals, closed, out):
    plan = Path(plan)
    out = Path(out)
    if out.resolve() == plan.resolve():
        raise ValueError("Use a separate destination for the reforecast")
    out.mkdir(parents=True, exist_ok=True)
    if not (plan / "exhibits.json").exists():
        raise ValueError(
            "Choose a full plan. For a quick estimate, first run hre plan without --quick in a new folder."
        )
    params = json.loads((plan / "run.json").read_text())
    data = json.loads((plan / "exhibits.json").read_text())
    actual = table(actuals, "actuals")
    updates = {k: table(actuals, k, False) for k in ["drivers", "fx"]}
    observations = table(actuals, "realization", False)
    compare = {}
    lines = ["# Re-forecast through " + closed, "", SCOPE, ""]
    for name in params["scenarios"]:
        model = Model(params["tables"], params["config"], name)
        evidence = realization(model, observations, closed)
        original, history, revised, rows = splice(model, actual, closed, updates)
        target = out / name
        target.mkdir(exist_ok=True)
        pd.DataFrame(rows).to_csv(target / "drift.csv", index=False)
        if evidence:
            pd.DataFrame(evidence).to_csv(target / "ai_realization.csv", index=False)
        pd.DataFrame(revised).assign(scope=SCOPE).to_csv(
            target / "reforecast_ledger.csv", index=False
        )
        sums = [
            orgsum(series, ["cash", "fte"]) for series in (original, history, revised)
        ]
        joined = []
        for org, m in sorted(set().union(*sums)):
            record = dict(month=m, org=org, scope=SCOPE)
            for label, t in zip(("plan", "actual", "reforecast"), sums):
                for k in ("cash", "fte"):
                    record[label + "_" + k] = (
                        None if label == "actual" and m > closed else t[org, m][k]
                    )
            joined.append(record)
        pd.DataFrame(joined).to_csv(target / "reforecast.csv", index=False)
        root = original[0]["company"]
        compare[name] = dict(
            opening=fsum(p["cash"] for p in history),
            closing=fsum(p["cash"] for p in original),
            forecast=fsum(p["cash"] for p in revised),
        )
        delta = fsum(r["actual"] - r["plan"] for r in rows if r["org"] == root)
        detail = [x for x in rows if x["org"] == root]
        booked = fsum(x["plan"] for x in detail)
        parts = {k: fsum(x[k] for x in detail) for k in CAUSES}
        gap = compare[name]["opening"] - booked - fsum(parts.values())
        if abs(gap) >= 0.005:
            raise ArithmeticError("Closed payroll does not reconcile to company plan")
        labels = dict(
            timing="Timing",
            unbudgeted="Unbudgeted hires",
            mix="Mix",
            rate_fx="Rate and FX",
        )
        largest = max(parts, key=lambda k: abs(parts[k]))
        lead = (
            f"Largest driver  /  {labels[largest]}  {dollars(parts[largest], True)}"
            if abs(parts[largest]) >= 0.005
            else "Closed payroll matches plan."
        )
        estimates = sum(
            x["component_source"] == "estimated from plan proportions" for x in history
        )
        unknown = sum(x["component_source"] == "unallocated" for x in history)
        explain = f"Of {len(history):,} closed rows, {estimates:,} use estimated component shares and {unknown:,} have unallocated cash. Total cash uses reported local cost, FX and FTE."
        if evidence:
            explain += f" Observed workload reductions in ai_realization.csv ({len(evidence)}). No cash savings inferred."
        title = f"Closed payroll variance through {closed} is {dollars(delta, True)}"
        data["pages"][name].update(
            title=title,
            driver=lead,
            decision="Review the four causes below. The first three charts show the original plan. The last compares the revised forecast.",
            stats=[
                ["Closed plan", dollars(booked)],
                ["Closed actual", dollars(compare[name]["opening"])],
                ["Annual plan", dollars(compare[name]["closing"])],
                ["Reforecast", dollars(compare[name]["forecast"])],
            ],
            proof=[["Closed plan", dollars(booked)]]
            + [[labels[k], dollars(v, True)] for k, v in parts.items()]
            + [
                ["Closed actual", dollars(compare[name]["opening"])],
                ["Unexplained difference", dollars(gap)],
            ],
            info=[
                explain,
                "Open months start from the final closed roster. Provide updated annual pay and year-to-date wages to reflect recurring rate changes.",
                f"Original run {params['config'].get('run_id', 'unversioned')}  /  {name}/drift.csv, reforecast.csv and reforecast_ledger.csv",
            ],
        )
        lines.extend(
            [
                f"## {name.title()}",
                "",
                title + ". " + lead,
                "Full-year forecast " + dollars(compare[name]["forecast"]) + ".",
                explain,
                "",
            ]
        )
    from hre.export.exhibits import comparison

    graph = comparison(
        compare, model.note, "Source: closed payroll through " + closed, True
    )
    graph.shapes[2]["label"] = (
        "USD   /   Closed actuals, annual plan and hatched full-year re-forecast"
    )
    graph.render()
    data.update(
        compare=graph.shapes,
        source="Drift through "
        + closed
        + (
            " | Synthetic demo"
            if params["config"].get("synthetic")
            else " | Payroll inputs"
        ),
        guide="Choose a scenario. Open the checks to reconcile closed payroll. The waterfall controls apply to the original plan.",
    )
    (out / "exhibits.json").write_text(json.dumps(data))
    html(data, out)
    (out / "summary.md").write_text("\n".join(lines) + "\n")
