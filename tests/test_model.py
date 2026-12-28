from copy import deepcopy
from pathlib import Path

import pandas as pd
import pytest

from hre.drift import CAUSES, splice, variance
from hre.engine import Model, baseline, total
from hre.engine.portfolio import portfolio
from hre.engine.rules import absorb, attrition, gain, hires, managers, required
from hre.io import config, generate, inputs, table, write
from hre.synthetic import synthetic


def sample(tmp_path, n=10):
    c = synthetic(tmp_path)
    c.update(
        leverage={},
        promotions={},
        roles={},
        span={"min": 2, "max": 50},
        recruiting_cap=None,
    )
    c["scenarios"]["base"].update(lead=0, productivity=0, ai=0, attrition=0)
    tables = inputs(tmp_path)
    rows = [
        dict(tables["roster"][0], employee_id=str(i), start_date="2024-01", team="")
        for i in range(n)
    ]
    tables.update(
        roster=rows, drivers=generate("ARR", "2025-01", 1000, 36), contractors=[]
    )
    return tables, c


def test_schema_and_bucket(tmp_path):
    t, c = sample(tmp_path)
    p = t["roster"][0]
    original = portfolio(t, c, "base")
    for ext in ("csv", "json", "xlsx"):
        d = tmp_path / ext
        for name in ["drivers", "fx", "roster"]:
            rows = (
                t[name]
                if name != "roster"
                else [dict(p, headcount=10, avg_comp=p["base"])]
            )
            write(pd.DataFrame(rows), d / (name + "." + ext))
        result = portfolio(inputs(d), c, "base")
        for left, right in zip(original["monthly"], result["monthly"], strict=True):
            for k in left:
                if isinstance(left[k], float):
                    assert left[k] == pytest.approx(right[k])
                else:
                    assert left[k] == right[k]
        assert [r["closing"] for r in result["bridge"]] == pytest.approx(
            [r["closing"] for r in original["bridge"]]
        )
    (tmp_path / "drivers.csv").write_text("month,driver,value\n2027-02,ARR,broken\n")
    with pytest.raises(ValueError, match="drivers.csv row 2 column value"):
        table(tmp_path, "drivers")


def test_rules():
    assert hires(2.0001, 1) == 2 and hires(2, 1) == 1
    assert managers(17, 1, dict(min=4, max=8)) == (3, False)
    assert managers(4, 2, dict(min=4, max=8)) == (1, True)
    assert abs((1 - attrition(0.18)) ** 12 - 0.82) < 1e-10
    assert absorb(12, 10, 0.1) == 2
    assert absorb(12, 10, 0) is None
    assert required(100, 10, 0.1, 0.5, {}) == pytest.approx(100 / 22)
    assert required(100, 10, 0.1, 0.5, dict(ai_mode="cap", cap=15)) == pytest.approx(
        100 / 15
    )
    c = config()
    s = c["scenarios"]["base"]
    assert gain("A", "2027-06", c, s) == pytest.approx((0.015, 0.06))
    c["overrides"] = {"A": {"2027-06": 0.4}}
    assert gain("A", "2027-06", c, s) == pytest.approx((0.015, 0.4))
    assert gain("A", "2027-06", c, s, False) == (0, 0)
    assert baseline(list(range(8)))[0] == [5, 6, 7]


@pytest.mark.parametrize("level,delay", [("L3", 3), ("L5", 6)])
def test_backfill(tmp_path, level, delay):
    t, c = sample(tmp_path)
    for p in t["roster"]:
        p["level"] = level
    c["scenarios"]["base"]["attrition"] = 0.08
    model = Model(t, c, "base")
    _, metrics, _, events = model.run()
    assert any("Team manager" in e["bucket"] for e in events)
    events = [e for e in events if "Team manager" not in e["bucket"]]
    assert events[0]["month"] == model.months[delay]
    assert metrics[0]["attrition"] == pytest.approx(10 * attrition(0.08))
    assert events[0]["reason"] == "replacement"


def test_lead_queue(tmp_path):
    t, c = sample(tmp_path)
    c.update(recruiting_cap={"Engineering": 2})
    t["roster"].append(
        dict(t["roster"][0], role="Supervisor", track="Manager", employee_id="M")
    )
    c["scenarios"]["base"]["lead"] = 2
    for d in t["drivers"][-12:]:
        d.update(value=1400)
    t["roster"].append(
        dict(
            t["roster"][0],
            status="signed",
            expected_start="2027-03",
            employee_id="Offer",
        )
    )
    t["roster"].append(
        dict(
            t["roster"][0],
            status="open",
            expected_start="2027-03",
            employee_id="Opening",
        )
    )
    _, metrics, _, events = Model(t, c, "base").run()
    assert [e["employee_id"] for e in events[:2]] == ["Offer", "Opening"]
    assert events[0]["month"] == "2027-03"
    assert events[-1]["delay"] == 1
    metrics = [r for r in metrics if r["track"] == "IC"]
    assert metrics[2]["queued"] == 2 and metrics[3]["delayed"] == 2
    assert metrics[2]["capacity"] == 10 and metrics[3]["capacity"] == 10.5


def test_short_and_freeze(tmp_path):
    t, c = sample(tmp_path)
    t["drivers"] = t["drivers"][-14:]
    for d in t["drivers"][-12:]:
        d.update(value=0)
    model = Model(t, c, "base")
    _, r, _, e = model.run()
    assert "Fallback to 2" in model.note and all(
        "Team manager" in x["bucket"] for x in e
    )
    r = [x for x in r if x["track"] == "IC"]
    assert r[-1]["surplus"] == 10 and r[-1]["absorb_months"] is None


def test_portfolio_outputs():
    t = inputs(Path("data/synthetic/normal"))
    assert len(t["roster"]) == 250 and len(set(p["role"] for p in t["roster"])) == 40
    c = config()
    p = portfolio(t, c, "base")
    assert set(r["level"] for r in p["monthly"]) == {
        "company",
        "division",
        "department",
        "team",
    }
    assert {r["method"] for r in p["ratios"]} == {"manager", "leverage", "ratio"}
    assert len(p["benchmarks"]) == 4
    assert all(x["base"] < 400000 for x in p["ledger"] if x["currency"] == "USD")
    root = p["bridge"][0]
    assert root["closing"] == pytest.approx(
        sum(x["closing"] for x in p["bridge"] if x["level"] == "division")
    )
    assert root["closing"] != root["constant_fx"]
    for factor in ("Price", "Volume", "Mix", "AI", "FX"):
        assert root[factor] == pytest.approx(
            sum(x[factor] for x in p["bridge"] if x["level"] == "division")
        )
    assert all(x["workforce"] == x["cash"] + x["contractors"] for x in p["monthly"])
    assert sum(x["contractors"] for x in p["monthly"]) > 0


def test_historical_replay(tmp_path):
    t, c = sample(tmp_path)
    model = Model(t, c, "base")
    historical = [p for p in model.actual if p["month"] >= "2026-01"]
    assert all(
        not r[k] for r in variance(historical, historical, "2026-12") for k in CAUSES
    )
    plan = model.run()[0]
    _, past, rev, rows = splice(model, plan, "2027-06")
    assert all(not x[k] for x in rows for k in CAUSES)
    assert [x["cash"] for x in rev] == [x["cash"] for x in plan]
    actual = deepcopy(past)
    next(p for p in actual if p["track"] == "IC" and p["month"] == "2027-06")["fte"] = (
        0.5
    )
    updates = dict(drivers=generate("ARR", "2027-08", 2000, 5))
    _, history, rev, rows = splice(Model(t, c, "base"), actual, "2027-06", updates)
    assert rev[: len(history)] == history
    assert (
        total([x for x in rev if x["track"] == "IC" and x["month"] == "2027-07"])
        == 10.5
    )
    assert (
        total([x for x in rev if x["track"] == "IC" and x["month"] == "2027-08"])
        == 20.5
    )


@pytest.mark.parametrize("reason", CAUSES)
def test_drift_factors(tmp_path, reason):
    t, c = sample(tmp_path)
    plan = Model(t, c, "base").run()[0]
    changed = deepcopy(plan)
    if reason == "timing":
        changed.pop(0)
    elif reason == "unbudgeted":
        changed.append(dict(changed[0], employee_id="Extra"))
    else:
        changed[0]["cash"] *= 1.2
        changed[0]["local"] *= 1.2
        if reason == "mix":
            changed[0]["level"] = "L6"
    rows = variance(plan, changed, "2027-12")
    for k in CAUSES:
        assert any(abs(r[k]) > 0.01 for r in rows) == (k == reason)
    assert max(abs(x["residual"]) for x in rows) < 0.005


def test_benchmark_aliases(tmp_path):
    c = synthetic(tmp_path, "long_names")
    long = portfolio(inputs(tmp_path), c, "base")
    short = portfolio(inputs("data/synthetic/normal"), config(), "base")
    assert len(long["bridge"][1]["org"]) > 60
    assert long["benchmarks"] == short["benchmarks"]


def test_row_order_independent_including_hire_pay_and_queue():
    t = inputs(Path("data/synthetic/normal"))
    c = config()
    initial = portfolio(t, c, "base")
    t["roster"].reverse()
    assert portfolio(t, c, "base") == initial
    t["roster"] = t["roster"][1::2] + t["roster"][::2]
    assert portfolio(t, c, "base") == initial


def test_promotion_is_price_only(tmp_path):
    t, c = sample(tmp_path)
    t["roster"].append(
        dict(t["roster"][0], track="Manager", role="Supervisor", employee_id="M")
    )
    for p in t["roster"]:
        p.update(base=120000, variable=0, country="US", currency="USD", level="L3")
    c.update(comp={"US": [{"effective": "2024-01"}]}, promotions={"2027-04": ["0"]})
    c["merit"]["rate"] = 0
    result = portfolio(t, c, "base")
    assert not result["events"]
    assert any(x["employee_id"] == "0" and x["level"] == "L4" for x in result["ledger"])
    for b in result["bridge"]:
        assert b["Price"] == pytest.approx(9000)
        assert b["Mix"] == pytest.approx(0, abs=1e-7)
        assert b["net"] == pytest.approx(9000)


@pytest.mark.parametrize("kind", ["open", "signed"])
def test_dated_positions_respect_demand_and_capacity(tmp_path, kind):
    t, c = sample(tmp_path)
    t["roster"].append(
        dict(t["roster"][0], track="Manager", role="Supervisor", employee_id="M")
    )
    t["roster"].append(
        dict(
            t["roster"][0],
            employee_id="future",
            headcount=4,
            status=kind,
            expected_start="2027-03",
        )
    )
    c["recruiting_cap"] = 2
    r = portfolio(t, c, "base")
    assert not r["events"]
    assert len(r["approval_register"]) == 4
    assert {x["status"] for x in r["approval_register"]} == {"held for demand"}
    assert all(x["fte"] == 10 for x in r["ratios"] if x["track"] == "IC")
    for d in t["drivers"][-12:]:
        d["value"] = 1400
    plan = portfolio(t, c, "base")
    assert [e["month"] for e in plan["events"]] == ["2027-03"] * 2 + ["2027-04"] * 2
    assert {e["employee_id"] for e in plan["events"]} == {
        f"future#{n}" for n in range(1, 5)
    }
    assert all(
        e["plan_cash"] > 0 and not e["decision"] for e in plan["approval_register"]
    )


def test_splice_preserves_closed_cash_detail(tmp_path):
    from hre.assurance import PARTS

    t, c = sample(tmp_path)
    m = Model(t, c, "base")
    actual = [x for x in m.run()[0] if x["month"] == "2027-01"]
    first = actual[0]
    was = first["cash"]
    first["local"] += 1000
    for k in PARTS:
        first.pop(k)
    _, past, rev, rows = splice(m, actual, "2027-01")
    x = past[0]
    assert x["cash"] == pytest.approx(was + 1000)
    assert sum(x[k] for k in PARTS) == pytest.approx(x["cash"])
    assert x["component_source"].startswith("estimated")
    assert rows[0]["rate_fx"] == pytest.approx(1000)
    assert all(x["component_source"] == "forecast" for x in rev[len(past) :])
    first["base_cash"] = first["cash"]
    with pytest.raises(ValueError, match="all four"):
        splice(m, actual, "2027-01")
    first.update(base_cash=was + 1000, tax=0, benefits=0, variable_cash=0)
    assert splice(m, actual, "2027-01")[1][0]["component_source"] == "reported"
    first["tax"] = 10
    with pytest.raises(ValueError, match="do not match"):
        splice(m, actual, "2027-01")


def test_monthly_contributions_and_imported_history(tmp_path):
    from hre.assurance import reconcile
    from hre.bridge import FACTORS

    t, c = sample(tmp_path)
    p = portfolio(t, c, "base")
    t["history"] = [
        dict(
            month=x["month"], employee_id=x["employee_id"], local=x["local"], fx=x["fx"]
        )
        for x in Model(t, c, "base").actual
        if x["month"] >= "2026-01"
    ]
    t["history"][0]["local"] += 1000
    r = portfolio(t, c, "base")
    assert r["bridge"][0]["opening"] == pytest.approx(p["bridge"][0]["opening"] + 1000)
    for k in (*FACTORS, "net"):
        assert sum(x[k] for x in r["bridge_monthly"]) == pytest.approx(
            r["bridge"][0][k], abs=1e-6
        )
    reconcile(r)
    r["ledger"][0]["tax"] += 1
    with pytest.raises(ArithmeticError, match="Payroll check"):
        reconcile(r)
    t["history"].pop()
    with pytest.raises(ValueError, match="missing roster"):
        portfolio(t, c, "base")
