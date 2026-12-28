from decimal import ROUND_HALF_UP, Decimal
from itertools import permutations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hre.bridge import FACTORS, decomposition, rounded, shapley
from hre.comp import cost, cycle, payroll
from hre.engine.portfolio import ancestors
from hre.io import config


@settings(max_examples=120, derandomize=True, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.integers(0, 5),
            st.integers(0, 150),
            st.integers(0, 150),
            st.integers(0, 250000),
            st.integers(0, 250000),
            st.integers(1, 190),
        ),
        min_size=1,
        max_size=8,
    )
)
def test_portfolios(portfolio):
    for scale in (0.6, 1, 1.6):
        orgs = {}
        for i, a, b, p, q, fx in portfolio:
            r = dict(
                company="Example",
                division=str(i % 2),
                department=str(i % 3),
                team=str(i) if i else "",
            )
            for org in ancestors(r):
                orgs.setdefault(org, []).append(
                    (a, b * scale, b * 0.8 * scale, p, q, 1, fx / 100)
                )
        for group in orgs.values():
            row = decomposition(group)
            assert abs(row["residual"]) < 0.005
            values = [row[k] for k in FACTORS]
            display = rounded(values)
            assert sum(display) == (
                sum(Decimal(str(x)) for x in values) / 10**6
            ).quantize(Decimal(".1"), rounding=ROUND_HALF_UP)
            assert all(v * d >= 0 for v, d in zip(values, map(float, display)))


def test_all_orderings():
    def game(mask):
        return (mask + 4) ** 3 if mask & 1 else mask**2

    totals = [0] * 5
    for order in permutations(range(5)):
        mask = 0
        for i in order:
            nxt = mask | 1 << i
            totals[i] += game(nxt) - game(mask)
            mask = nxt
    assert shapley(game) == pytest.approx([v / 120 for v in totals])
    assert rounded([-1.75, 1.22, -0.03], 1, 1) == [Decimal("-1.8"), Decimal("1.2"), 0]


@pytest.mark.parametrize(
    "factor,cells",
    [
        ("Price", [(1, 1, 1, 10, 20, 1, 1)]),
        ("Volume", [(1, 3, 3, 10, 10, 1, 1)]),
        ("Mix", [(1, 0, 0, 10, 10, 1, 1), (0, 1, 1, 20, 20, 1, 1)]),
        ("AI", [(3, 3, 2, 10, 10, 1, 1)]),
        ("FX", [(1, 1, 1, 10, 10, 1, 2)]),
    ],
)
def test_one_factor(factor, cells):
    r = decomposition(cells)
    assert r[factor] == pytest.approx(r["net"])
    assert all(abs(r[k]) < 1e-8 for k in FACTORS if k != factor)


def test_wage_caps():
    c = config()["comp"]
    us = c["US"][-1]
    tax, benefits = payroll(10000, us["cap"] - 1000, us)
    assert tax == pytest.approx(62 + 145)
    assert benefits == pytest.approx(1450)
    assert payroll(250, 0, c["UK"][-1])[0] == 0
    assert payroll(30000, 0, c["IN"][-1])[0] == pytest.approx(1800)
    assert payroll(15000, 0, c["IN"][-1])[0] == pytest.approx(15000 * 0.1525)


def test_promotion_and_ramp():
    c = config()
    p = dict(
        employee_id="S0010",
        role="Account executive",
        level="L4",
        base=120000.0,
        variable=12000.0,
        country="US",
        fte=1,
        start_date="2026-10",
    )
    assert cycle(c["merit"], "2027-04", 6) == 0.02
    result = cost(p, "2027-04", c, 1, 1.2, True)
    assert result["level"] == "L5" and result["fte"] == 1
    assert result["base"] == pytest.approx(120000 * 1.02 * 1.05)
    assert result["variable_cash"] == pytest.approx(1200 * 1.02 * 1.05)
    p.update(start_date="2027-05")
    assert cost(p, "2027-05", c, 1, 1.2, True)["variable_cash"] == 0
    assert cost(p, "2027-06", c, 1, 1.2, True)["capacity"] == 0.25
