from collections import defaultdict
from math import fsum

from hre import ORG, SCOPE
from hre.bridge import FACTORS, decomposition, rounded
from hre.engine import Model, path
from hre.io import shift


def ancestors(r):
    parts = path(r).split("/")
    for i in range(1, len(parts) + 1):
        yield "/".join(parts[:i])


def orgsum(rows, fields, by_month=True):
    sums = defaultdict(lambda: dict.fromkeys(fields, 0.0))
    for r in rows:
        for org in ancestors(r):
            key = (org, r["month"]) if by_month else org
            for k in fields:
                sums[key][k] += r[k]
    return sums


def prior(model):
    # Pair the same month of the prior year when available; otherwise repeat observed history.
    months = model.history[-12:]
    actual = defaultdict(list)
    for r in model.actual:
        actual[r["month"]].append(r)
    return [
        dict(r, month=m)
        for i, m in enumerate(model.months)
        for r in actual[
            shift(m, -12) if shift(m, -12) in actual else months[i % len(months)]
        ]
    ]


def bridges(model, old, raw, new, by_month=None):
    # Cache local prices and exposures once per job, market, grade and calendar month.
    cells = defaultdict(lambda: [0.0] * 9)
    orgs = defaultdict(set)
    for i, rows in enumerate((old, raw, new)):
        for p in rows:
            k = (
                path(p),
                p["month"],
                p["role"],
                p.get("bridge_level", p["level"]),
                p["country"],
                p["currency"],
            )
            if k not in cells:
                for org in ancestors(p):
                    orgs[org].add(k)
            cell = cells[k]
            cell[i] += p["fte"]
            cell[i + 3] += p["local"] * p["fte"]
            cell[i + 6] = p["fx"]
    for k, (a, b, c, x, y, z, u, v, w) in cells.items():
        prior_month = shift(k[1], -12)
        q = z / c if c else (y / b if b else x / a)
        p = x / a if a else q
        cells[k] = (
            a,
            b,
            c,
            p,
            q,
            u or model.fx.get((prior_month, k[-1]), w or v),
            w or v or model.fx.get((k[1], k[-1]), u),
        )
    totals = tuple(fsum(r[i] for r in cells.values()) for i in (0, 1))
    if by_month is not None:
        # Keep the annual Shapley denominators so contributions also add across time.
        grouped = defaultdict(list)
        for k in sorted(cells):
            grouped[k[1]].append(cells[k])
        for month, panel in sorted(grouped.items()):
            by_month.append(
                dict(month=month, scope=SCOPE, **decomposition(panel, totals))
            )
    out = []
    for org, keys in sorted(orgs.items()):
        result = decomposition((cells[k] for k in sorted(keys)), totals)
        nums = rounded([result[k] for k in FACTORS], **model.c["display"])
        result.update({"display_" + k: float(n) for k, n in zip(FACTORS, nums)})
        result["display_net"] = float(sum(nums))
        result.update(org=org, level=ORG[org.count("/")], scope=SCOPE)
        out.append(result)
    return out


def benchmarks(model, ledger, month):
    last = [r for r in ledger if r["month"] == month]
    n = fsum(p["fte"] for p in last)

    def f(field, x):
        if field == "division":
            x = model.c.get("benchmark_divisions", {}).get(x, x)
        return fsum(p["fte"] for p in last if p[field] == x)

    mgr = f("track", "Manager")
    stats = dict(
        ga_per_100=100 * f("division", "G&A") / (n or 1),
        engineering_share=f("division", "Engineering") / (n or 1),
        manager_span=(n - mgr) / (mgr or 1),
        revenue_per_employee=model.value(last[0], month, "ARR") / (n or 1)
        if last and any(k[1] == "ARR" for k in model.drivers)
        else 0,
    )
    return [
        dict(
            metric=k,
            value=v,
            reference=model.c["benchmark"][k],
            flag="Review" if abs(v / model.c["benchmark"][k] - 1) > 0.2 else "In range",
        )
        for k, v in stats.items()
    ]


def portfolio(tables, c, scenario):
    model = Model(tables, c, scenario)
    ledger, metrics, snapshots, events = model.run()
    raw = model.run(False)[0]
    old = prior(model)
    bridge_monthly = []
    bridge = bridges(model, old, raw, ledger, bridge_monthly)
    amounts = [
        "fte",
        "capacity",
        "cash",
        "base_cash",
        "variable_cash",
        "tax",
        "benefits",
    ]
    monthly = orgsum(ledger, amounts)
    hist = orgsum(old, ["fte", "cash"])
    expense = orgsum(
        [
            dict(r, contractors=r["spend"] * model.fx[r["month"], r["currency"]])
            for r in model.contracts
        ],
        ["contractors"],
    )
    ratios = orgsum(
        metrics,
        [
            "required",
            "starts",
            "pending",
            "queued",
            "delayed",
            "held",
            "surplus",
            "attrition",
        ],
    )
    for key in (
        hist.keys() | ratios.keys() | {k for k in expense if k[1] in model.months}
    ):
        monthly[key]
    rows = []
    for (org, m), r in sorted(monthly.items()):
        cost = expense[org, m]["contractors"]
        rows.append(
            dict(
                org=org,
                month=m,
                level=ORG[org.count("/")],
                **r,
                **ratios[org, m],
                prior=hist[org, m]["cash"],
                prior_fte=hist[org, m]["fte"],
                contractors=cost,
                workforce=r["cash"] + cost,
                scope=SCOPE,
                coverage=r["capacity"] / ratios[org, m]["required"]
                if ratios[org, m]["required"]
                else 0,
            )
        )
    for p in ledger:
        p["scope"] = SCOPE
    spend = defaultdict(float)
    for p in ledger:
        spend[p["employee_id"]] += p["cash"]
    register = []
    for event in events:
        register.append(
            dict(
                **event,
                status="modeled start",
                plan_cash=spend[event["employee_id"]],
                owner="",
                decision="",
                scope=SCOPE,
            )
        )
    for req in snapshots[model.months[-1]]["queue"]:
        register.append(
            dict(
                month="",
                employee_id=req.get("person", {}).get("employee_id", ""),
                request=req["request"],
                due=req["due"],
                reason=req["reason"],
                bucket=req["key"],
                delay=None,
                status=req["status"],
                plan_cash=0.0,
                owner="",
                decision="",
                scope=SCOPE,
            )
        )
    root = bridge[0]["org"]
    return dict(
        bridge=bridge,
        bridge_monthly=bridge_monthly,
        monthly=rows,
        ratios=metrics,
        ledger=ledger,
        events=events,
        approval_register=register,
        benchmarks=benchmarks(model, ledger, model.months[-1]),
        note=model.note,
        root=root,
    )
