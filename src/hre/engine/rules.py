from math import ceil, exp, log

from hre.io import gap


def hires(need, staff):
    return max(0, ceil(need - staff - 1e-10))


def managers(ics, count, bounds):
    return ceil(ics / bounds["max"]), count > 0 and ics / count < bounds["min"]


def attrition(annual):
    if not 0 <= annual <= 1:
        raise ValueError("Annual attrition must be between 0 and 1")
    return 1 - (1 - annual) ** (1 / 12)


def lag(level, c):
    return c["backfill"]["senior" if int(level[1]) >= 5 else "standard"]


def absorb(active, target, rate):
    if target >= active - 1e-9:
        return 0
    if rate == 1:
        return 1
    if rate <= 0 or target <= 0:
        return None
    return ceil(log(target / active) / log(1 - rate))


def gain(role, month, c, s, enabled=True):
    if not enabled:
        return 0.0, 0.0
    rule = c.get("roles", {}).get(role, {})
    a = c["ai"] | rule.get("ai", {})
    regular = (
        rule.get("productivity", s["productivity"])
        * max(0, gap(month, c["start"]) + 1)
        / 12
    )
    ai = 0
    if month >= a["start"]:
        ai = a.get("ceiling", s["ai"]) / (
            1 + exp(min(700, -a["steepness"] * gap(month, a["midpoint"])))
        )
    ai = c.get("overrides", {}).get(role, {}).get(month, ai)
    if not 0 <= ai < 1:
        raise ValueError(f"overrides row {month} column {role}: expected [0,1)")
    return regular, ai


def required(value, ratio, regular, ai, rule):
    if not ratio:
        return 0
    capacity = ratio * (1 + regular) / (1 - ai)
    if rule.get("ai_mode") == "cap":
        capacity = min(capacity, rule["cap"])
    return value / capacity
