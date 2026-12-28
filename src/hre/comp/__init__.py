"""Monthly local payroll. State is per surviving employee, never per group total."""

from hre.io import gap


def payroll(wage, prior, p):
    social = p.get("social", 0) * max(0, min(wage, p.get("cap", 0) - prior))
    ni = p.get("ni", 0) * max(0, wage - p.get("threshold", 0) / 12)
    india = p.get("provident", 0) * min(wage, p.get("monthly_cap", 0))
    if wage <= p.get("esi_limit", 0):
        india += wage * p.get("esi", 0)
    return social + ni + india + wage * p.get("medicare", 0), wage * p.get(
        "benefits", 0
    )


def cycle(rule, month, age):
    if int(month[5:]) not in rule["months"] or age < rule["eligibility"]:
        return 0.0
    return rule["rate"] * (min(1, age / 12) if rule["prorate"] else 1)


def cost(p, month, c, fx, attainment, plan):
    age = gap(month, p["start_date"])
    ramp = c["ramp"][min(age, len(c["ramp"]) - 1)]
    # Grade mix reflects entry grade. Internal grade changes adjust the price of the same seat.
    p.setdefault("bridge_level", p["level"])
    if plan:
        merit = cycle(c["merit"], month, age)
        promotion = 0
        if (
            p["employee_id"] in c.get("promotions", {}).get(month, [])
            and p["level"] != "L7"
        ):
            promotion = cycle(c["promotion"], month, age)
            if promotion:
                p["level"] = "L" + str(int(p["level"][1]) + 1)
        p["base"] *= (1 + merit) * (1 + promotion)
        p["variable"] *= (1 + merit) * (1 + promotion)
    base = p["base"] / 12
    sales = c.get("roles", {}).get(p["role"], {}).get("sales", False)
    variable = p["variable"] / 12 * (attainment * ramp if sales else 1)
    ytd = 0 if month.endswith("-01") else p.get("ytd", 0.0)
    rules = [x for x in c["comp"].get(p["country"], []) if x["effective"] <= month]
    if not rules:
        raise ValueError(
            f"comp.yaml row 1 column {p['country']}: no effective rates for {month}"
        )
    taxes, benefits = payroll(
        base + variable, ytd, max(rules, key=lambda x: x["effective"])
    )
    p["ytd"] = ytd + base + variable
    local = base + variable + taxes + benefits
    return {
        **p,
        "month": month,
        "capacity": p["fte"] * ramp,
        "base_cash": base * fx * p["fte"],
        "variable_cash": variable * fx * p["fte"],
        "tax": taxes * fx * p["fte"],
        "benefits": benefits * fx * p["fte"],
        "local": local,
        "fx": fx,
        "cash": local * fx * p["fte"],
    }
