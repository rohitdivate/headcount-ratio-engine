"""All records and rates here are invented. Never import operational data."""

from pathlib import Path

import pandas as pd

from hre.io import config, generate, shift, write

FIXTURES = ("normal", "scale", "contraction", "long_names", "fx_shock", "tiny")
TEAMS = [
    (
        "Engineering",
        "Platform",
        "Core",
        "Platform developer|Site engineer|Systems analyst",
    ),
    (
        "Engineering",
        "Platform",
        "Data",
        "Data engineer|Data scientist|Analytics developer",
    ),
    (
        "Engineering",
        "Applications",
        "Product",
        "Product developer|Test engineer|UX designer",
    ),
    (
        "Commercial",
        "Sales",
        "Field",
        "Account executive|Solutions engineer|Sales associate",
    ),
    ("Commercial", "Sales", "Expansion", "Account manager|Sales analyst|Channel lead"),
    (
        "Commercial",
        "Marketing",
        "Demand",
        "Campaign lead|Content editor|Events producer",
    ),
    (
        "Customer",
        "Experience",
        "Support",
        "Support associate|Service analyst|Support engineer",
    ),
    (
        "Customer",
        "Experience",
        "Adoption",
        "Success partner|Onboarding advisor|Trainer",
    ),
    (
        "Customer",
        "Delivery",
        "Launch",
        "Implementation lead|Delivery specialist|Project analyst",
    ),
    ("G&A", "Operations", "People", "Recruiter|Controller|People partner"),
]


def synthetic(folder, fixture="normal"):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    c = config()
    c["fixture"] = fixture
    if fixture == "contraction":
        for s in c["scenarios"].values():
            s.update(growth=-0.38, ai=0.6, attrition=0.63)
        c["merit"]["rate"] = 0
    copies = 3 if fixture == "scale" else 1
    geo = [("US", "USD", 1, 1), ("UK", "GBP", 0.81, 0.8), ("IN", "INR", 83, 0.32)]
    if fixture == "fx_shock":
        geo[2] = ("DE", "EUR", 0.92, 0.73)
    people = []
    for t, (division, dept, team, roles) in enumerate(TEAMS):
        if fixture == "long_names":
            suffix = " and cross-regional customer infrastructure planning services"
            c.setdefault("benchmark_divisions", {})[division] = division + suffix
            if division in c["leverage"]:
                c["leverage"][division + suffix] = c["leverage"].pop(division)
            division += suffix
            dept += suffix
            team += suffix
        for j in range(25 * copies):
            i = len(people) + 1
            k = j % 25
            manager = k >= 22
            country, cur, per, parity = geo[(k % 3 + t) % 3]
            level = 6 if manager else 2 + k % 3
            sales = t in (3, 4)
            pay = (
                (74000 + level * 22800 + 5000 * (t % 3))
                * per
                * parity
                * (1.6 if copies > 1 else 1)
            )
            if fixture == "tiny":
                pay /= 2000
            people.append(
                dict(
                    employee_id=f"S{i:04}",
                    company="Synthetic SaaS",
                    division=division,
                    department=dept,
                    team=team,
                    role=(TEAMS[t][2] + " manager")
                    if manager
                    else roles.split("|")[k % 3],
                    level=f"L{level}",
                    track="Manager" if manager else "IC",
                    country=country,
                    currency=cur,
                    start_date=shift("2023-01", (i * 7) % 45),
                    end_date="",
                    status="active",
                    base=round(pay, 2),
                    variable=round(pay * (0.42 if sales else 0.08), 2),
                    employment_type="FTE",
                )
            )
    drivers = []
    for name, value in [
        ("ARR", 31000000),
        ("customers", 2550),
        ("tickets", 11500),
        ("attainment", 1),
    ]:
        drivers.extend(
            generate(name, "2025-01", value, 36, 0 if name == "attainment" else 0.24)
        )
    if fixture == "tiny":
        for d in drivers:
            if d["driver"] == "ARR":
                d["value"] /= 5000
            if d["driver"] == "tickets":
                d["value"] = 0
    fx = []
    contractors = []
    for i in range(36):
        m = shift("2025-01", i)
        for country, cur, per, _ in geo:
            shock = (
                (0.58 if cur == "GBP" else 1.48)
                if fixture == "fx_shock" and i >= 24
                else 1
            )
            rate = 1 if cur == "USD" else round(shock * (1 + i * 0.0015) / per, 9)
            fx.append(dict(month=m, currency=cur, rate=rate))
            contractors.append(
                {k: people[0][k] for k in ("company", "division", "department", "team")}
                | dict(
                    month=m,
                    country=country,
                    currency=cur,
                    spend=per * (6 if fixture == "tiny" else 12500),
                )
            )
    for name, rows in dict(
        roster=people, drivers=drivers, fx=fx, contractors=contractors
    ).items():
        write(pd.DataFrame(rows), folder / (name + ".csv"))
    (folder / "README.md").write_text(
        "Synthetic planning data only. No real individuals or company records.\n"
    )
    return c
