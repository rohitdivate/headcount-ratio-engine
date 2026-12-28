"""A guided first estimate from grouped staffing, with no identifying fields."""

from math import isfinite
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from hre import SCOPE
from hre.export.book import band, header, note, put
from hre.io import config, generate, parse, shift
from hre.theme import NAVY, WHITE

MARK = "FIRST ESTIMATE"
COUNTRIES = {"US": "USD", "UK": "GBP", "IN": "INR", "DE": "EUR"}
FIELDS = [
    "Division",
    "Department",
    "Role",
    "Track",
    "Level",
    "Country",
    "Headcount",
    "Annual base",
    "Variable target",
]
VALUES = [
    ["Commercial", "Sales", "Account executive", "IC", "L3", "US", 10, 90000, 25000],
    ["Commercial", "Sales", "Sales manager", "Manager", "L5", "US", 2, 140000, 40000],
    ["Customer", "Support", "Support specialist", "IC", "L2", "US", 6, 68000, 0],
    ["Customer", "Support", "Support manager", "Manager", "L5", "US", 1, 98000, 0],
]


def template(out, example=False):
    out = Path(out)
    if out.exists() or out.suffix.lower() != ".xlsx":
        raise ValueError("Choose a new file ending in .xlsx")
    wb = Workbook()
    guide = wb.active
    guide.title = "Start here"
    teams = wb.create_sheet("Teams")
    for ws, widths, freeze in [
        (guide, [26, 18, 21, 21, 21, 21], "B5"),
        (teams, [21, 22, 28, 16, 11, 13, 15, 18, 19], "C6"),
    ]:
        ws.sheet_view.showGridLines = False
        ws.sheet_view.zoomScale = 90
        ws.freeze_panes = freeze
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
        ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
        ws.sheet_format.defaultRowHeight = 22
        for j, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(j)].width = width
        put(
            ws,
            1,
            1,
            MARK
            + "    /    "
            + ("SYNTHETIC EXAMPLE" if example else "PRIVATE INPUTS")
            + "    /    "
            + SCOPE,
            ink=WHITE,
            fill=NAVY,
            span=len(widths),
            bold=True,
            size=12,
        )
        ws.row_dimensions[1].height = 32

    def yellow(ws, row, j, value, fmt=None):
        return put(ws, row, j, value, fmt, ink="0000FF", fill="FFF9C4", bold=True)

    put(
        guide,
        2,
        1,
        "What would next year’s workforce cost?",
        span=6,
        ink=NAVY,
        size=19,
        bold=True,
    )
    guide.row_dimensions[2].height = 38
    note(
        guide,
        3,
        "Save a private copy. Fill the yellow cells with values. Keep names, emails and employee IDs out of this file.",
        6,
    )
    band(guide, 4, "01    /    Set the year and demand assumptions", 6)
    for i, (label, value, fmt, desc) in enumerate(
        [
            ("Plan year", 2027, "0", "January through December. Use 2025 or later."),
            (
                "Current ARR",
                8000000 if example else None,
                '"$"#,##0',
                "Latest annual recurring revenue in USD. Used as a flat prior year.",
            ),
            (
                "Annual ARR growth",
                0.2 if example else None,
                "0.0%",
                "Enter a percentage, such as 20%. Growth compounds monthly.",
            ),
            (
                "Annual attrition",
                0.1,
                "0.0%",
                "Expected share leaving in a year. Replace the illustrative default.",
            ),
            (
                "Regular productivity",
                0,
                "0.0%",
                "Annual improvement applied gradually. Leave at zero if uncertain.",
            ),
            (
                "AI ceiling",
                0,
                "0.0%",
                "Maximum workload reduction. Leave at zero without evidence.",
            ),
        ],
        5,
    ):
        put(guide, i, 1, label, bold=True)
        yellow(guide, i, 2, value, fmt)
        put(guide, i, 3, desc, span=4)
    band(
        guide,
        12,
        "02    /    Enter staffing on Teams, then confirm exchange rates for the countries you used",
        6,
    )
    for i, (country, currency) in enumerate(COUNTRIES.items(), 13):
        put(guide, i, 1, f"{country}    /    {currency}", bold=True)
        if i == 13:
            put(guide, i, 2, 1, "0.000000")
        else:
            yellow(guide, i, 2, None, "0.000000")
        put(
            guide,
            i,
            3,
            "Reporting currency. Keep USD fixed at 1."
            if i == 13
            else "USD per "
            + currency
            + ". Leave blank if unused. Constant for both years.",
            span=4,
        )
    band(
        guide,
        18,
        "03    /    Save the file and ask your local assistant to run the estimate",
        6,
    )
    for row, label in enumerate(
        [
            "“Use SKILL.md to plan from this workbook. Show the payroll change, staffing risk and checks first.”",
            "For a command line, use hre plan --workbook starter.xlsx --out estimate --quick",
            "Review the summary. Leave off --quick and choose a new folder for the full Excel and offline report.",
        ],
        19,
    ):
        note(guide, row, label, 6)
    band(
        guide,
        23,
        "Before approval    /    Replace estimates with validated operating inputs",
        6,
    )
    for row, label in enumerate(
        [
            "The opening estimate assumes today’s teams and rates for all prior months. Compare it with actual payroll.",
            "All IC roles follow ARR. Allow up to eight ICs per manager, a two-month hiring lead and a four-month ramp.",
            "This estimate uses target variable pay, 4% April merit and illustrative country charges. No contractors or promotions.",
            "For changing FX, other drivers, historical payroll or individual hires, use the full input files described in README.md.",
        ],
        24,
    ):
        note(guide, row, label, 6)
    put(
        teams,
        2,
        1,
        "One line per group with the same role, grade, country and pay",
        span=9,
        ink=NAVY,
        size=16,
        bold=True,
    )
    teams.row_dimensions[2].height = 32
    note(
        teams,
        3,
        "Enter annual base and variable target per person in local currency. Use zero for no variable pay. Include managers on separate rows.",
        9,
    )
    note(
        teams,
        4,
        "Synthetic example only    /    Commercial   |   Sales   |   Account executive   |   IC   |   L3   |   US   |   10   |   90,000   |   25,000",
        9,
    )
    header(teams, 5, FIELDS)
    for row in range(6, 36):
        for j, v in enumerate(
            VALUES[row - 6] if example and row < 6 + len(VALUES) else [None] * 9, 1
        ):
            yellow(teams, row, j, v, "#,##0" if j >= 7 else None)
    for column, options in [
        ("D", "IC,Manager"),
        ("E", "L1,L2,L3,L4,L5,L6,L7"),
        ("F", ",".join(COUNTRIES)),
    ]:
        rule = DataValidation(
            type="list", formula1='"' + options + '"', showErrorMessage=True
        )
        teams.add_data_validation(rule)
        rule.add(column + "6:" + column + "10000")
    out.parent.mkdir(exist_ok=True, parents=True)
    wb.save(out)


def load(path):
    wb = load_workbook(path, read_only=True, data_only=False)
    try:
        if not {"Start here", "Teams"} <= set(wb.sheetnames):
            raise ValueError("Use the starter template with Start here and Teams tabs")
        g = wb["Start here"]
        t = wb["Teams"]
        if not str(g["A1"].value).startswith(MARK) or [x.value for x in t[5]] != FIELDS:
            raise ValueError("Teams row 5: restore the original template headers")
        sample = "SYNTHETIC" in g["A1"].value

        def number(row, low, high=float("inf")):
            x = g[f"B{row}"].value
            if type(x) not in (float, int) or not isfinite(x) or not low <= x <= high:
                raise ValueError(
                    f"Start here!B{row}: check {g['A' + str(row)].value}. Paste a numeric value."
                )
            return x

        year = number(5, 2025, 9999)
        if int(year) != year:
            raise ValueError("Start here!B5: enter a whole year")
        start = f"{int(year)}-01"
        arr = number(6, 1e-8)
        growth = number(7, -0.999999)
        attrition = number(8, 0, 1)
        regular = number(9, 0)
        ai = number(10, 0, 0.999999)
        rows = []
        fx = {"USD": number(13, 1, 1)}
        names = "division department role track level country headcount avg_comp variable".split()
        for i, values in enumerate(t.iter_rows(min_row=6, values_only=True), 6):
            if all(v is None for v in values):
                continue
            for j, v in enumerate(values):
                if (
                    j >= 9
                    or v is None
                    or str(v).startswith("=")
                    or (j < 6 and not isinstance(v, str))
                ):
                    raise ValueError(
                        f"Teams!{get_column_letter(j + 1)}{i}: enter a plain value under each heading"
                    )
            row = {
                k: v.strip() if isinstance(v, str) else v
                for k, v in zip(names, values, strict=True)
            }
            country = row["country"]
            if country not in COUNTRIES:
                raise ValueError(f"Teams!F{i}: choose US, UK, IN or DE")
            cur = COUNTRIES[country]
            fx[cur] = (
                number(13 + list(COUNTRIES).index(country), 1e-10)
                if cur != "USD"
                else 1
            )
            # Validate each row at its original position, including after skipped lines.
            parse(pd.DataFrame([dict(row, company="Plan")]), "Teams", "roster", first=i)
            rows.append(
                dict(
                    row, company="Synthetic example" if sample else "Plan", currency=cur
                )
            )
        if not rows:
            raise ValueError("Teams!A6: enter at least one group")
    finally:
        wb.close()
    c = config()
    c.update(
        start=start,
        starter=True,
        synthetic=sample,
        leverage={},
        roles={},
        promotions={},
        recruiting_cap=None,
    )
    c["ai"].update(start=shift(start, 1), midpoint=shift(start, 5))
    c["scenarios"]["base"].update(
        growth=growth, productivity=regular, ai=ai, attrition=attrition
    )
    old = shift(start, -12)
    drivers = (
        generate("ARR", old, arr, 12)
        + generate("ARR", shift(start, -1), arr, 13, annual=growth)[1:]
    )
    tables = dict(
        roster=parse(pd.DataFrame(rows), "Teams", "roster", first=6),
        drivers=drivers,
        fx=[
            dict(month=d["month"], currency=k, rate=v)
            for d in drivers
            for k, v in fx.items()
        ],
    )
    return tables, c
