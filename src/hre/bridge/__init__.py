"""Exact subset enumeration, including all interactions."""

from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from math import comb, fsum

FACTORS = ("Price", "Volume", "Mix", "AI", "FX")


def shapley(game, n=5):
    """Each predecessor set occurs k!(n-k-1)! times among the n! permutations."""
    v = [game(mask) for mask in range(1 << n)]
    return [
        fsum(
            (v[mask | (1 << i)] - v[mask]) / (n * comb(n - 1, mask.bit_count()))
            for mask in range(1 << n)
            if not mask & (1 << i)
        )
        for i in range(n)
    ]


def rounded(values, unit=1000000, decimals=1):
    step = Decimal(str(unit)).scaleb(-decimals)
    exact = [Decimal(str(v)) / step for v in values]
    units = [int(v.to_integral_value(rounding=ROUND_FLOOR)) for v in exact]
    left = int(sum(exact).quantize(Decimal(1), rounding=ROUND_HALF_UP)) - sum(units)
    order = sorted(range(len(units)), key=lambda i: exact[i] - units[i], reverse=True)
    for i in order[:left]:
        units[i] += 1
    return [Decimal(u).scaleb(-decimals) for u in units]


def decomposition(cells, portfolio_totals=None):
    """Rows are (prior units, unassisted units, plan units, price0, price1, fx0, fx1)."""
    cells = list(cells)
    v0 = fsum(r[0] for r in cells)
    v1 = fsum(r[1] for r in cells)
    if portfolio_totals is not None:
        v0, v1 = portfolio_totals

    # If an entire population disappears, carry the surviving period's mix.
    def terms(r):
        a, b, c, p, q, f, g = r
        before = a / v0 if v0 else (b / v1 if v1 else 0)
        after = b / v1 if v1 else before
        return ((p, q), (before, after), c - b, (f, g))

    data = list(map(terms, cells))

    def game(mask):
        volume = v1 if mask & 2 else v0
        price, mix, fx = mask & 1, (mask >> 2) & 1, mask >> 4
        return fsum(
            p[price] * (volume * s[mix] + (d if mask & 8 else 0)) * f[fx]
            for p, s, d, f in data
        )

    parts = shapley(game)
    opening = fsum(r[0] * r[3] * r[5] for r in cells)
    closing = fsum(r[2] * r[4] * r[6] for r in cells)
    residual = closing - opening - fsum(parts)
    if abs(residual) >= 0.005:
        raise ArithmeticError("Bridge outside half-cent tolerance")
    return dict(
        opening=opening,
        **dict(zip(FACTORS, parts)),
        closing=closing,
        net=closing - opening,
        constant_fx=fsum(r[2] * r[4] * r[5] for r in cells),
        residual=residual,
    )
