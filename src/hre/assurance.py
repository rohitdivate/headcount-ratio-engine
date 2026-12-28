"""Reconcile the plan before publishing anything a reviewer would rely on."""

import json
from collections import defaultdict
from hashlib import sha256
from math import fsum, isfinite

from hre import SCOPE
from hre.bridge import FACTORS
from hre.display import money

PARTS = ("base_cash", "variable_cash", "tax", "benefits")


def fingerprint(c, tables, cases):
    clean = {k: v for k, v in c.items() if k != "run_id"}
    inputs = {
        k: sorted(json.dumps(row, sort_keys=True) for row in rows)
        for k, rows in tables.items()
    }
    return (
        sha256(
            json.dumps([clean, inputs, cases], sort_keys=True, allow_nan=False).encode()
        )
        .hexdigest()[:12]
        .upper()
    )


def dollars(x, signed=False):
    sign = "" if abs(x) < 0.005 else "-" if x < 0 else "+" if signed else ""
    return f"{sign}${abs(x):,.2f}"


def reconcile(r):
    b = r["bridge"][0]
    monthly = [x for x in r["monthly"] if x["org"] == r["root"]]
    ledger = defaultdict(list)
    for p in r["ledger"]:
        ledger[p["month"]].append(p["cash"])

    def largest(values):
        numbers = [abs(x) for x in values]
        if not all(map(isfinite, numbers)):
            raise ArithmeticError("Non-finite payroll result")
        return max(numbers, default=0.0)

    gaps = dict(
        org_bridges=largest(
            x["closing"] - x["opening"] - fsum(x[k] for k in FACTORS)
            for x in r["bridge"]
        ),
        factors_to_months=largest(
            b[k] - fsum(x[k] for x in r["bridge_monthly"]) for k in FACTORS
        ),
        annual_to_months=abs(b["closing"] - fsum(x["cash"] for x in monthly)),
        months_to_ledger=largest(x["cash"] - fsum(ledger[x["month"]]) for x in monthly),
        ledger_to_components=largest(
            x["cash"] - fsum(x[k] for k in PARTS) for x in r["ledger"]
        ),
    )
    if any(not isfinite(gap) or gap >= 0.005 for gap in gaps.values()):
        raise ArithmeticError(f"Payroll check failed {gaps}")
    return dict(
        scope=SCOPE,
        max_gap_usd=gaps,
        org_bridges=len(r["bridge"]),
        months=len(monthly),
        ledger_rows=len(r["ledger"]),
    )


def brief(name, r, c):
    b = r["bridge"][0]
    monthly = [x for x in r["monthly"] if x["org"] == r["root"]]
    end = monthly[-1]
    worst = min(
        (x for x in monthly if x["required"]), key=lambda x: x["coverage"], default=None
    )
    held = max(monthly, key=lambda x: x["held"])
    decision = "Review pay rates and planned starts before approving the budget."
    if held["held"]:
        decision = f"Review {held['held']:.0f} open or signed positions held in {held['month']}. Demand does not support these starts."
    elif worst and worst["coverage"] < 0.99995:
        decision = f"Check hiring dates for {worst['month']}. Ramped capacity covers {worst['coverage']:.1%} of required FTE, the lowest month."
    elif end["surplus"]:
        decision = f"Review hiring holds. Roles above target account for {end['surplus']:.1f} surplus FTE at year end."
    lead = max(FACTORS, key=lambda k: abs(b[k]))
    factor = {
        "Volume": "Staffing volume",
        "AI": "Modeled productivity",
        "FX": "Currency movements",
        "Price": "Pay and employer rates",
        "Mix": "Workforce mix",
    }[lead]
    driver = (
        f"{factor} contributes {money(b[lead], True)}."
        if abs(b[lead]) >= 0.005
        else "No material movement in the bridge."
    )
    delta = f" ({b['net'] / b['opening']:+.1%})" if b["opening"] else ""
    title = f"Payroll moves from {money(b['opening'])} to {money(b['closing'])}{delta}"
    checks = r["checks"]
    s = c["scenarios"][name]
    basis = (
        "Imported monthly payroll"
        if c.get("imported_history")
        else "Prior payroll reconstructed from roster dates and rates"
    )
    policy = f"Growth {s['growth']:.1%} on a {c['driver_growth_basis']:.1%} forecast basis, regular productivity {s['productivity']:.1%}, AI ceiling {s['ai']:.1%}, attrition {s['attrition']:.1%}, hiring lead {s['lead']} month{'s' if s['lead'] != 1 else ''}."
    info = [
        basis
        + ". "
        + r["note"]
        + ". Check the opening amount against payroll before approving any change.",
        policy
        + " Role rules and monthly overrides take precedence. Confirm tax and benefit assumptions with payroll.",
        "AI combines regular and AI productivity. This is a modeled effect on staffing. No realized savings or tool costs are included.",
        f"Checked {checks['org_bridges']} bridges, {checks['months']} months and {checks['ledger_rows']:,} ledger rows. Largest gap {dollars(max(checks['max_gap_usd'].values()))}. Checks use full precision. Displayed cents can differ by rounding.",
        f"Run {c['run_id']}  /  checks.json  /  {name}/bridge.csv, monthly.csv and ledger.csv",
    ]
    if c.get("starter"):
        info.insert(
            -1,
            "First estimate using flat prior ARR, stable prior staffing, constant FX and illustrative tax and benefit rates. Confirm the baseline before approval.",
        )
    return dict(
        title=title,
        driver=driver,
        decision=decision,
        info=info,
        proof=[["Prior payroll", dollars(b["opening"])]]
        + [
            [k if k != "AI" else "AI + regular productivity", dollars(b[k], True)]
            for k in FACTORS
        ]
        + [
            ["Planned payroll", dollars(b["closing"])],
            ["Unexplained difference", dollars(b["residual"])],
        ],
        stats=[
            ["Annual change", money(b["net"], True)],
            ["Ending FTE", f"{end['fte']:,.1f}"],
            ["Contractors", money(fsum(x["contractors"] for x in monthly))],
            ["End queue", str(int(end["queued"]))],
            ["Delayed starts", str(int(sum(x["delayed"] for x in monthly)))],
        ],
    )
