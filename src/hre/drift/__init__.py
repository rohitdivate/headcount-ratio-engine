"""Join closed payroll by person and period. Reopen the model only after the close."""

import json
from collections import defaultdict
from math import fsum
from pathlib import Path

import pandas as pd

from hre import ORG, SCOPE
from hre.engine import Model, key, path
from hre.engine.portfolio import ancestors, orgsum
from hre.export import html
from hre.export.exhibits import comparison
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


def splice(model, actual, closed, updates=None):
    if closed not in model.months:
        raise ValueError("Close must be inside the planned year")
    plan, _, states, _ = model.run()
    state = states[closed]
    known = {(p["month"], p["employee_id"]): p for p in plan}
    history = []
    for row in actual:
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
        x["cash"] = x["local"] * x["fx"] * x["fte"]
        history.append(x)
    if set(x["month"] for x in history) != {m for m in model.months if m <= closed}:
        raise ValueError("actuals row 2 column month: supply each closed month")
    variance_rows = variance(plan, history, closed, model.fx)
    state["people"] = [x.copy() for x in history if x["month"] == closed]
    # Actual hires can introduce a job or market absent from the budget.
    for p in state["people"]:
        k = key(p)
        if k not in model.templates:
            model.templates[k] = p.copy()
            model.teams[path(p)].append(model.templates[k])
            model.counts[k] = p["fte"]
            model.ratios[k] = 0
        p.pop("cash", None)
        p.pop("month", None)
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
    return plan, history, history + future, variance_rows


def drift(plan, actuals, closed, out):
    plan = Path(plan)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    params = json.loads((plan / "run.json").read_text())
    data = json.loads((plan / "exhibits.json").read_text())
    actual = table(actuals, "actuals")
    updates = {k: table(actuals, k, False) for k in ["drivers", "fx"]}
    compare = {}
    lines = ["# Re-forecast through " + closed, "", SCOPE, ""]
    for name in params["scenarios"]:
        model = Model(params["tables"], params["config"], name)
        original, history, revised, rows = splice(model, actual, closed, updates)
        target = out / name
        target.mkdir(exist_ok=True)
        pd.DataFrame(rows).to_csv(target / "drift.csv", index=False)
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
        data["pages"][name]["stats"] = {
            "Closed variance": f"${delta:+,.2f}",
            "Re-forecast": f"${compare[name]['forecast']:,.2f}",
        }
        lines.append(
            f"- {name.title()} closed variance ${delta:+,.2f}, full-year re-forecast ${compare[name]['forecast']:,.2f}."
        )
    graph = comparison(
        compare, model.note, "Source: closed payroll through " + closed, True
    )
    graph.shapes[2]["label"] = (
        "USD   /   Closed actuals, annual plan and hatched full-year re-forecast"
    )
    graph.render()
    data.update(
        compare=graph.shapes,
        source="Drift through " + closed + " | Original plan exhibits",
    )
    (out / "exhibits.json").write_text(json.dumps(data))
    html(data, out)
    (out / "summary.md").write_text("\n".join(lines) + "\n")
