"""Workbook builder. Each formula has an independently calculated Python expectation."""

import json

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.data_source import AxDataSource, StrRef
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.image import Image
from openpyxl.drawing.text import (
    CharacterProperties,
    Paragraph,
    ParagraphProperties,
)
from openpyxl.drawing.text import Font as Face
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.datavalidation import DataValidation

from hre import SCOPE
from hre.bridge import FACTORS
from hre.display import money
from hre.theme import BODY, MUTED, NAVY, PANEL, WHITE

MONEY = '"$"#,##0;("$"#,##0);"-"'
NUM = '#,##0.0;(#,##0.0);"-"'
PCT = '0.0%;(0.0%);"-"'
RATIO = '0.0"x"'
TABS = [
    "Exec Summary",
    "Scenarios",
    "Org",
    "Monthly HC",
    "Cost",
    "Ratios & AI",
    "Inputs",
]


def put(
    ws,
    row,
    j,
    value,
    fmt=None,
    ink=BODY,
    fill=None,
    bold=False,
    size=10,
    align=None,
    span=1,
    rule=None,
):
    if span > 1:
        ws.merge_cells(
            start_row=row, start_column=j, end_row=row, end_column=j + span - 1
        )
    cell = ws.cell(row, j)
    cell.value = value
    if (
        isinstance(value, str)
        and value.startswith("=")
        and ink not in ("008000", "000000")
    ):
        cell.data_type = "s"
    cell.font = Font(name="Arial", size=size, bold=bold, color=ink.lstrip("#"))
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill.lstrip("#"))
    cell.alignment = Alignment(
        horizontal=align or ("right" if fmt else "left"),
        vertical="center",
        shrink_to_fit=not fmt,
        indent=1 if span > 1 else 0,
    )
    if fmt:
        cell.number_format = fmt
    if rule:
        cell.border = Border(
            top=Side(style="thin", color="051C2C"),
            bottom=Side(style="double", color="051C2C") if rule == "grand" else Side(),
        )
    return cell


def header(ws, row, labels):
    for i, v in enumerate(labels, 1):
        put(
            ws,
            row,
            i,
            v,
            ink=WHITE,
            fill=NAVY,
            bold=True,
            size=11,
            align="left" if i == 1 else "right",
        )
    ws.row_dimensions[row].height = 24


def band(ws, row, label, end=9):
    put(ws, row, 1, label, ink=NAVY, fill="E6EEF2", size=11, bold=True, span=end)
    ws.row_dimensions[row].height = 22


def note(ws, row, text, end=9):
    put(ws, row, 1, text, ink=MUTED, span=end)
    ws.row_dimensions[row].height = 21


def setup(ws, title, c, n=9, last=34):
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "B6"
    ws.sheet_view.zoomScale = 85
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
    ws.print_area = f"A1:{col(n)}{last}"
    ws.print_options.horizontalCentered = True
    ws.print_options.verticalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.34
    ws.page_margins.top = ws.page_margins.bottom = 0.35
    ws.sheet_format.defaultRowHeight = 18
    for i in range(1, n + 1):
        ws.column_dimensions[col(i)].width = (
            15.2 if n == 12 else (25 if i == 1 else 16.5)
        )
    ws.row_dimensions[1].height = 24
    ws.row_dimensions[2].height = 34
    ws.row_dimensions[3].height = 23
    source = "SYNTHETIC DEMO" if c.get("synthetic") else "PLANNING INPUTS"
    put(
        ws,
        1,
        1,
        f"0{TABS.index(ws.title) + 1}    /    WORKFORCE PLAN      +      {source}      /      {c['start'][:4]}",
        ink=WHITE,
        fill=NAVY,
        bold=True,
        span=n,
    )
    put(ws, 2, 1, title, ink=NAVY, bold=True, size=12, span=n)
    note(ws, 3, SCOPE + "    |    USD at monthly FX    |    " + c["baseline"], n)


def native(ws, start, end, field, anchor, title, maximum, fmt):
    ch = BarChart()
    ch.type = "col"
    ch.gapWidth = 55
    ch.add_data(Reference(ws, min_col=field, min_row=start, max_row=end))
    series = ch.series[0]
    series.cat = AxDataSource(strRef=StrRef(f=f"'{ws.title}'!$A${start}:$A${end}"))
    series.graphicalProperties.noFill = True
    series.graphicalProperties.line.solidFill = NAVY[1:]
    series.graphicalProperties.line.width = 21000
    ch.legend = None
    ch.y_axis.scaling.min = 0
    ch.y_axis.scaling.max = max(maximum * 1.34, 1)
    ch.y_axis.majorGridlines = None
    ch.y_axis.delete = True
    ch.x_axis.tickLblPos = "low"
    ch.x_axis.delete = False
    ch.x_axis.majorGridlines = None
    ch.x_axis.tickLblSkip = 1
    ch.width = 31.1
    ch.height = 7.0

    def textprops():
        font = CharacterProperties(
            latin=Face(typeface="Arial"), sz=1000, solidFill=NAVY[1:], b=True
        )
        return RichText(
            p=[Paragraph(pPr=ParagraphProperties(defRPr=font), endParaRPr=font)]
        )

    ch.x_axis.txPr = textprops()
    ch.dLbls = DataLabelList()
    ch.dLbls.showVal = True
    ch.dLbls.showLegendKey = False
    ch.dLbls.showCatName = False
    ch.dLbls.showSerName = False
    ch.dLbls.dLblPos = "outEnd"
    ch.dLbls.numFmt = fmt
    ch.dLbls.txPr = textprops()
    ch.graphical_properties = GraphicalProperties(noFill=True)
    ch.graphical_properties.line.noFill = True
    band(ws, anchor - 1, title)
    ws.add_chart(ch, f"A{anchor}")


def workbook(results, c, images, out):
    wb = Workbook()
    wb.remove(wb.active)
    ex, sc, org, hc, cost, ratio, inp = [wb.create_sheet(n) for n in TABS]
    focus = "base" if "base" in results else next(iter(results))
    names = list(results)
    b = results[focus]["bridge"][0]
    main = {
        k: [r for r in v["monthly"] if r["org"] == v["root"]]
        for k, v in results.items()
    }
    c = dict(c, baseline=results[focus]["note"])
    n = len(main[focus])
    expected = {w.title: {} for w in wb}

    def formula(ws, row, j, expression, value, fmt=NUM, **kw):
        cell = put(
            ws,
            row,
            j,
            "=" + expression,
            fmt,
            ink="008000" if "!" in expression else "000000",
            **kw,
        )
        expected[ws.title][cell.coordinate] = value

    def link(ws, row, j, other, at, fmt=NUM, **kw):
        formula(
            ws, row, j, f"'{other.title}'!{at}", expected[other.title][at], fmt, **kw
        )

    def override(row, j, v, fmt=RATIO):
        put(inp, row, j, v, fmt, "0000FF", "FFF9C4")

    setup(
        inp,
        "Planning assumptions   /   Adjust the yellow cells to stress the live schedules",
        c,
    )
    header(
        inp,
        5,
        [
            "Scenario",
            "FTE index",
            "Pay index",
            "FX index",
            "Vendor index",
            "Growth",
            "Regular",
            "AI ceiling",
            "Attrition",
        ],
    )
    idx = {}
    changed, stress = [], []
    for i, name in enumerate(names, 6):
        idx[name] = i
        put(inp, i, 1, name.title(), bold=True)
        for j in range(2, 6):
            override(i, j, 1)
            stress.append(f"{col(j)}{i}<>1")
        for j, k in enumerate(("growth", "productivity", "ai", "attrition"), 6):
            value = c["scenarios"][name][k]
            override(i, j, value, PCT)
            ref = f"{col(j)}{i}"
            changed.extend(
                [f"NOT(ISNUMBER({ref}))", f"ROUND({ref},10)<>ROUND({value},10)"]
            )
    for cells, low, high in [
        ("B6:E", 0, None),
        ("F6:F", -0.999999, None),
        ("G6:G", 0, None),
        ("H6:H", 0, 0.999999),
        ("I6:I", 0, 1),
    ]:
        rule = DataValidation(
            type="decimal",
            operator="between" if high else "greaterThanOrEqual",
            formula1=str(low),
            formula2=str(high) if high else None,
            showErrorMessage=True,
        )
        rule.errorTitle = "Check this assumption"
        rule.error = f"Enter a value of at least {low}" + (
            f" and at most {high}." if high else "."
        )
        inp.add_data_validation(rule)
        rule.add(cells + str(5 + len(names)))
    published = "Published inputs   /   Schedules and exhibits agree"
    stale = "Refresh required   /   Save and run hre refresh before using this plan"
    sensitivity = (
        "Sensitivity only   /   Schedules changed, exhibits show the original plan"
    )
    expression = f'IFERROR(IF(OR({",".join(changed)}),"{stale}",IF(OR({",".join(stress)}),"{sensitivity}","{published}")),"{stale}")'
    formula(inp, 11, 1, expression, published, None, span=9, fill="FFF9C4", bold=True)
    note(
        inp,
        10,
        "B:E change live schedules. To replan hiring, reset B:E to 1, edit F:I, save and follow row 33.",
    )
    band(inp, 12, "01    /    Hiring policy and pay cycles")
    policies = [
        ("Stage", c["stage"]),
        ("Ramp", " / ".join(f"{x:.0%}" for x in c["ramp"])),
        ("Standard lag", str(c["backfill"]["standard"]) + " months"),
        ("Senior lag", str(c["backfill"]["senior"]) + " months"),
        ("Manager span", f"{c['span']['min']} to {c['span']['max']}"),
        ("Merit", f"{c['merit']['rate']:.1%}"),
        ("Promotion", f"{c['promotion']['rate']:.1%}"),
        ("Recruiting limit", str(c.get("recruiting_cap", "Unlimited"))),
        (
            "Request lead",
            ", ".join(f"{k.title()} {c['scenarios'][k]['lead']} months" for k in names),
        ),
    ]
    for i, (k, v) in enumerate(policies, 13):
        put(inp, i, 1, k, bold=True)
        put(inp, i, 2, v, ink="0000FF", span=8, fill=PANEL if i % 2 else WHITE)
    band(inp, 23, "02    /    How to read this workbook")
    for i, text in enumerate(
        [
            "Blue values are engine inputs. Green formulas link schedules. Black formulas calculate on this sheet.",
            "The executive exhibits capture the published run. Rebuild from source to refresh images and Shapley attribution.",
            "Below this page are monthly engine ranges, org rollups, benchmarks, bridge components and the full policy record.",
            "The plan carries fractional expected attrition. Requests are whole positions. Contractors sit outside payroll.",
            "Every schedule starts with the selected case. Scroll below its print area for detail across scenarios.",
        ],
        24,
    ):
        note(inp, i, text)
    band(inp, 31, "03    /    Source and scope")
    note(
        inp,
        32,
        "Source: headcount-ratio-engine "
        + ("synthetic demo" if c.get("synthetic") else "planning run")
        + "   |   "
        + SCOPE,
    )
    note(
        inp,
        33,
        "Ask your agent to refresh this workbook from the original run, or use hre refresh --run PLAN --workbook EDITED.xlsx --out NEW",
    )
    note(
        inp,
        34,
        "Run "
        + c["run_id"]
        + "    |    Original driver growth basis "
        + f"{c['driver_growth_basis']:.2%}",
    )
    r = 37
    months = {}
    orgrows = {}
    bridges = {}
    fields = [
        "fte",
        "capacity",
        "starts",
        "attrition",
        "queued",
        "delayed",
        "required",
        "surplus",
        "base_cash",
        "variable_cash",
        "tax",
        "benefits",
        "contractors",
        "prior",
        "prior_fte",
        "pending",
    ]
    for name, res in results.items():
        band(inp, r, name.title() + "   /   Monthly engine output")
        header(inp, r + 1, ["Org", "Month", *fields])
        for x in res["monthly"]:
            if x["org"] == res["root"]:
                months[name, x["month"]] = r + 2
            orgrows.setdefault((name, x["org"]), []).append(r + 2)
            put(inp, r + 2, 1, x["org"])
            put(inp, r + 2, 2, x["month"])
            for j, k in enumerate(fields, 3):
                put(inp, r + 2, j, x[k], MONEY if 11 <= j <= 16 else NUM, ink="0000FF")
            r += 1
        r += 4
        header(inp, r, ["Org", "Prior", *FACTORS, "Plan", "Constant FX"])
        for x in res["bridge"]:
            r += 1
            bridges[name, x["org"]] = r
            put(inp, r, 1, x["org"])
            for j, k in enumerate(("opening", *FACTORS, "closing", "constant_fx"), 2):
                put(inp, r, j, x[k], MONEY, ink="0000FF")
        r += 3
    band(inp, r, "Policy record   /   Run configuration")

    def flatten(obj, prefix=""):
        for k, v in obj.items():
            if isinstance(v, dict):
                yield from flatten(v, prefix + k + ".")
            else:
                yield prefix + k, json.dumps(v, ensure_ascii=False)

    for field, v in flatten(c):
        r += 1
        put(inp, r, 1, field, span=4)
        put(inp, r, 5, v, ink="0000FF", span=5)
    for j in range(10, 19):
        inp.column_dimensions[col(j)].width = 18

    def adj(name, keys, row):
        return "".join(f"*'Inputs'!${k}${idx[name]}" for k in keys)

    def monthly_field(ws, row, j, name, x, k, indices="", fmt=NUM):
        ir = months[name, x["month"]]
        formula(
            ws,
            row,
            j,
            f"'Inputs'!{col(3 + fields.index(k))}{ir}" + adj(name, indices, ir),
            x[k],
            fmt,
        )

    setup(
        hc,
        f"{focus.title()} headcount ends at {main[focus][-1]['fte']:,.1f} expected FTE",
        c,
        last=24 + n,
    )
    setup(
        cost,
        f"{focus.title()} payroll totals {money(b['closing'])} before contractors",
        c,
        last=24 + n,
    )
    starts = {}
    for i, name in enumerate([focus] + [k for k in names if k != focus]):
        start = 6 if not i else 30 + n + (i - 1) * (n + 5)
        starts[name] = start
        band(hc, start - 2, name.title() + "   /   Hiring and productive capacity")
        band(cost, start - 2, name.title() + "   /   Monthly cash schedule in USD")
        header(
            hc,
            start - 1,
            [
                "Month",
                "Prior FTE",
                "Plan FTE",
                "Productive",
                "Starts",
                "Attrition",
                "Queue",
                "Delayed",
                "Surplus",
            ],
        )
        header(
            cost,
            start - 1,
            [
                "Month",
                "Base",
                "Variable",
                "Tax",
                "Benefits",
                "Cash comp",
                "Vendors",
                "Workforce",
                "Prior cash",
            ],
        )
        for t, x in enumerate(main[name], start):
            for ws in (hc, cost):
                put(ws, t, 1, x["month"], bold=True)
            for j, k in enumerate(
                [
                    "prior_fte",
                    "fte",
                    "capacity",
                    "starts",
                    "attrition",
                    "queued",
                    "delayed",
                    "surplus",
                ],
                2,
            ):
                monthly_field(hc, t, j, name, x, k, "" if k == "prior_fte" else "B")
            for j, k in enumerate(["base_cash", "variable_cash", "tax", "benefits"], 2):
                monthly_field(cost, t, j, name, x, k, "BCD", MONEY)
            formula(
                cost, t, 6, f"SUM(B{t}:E{t})", x["cash"], MONEY, bold=True, fill=PANEL
            )
            monthly_field(cost, t, 7, name, x, "contractors", "DE", MONEY)
            formula(cost, t, 8, f"SUM(F{t}:G{t})", x["workforce"], MONEY)
            monthly_field(cost, t, 9, name, x, "prior", "", MONEY)
        end = start + n
        for ws in (hc, cost):
            put(
                ws,
                end,
                1,
                "FY total" if ws == cost else "Exit / flows",
                bold=True,
                rule="grand",
            )
            for j in range(2, 10):
                l = col(j)
                add = ws == cost or j in (5, 6, 8)
                formula(
                    ws,
                    end,
                    j,
                    f"SUM({l}{start}:{l}{end - 1})" if add else f"{l}{end - 1}",
                    sum(expected[ws.title][l + str(t)] for t in range(start, end))
                    if add
                    else expected[ws.title][l + str(end - 1)],
                    MONEY if ws == cost else NUM,
                    bold=True,
                    rule="grand",
                )
    smallest = b["closing"] < 1e6
    fmt = '"$"0.0,"k"' if smallest else '"$"0.0,,"M"'
    for ws, field, label, number in [
        (hc, 3, "Expected FTE by month   /   Plan", "0.0"),
        (cost, 6, "Cash compensation by month   /   Plan", fmt),
    ]:
        native(
            ws,
            6,
            5 + n,
            field,
            9 + n,
            label,
            max(expected[ws.title][col(field) + str(i)] for i in range(6, 6 + n)),
            number,
        )
        note(
            ws,
            23 + n,
            "Source: monthly engine output    |    "
            + SCOPE
            + "    |    Outlined bars show plan",
        )
    setup(sc, "Scenario comparison   /   Annual payroll and hiring capacity", c)
    header(
        sc,
        5,
        [
            "Scenario",
            "Exit FTE",
            "Starts",
            "Delayed",
            "Prior cash",
            "Plan cash",
            "Change",
            "Growth",
            "Workforce",
        ],
    )
    for i, name in enumerate(names, 6):
        end = starts[name] + n
        put(sc, i, 1, name.title(), bold=True)
        for j, ws, key in [
            (2, hc, "C"),
            (3, hc, "E"),
            (4, hc, "H"),
            (5, cost, "I"),
            (6, cost, "F"),
            (9, cost, "H"),
        ]:
            link(
                sc,
                i,
                j,
                ws,
                key + str(end),
                NUM if ws == hc else MONEY,
                bold=j == 6,
                fill=PANEL if j == 6 else WHITE,
            )
        prior, plan = expected[sc.title][f"E{i}"], expected[sc.title][f"F{i}"]
        formula(sc, i, 7, f"F{i}-E{i}", plan - prior, MONEY)
        formula(
            sc,
            i,
            8,
            f"IFERROR(G{i}/E{i},0)",
            (plan - prior) / prior if prior else 0,
            PCT,
        )
    native(
        sc,
        6,
        5 + len(names),
        6,
        12,
        "Annual cash plan   /   Common scale in USD",
        max(x["bridge"][0]["closing"] for x in results.values()),
        fmt,
    )
    band(
        sc,
        25,
        "Annual contribution by factor   /   Exact Shapley attribution at published inputs",
    )
    header(sc, 26, ["Scenario", "Prior", *FACTORS, "Plan", "Check"])
    for i, name in enumerate(names, 27):
        put(sc, i, 1, name.title(), bold=True)
        d = bridges[name, results[name]["root"]]
        a = idx[name]
        for j, k in enumerate(("opening", *FACTORS), 2):
            mult = {
                3: f"*('Inputs'!C{a}-1)",
                4: f"*'Inputs'!C{a}*('Inputs'!B{a}-1)",
                7: f"*'Inputs'!C{a}*'Inputs'!B{a}*('Inputs'!D{a}-1)",
            }
            delta = f"+'Inputs'!H{d}" + mult[j] if j in mult else ""
            formula(
                sc,
                i,
                j,
                f"'Inputs'!{col(j)}{d}" + delta,
                results[name]["bridge"][0][k],
                MONEY,
            )
        formula(
            sc, i, 8, f"F{a}", results[name]["bridge"][0]["closing"], MONEY, bold=True
        )
        formula(sc, i, 9, f"ROUND(H{i}-SUM(B{i}:G{i}),2)", 0, MONEY)
    note(
        sc,
        32,
        "Source: planning engine    |    Residual $0.00 at published inputs    |    Workforce adds contractors",
    )
    setup(org, "Organization   /   Annual cash cost by division and department", c)
    r = 5
    for name in [focus] + [k for k in names if k != focus]:
        records = results[name]["bridge"]

        def table_rows(records, r, tag):
            band(org, r - 1, tag)
            header(
                org,
                r,
                [
                    "Group",
                    "Prior cash",
                    "Plan cash",
                    "Change",
                    "Exit FTE",
                    "Required",
                    "Queue",
                    "Constant FX",
                    "Vendors",
                ],
            )
            for x in records:
                r += 1
                full = x["org"]
                label = full.split("/")[-1]
                pos = orgrows[name, full]
                ir = bridges[name, full]
                put(
                    org,
                    r,
                    1,
                    label if len(label) <= 23 else label[:20] + "...",
                    bold=True,
                )
                for j, l, k, indices in [
                    (2, "B", "opening", ""),
                    (3, "H", "closing", "BCD"),
                    (8, "I", "constant_fx", "BC"),
                ]:
                    formula(
                        org,
                        r,
                        j,
                        f"'Inputs'!{l}{ir}" + adj(name, indices, r),
                        x[k],
                        MONEY,
                    )
                formula(org, r, 4, f"C{r}-B{r}", x["net"], MONEY)
                last = [p for p in results[name]["monthly"] if p["org"] == full]
                for j, k, l in [
                    (5, "fte", "C"),
                    (6, "required", "I"),
                    (7, "queued", "G"),
                ]:
                    formula(
                        org,
                        r,
                        j,
                        f"'Inputs'!{l}{pos[-1]}" + adj(name, "B", r),
                        last[-1][k],
                        NUM,
                    )
                formula(
                    org,
                    r,
                    9,
                    f"SUM('Inputs'!O{pos[0]}:O{pos[-1]})" + adj(name, "DE", r),
                    sum(p["contractors"] for p in last),
                    MONEY,
                )
            return r + 4

        for depth in ("division", "department", "team", "company"):
            if name == focus and (
                depth == "team" or r + sum(x["level"] == depth for x in records) >= 29
            ):
                r = max(39, r)
            r = table_rows(
                [x for x in records if x["level"] == depth],
                r,
                name.title() + "   /   " + depth.title(),
            )
    band(org, 29, "Reconciliation   /   Company total")
    header(
        org,
        31,
        [
            "Scenario",
            "Prior cash",
            "Plan cash",
            "Change",
            "Exit FTE",
            "Starts",
            "Delayed",
            "Growth",
            "Workforce",
        ],
    )
    for j, l in enumerate(("A", "E", "F", "G", "B", "C", "D", "H", "I"), 1):
        if j == 1:
            put(org, 32, 1, focus.title(), bold=True, rule="grand")
        else:
            link(
                org,
                32,
                j,
                sc,
                l + str(idx[focus]),
                MONEY if j in (2, 3, 4, 9) else PCT if j == 8 else NUM,
                rule="grand",
                bold=True,
            )
    note(
        org,
        33,
        "Source: monthly engine output   |   Team detail and scenario breakdowns follow below.",
    )
    r = inp.max_row + 2
    setup(
        ratio,
        "Capacity and AI   /   Required staffing, ramp and stage benchmarks",
        c,
        last=22 + n,
    )
    for i, name in enumerate([focus] + [k for k in names if k != focus]):
        start = 6 + i * (n + 24)
        band(
            ratio, start - 2, name.title() + "   /   Coverage includes onboarding ramp"
        )
        header(
            ratio,
            start - 1,
            [
                "Month",
                "Required",
                "Plan FTE",
                "Productive",
                "Coverage",
                "Surplus",
                "In pipeline",
                "Backlog",
                "Delayed",
            ],
        )
        for t, x in enumerate(main[name], start):
            put(ratio, t, 1, x["month"])
            for j, k in [
                (2, "required"),
                (3, "fte"),
                (4, "capacity"),
                (6, "surplus"),
                (7, "pending"),
                (8, "queued"),
                (9, "delayed"),
            ]:
                monthly_field(ratio, t, j, name, x, k, "B")
            formula(
                ratio,
                t,
                5,
                f"IFERROR(D{t}/B{t},0)",
                x["coverage"],
                PCT,
                bold=True,
                fill=PANEL,
            )
        z = start + n + 2
        band(
            ratio,
            z - 1,
            c["stage"] + "   /   Reference points only, review deviations above 20%",
        )
        header(ratio, z, ["Metric", "Plan", "Reference", "Gap", "Status"])
        for off, x in enumerate(results[name]["benchmarks"], 1):
            r += 1
            j = z + off
            fr = [NUM, PCT, RATIO, MONEY][off - 1]
            put(inp, r, 1, name + " " + x["metric"])
            put(
                ratio,
                j,
                1,
                "G&A per 100" if off == 1 else x["metric"].replace("_", " ").title(),
            )
            for a, k in enumerate(["value", "reference"], 2):
                put(inp, r, a, x[k], fr, ink="0000FF")
                formula(ratio, j, a, f"'Inputs'!{col(a)}{r}", x[k], fr)
            formula(
                ratio,
                j,
                4,
                f"IFERROR(B{j}/C{j}-1,0)",
                x["value"] / x["reference"] - 1,
                PCT,
            )
            formula(
                ratio,
                j,
                5,
                f'IF(OR(D{j}>0.2,D{j}<-0.2),"Review","In range")',
                x["flag"],
                None,
                align="right",
            )
        band(ratio, z + 6, "Cash impact   /   Regular productivity and AI combined")
        put(ratio, z + 7, 1, "Annual contribution")
        link(ratio, z + 7, 2, sc, "F" + str(idx[name] + 21), MONEY, bold=True)
        note(
            ratio,
            z + 9,
            "Source: planning engine    |    Pipeline includes future requests. Backlog is due but waiting for bandwidth.",
        )
    detail = ratio.max_row + 4
    for name, res in results.items():
        labels = [
            "Month",
            "Team or department",
            "Role",
            "Driver",
            "Units / FTE",
            "Regular",
            "AI",
            "Required",
            "Staff",
            "Surplus",
            "Absorb months",
        ]
        header(inp, r + 2, labels)
        band(
            ratio,
            detail - 1,
            name.title() + "   /   Role economics and absorption time",
        )
        header(ratio, detail, labels)
        r += 2
        for entry in res["ratios"]:
            r += 1
            detail += 1
            values = [
                entry["month"],
                entry["team"] or entry["department"],
                entry["role"],
                entry.get("driver", entry["method"]),
                entry.get("ratio", 0),
                entry.get("regular", 0),
                entry.get("ai", 0),
                entry["required"],
                entry["fte"],
                entry["surplus"],
                entry["absorb_months"]
                if entry["absorb_months"] is not None
                else "No finite exit",
            ]
            for j, value in enumerate(values, 1):
                style = None if isinstance(value, str) else PCT if j in (6, 7) else NUM
                put(inp, r, j, value, style, ink="0000FF")
                expression = f"'Inputs'!{col(j)}{r}"
                if j in (8, 9, 10):
                    expression += adj(name, "B", r)
                formula(ratio, detail, j, expression, value, style)
        detail += 4
    setup(
        ex,
        f"{focus.title()} case   /   Payroll changes by {money(b['net'], True)} on {main[focus][-1]['fte']:,.1f} ending FTE",
        c,
        12,
        37,
    )
    for pos, name in enumerate([focus] + [k for k in names if k != focus]):
        row = 4 + pos * 37
        if pos:
            band(ex, row - 1, name.title() + "   /   Published exhibits", 12)
        for stream, anchor in zip(images[name], [f"A{row}", f"G{row}", f"G{row + 17}"]):
            image = Image(stream)
            image.width = 620
            image.height = 334.8
            ex.add_image(image, anchor)
        j = row + 18
        put(
            ex,
            j,
            1,
            name.title() + "    /    Annual decision metrics",
            ink=WHITE,
            fill=NAVY,
            bold=True,
            size=11,
            span=5,
        )
        for offset, (label, l, fr) in enumerate(
            [
                ("Prior cash compensation", "E", MONEY),
                ("Planned cash compensation", "F", MONEY),
                ("Year-over-year change", "G", MONEY),
                ("Annual growth", "H", PCT),
                ("Ending FTE", "B", NUM),
                ("Delayed starts", "D", NUM),
                ("Total including contractors", "I", MONEY),
            ],
            1,
        ):
            rr = j + offset
            style = dict(
                fill=PANEL if offset % 2 else WHITE,
                bold=offset in (2, 7),
                rule="grand" if offset == 7 else None,
            )
            put(ex, rr, 1, label, span=3, **style)
            link(ex, rr, 4, sc, l + str(idx[name]), fr, span=2, **style)
        note(
            ex,
            j + 9,
            "Start on Inputs to test changes. Charts show the published run.",
            5,
        )
        note(
            ex,
            j + 10,
            "Run " + c["run_id"] + "    |    Open report.html to check the numbers.",
            5,
        )
        note(
            ex,
            j + 11,
            "Baseline from payroll history"
            if c.get("imported_history")
            else "Prior payroll estimated from roster dates and pay rates.",
            5,
        )
    for sheet in wb:
        title = sheet["A2"].value
        ref = "A11" if sheet is inp else "'Inputs'!A11"
        formula(
            sheet,
            2,
            1,
            f'IF({ref}="{published}","{title}",{ref})',
            title,
            None,
            bold=True,
            size=12,
            align="left",
        )
    wb.save(out / "workforce.xlsx")
    (out / "formula_values.json").write_text(json.dumps(expected, allow_nan=False))
