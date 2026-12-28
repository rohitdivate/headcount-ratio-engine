"""One set of data coordinates for print and interactive vector graphics."""

from io import BytesIO
from textwrap import shorten

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from hre import SCOPE
from hre.bridge import FACTORS, rounded
from hre.theme import CORAL, LINE, MUTED, NAVY, SLATE, TEAL, WHITE, H, W, contrast

FONT = (
    "Liberation Sans"
    if "LiberationSans"
    in findfont(FontProperties(family=["Liberation Sans", "DejaVu Sans"]))
    else "DejaVu Sans"
)


def money(x, signed=False, precision=1):
    unit, suffix = (
        (1e6, "M") if abs(x) >= 1e6 else (1000, "k") if abs(x) >= 1000 else (1, "")
    )
    if abs(x) < 0.005:
        return "$0"
    text = f"${abs(x) / unit:,.{precision}f}{suffix}"
    return "(" + text + ")" if x < 0 else ("+" if signed else "") + text


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )


def validate(boxes, w, h):
    for i, a in enumerate(boxes):
        if min(a[:2]) < -0.01 or a[2] > w + 0.01 or a[3] > h + 0.01:
            raise ValueError(f"Clipped {a}")
        for b in boxes[:i]:
            if overlap(a, b) > 1:
                raise ValueError(f"Collision {a} {b}")


class Chart:
    def __init__(self, kicker, title, subtitle, note, source):
        self.shapes = []
        self.text(32, 30, kicker.upper(), 16, "left", MUTED, True)
        self.text(32, 69, title, 26, "left", NAVY, True)
        self.text(32, 105, subtitle, 17, "left", MUTED)
        self.line(32, 130, 968, 130, LINE)
        self.line(32, 462, 968, 462, LINE)
        self.text(
            32, 486, "Exact Shapley residual $0.00   |   " + SCOPE, 16, "left", MUTED
        )
        self.text(32, 514, source + "   /   " + note, 15, "left", MUTED)

    def line(self, x, y, x2, y2, color=MUTED, width=1, dash=False):
        self.shapes.append(
            dict(
                type="line", x=x, y=y, x2=x2, y2=y2, color=color, width=width, dash=dash
            )
        )

    def rect(self, x, y, w, h, color, edge=None, width=0, hatch=False):
        self.shapes.append(
            dict(
                type="rect",
                x=x,
                y=y,
                w=w,
                h=h,
                color=color,
                edge=edge,
                width=width,
                hatch=hatch,
            )
        )

    def text(
        self, x, y, label, size=19, align="center", color=NAVY, bold=False, bg=WHITE
    ):
        self.shapes.append(
            dict(
                type="text",
                x=x,
                y=y,
                label=label,
                size=size,
                align=align,
                color=color,
                bold=bold,
                bg=bg,
            )
        )

    def render(self, png=False):
        # Agg's glyph metrics drive the layout for both renderers, in 100 dpi design units.
        dpi = 300 if png else 100
        fig = Figure(figsize=(W / 100, H / 100), dpi=dpi)
        canvas = FigureCanvasAgg(fig)
        renderer = canvas.get_renderer()
        scale = dpi / 100
        boxes = []

        def stroke(s):
            fig.add_artist(
                Line2D(
                    [s["x"] / W, s["x2"] / W],
                    [1 - s["y"] / H, 1 - s["y2"] / H],
                    color=s["color"],
                    lw=s["width"] * 0.75,
                    linestyle="--" if s["dash"] else "-",
                    solid_capstyle="butt",
                )
            )

        for s in self.shapes.copy():
            x, y = s["x"], s["y"]
            if s["type"] == "line":
                stroke(s)
            elif s["type"] == "rect":
                if (
                    s["color"] in (TEAL, CORAL, SLATE, NAVY)
                    and contrast(s["color"], WHITE) < 3
                ):
                    raise ValueError("Fill contrast")
                fig.add_artist(
                    Rectangle(
                        (x / W, 1 - (y + s["h"]) / H),
                        s["w"] / W,
                        s["h"] / H,
                        facecolor=s["color"],
                        edgecolor=s["edge"] or "none",
                        linewidth=s["width"] * 0.72,
                        hatch="///" if s["hatch"] else None,
                    )
                )
            else:
                if contrast(s["color"], s["bg"]) < 4.5:
                    raise ValueError("Label contrast")
                t = fig.text(
                    x / W,
                    1 - y / H,
                    s["label"],
                    fontsize=s["size"] * 0.72,
                    va="center",
                    ha=s["align"],
                    fontweight="bold" if s["bold"] else "normal",
                    fontfamily=FONT,
                    color=s["color"],
                    parse_math=False,
                )
                for dx, dy in [
                    (0, 0),
                    (0, -24),
                    (0, 24),
                    (-28, 0),
                    (28, 0),
                    (0, -52),
                    (0, 52),
                    (-70, -30),
                    (70, 30),
                ]:
                    t.set_position(((x + dx) / W, 1 - (y + dy) / H))
                    b = t.get_window_extent(renderer).extents / scale
                    if (
                        min(b[:2]) >= 3
                        and b[2] <= W - 3
                        and b[3] <= H - 3
                        and not any(overlap(b, u) > 0 for u in boxes)
                    ):
                        if abs(dx) + abs(dy) > 40:
                            self.line(x, y, x + dx * 0.72, y + dy * 0.72)
                            stroke(self.shapes[-1])
                        s.update(x=x + dx, y=y + dy)
                        boxes.append(b)
                        break
                else:
                    raise ValueError("Cannot place " + s["label"])
        canvas.draw()
        validate(
            [
                list(t.get_window_extent(renderer).extents) + [t.get_text()]
                for t in fig.texts
            ],
            W * scale,
            H * scale,
        )
        if png:
            buf = BytesIO()
            canvas.print_png(buf)
            buf.seek(0)
            fig.clear()
            return buf
        fig.clear()


def waterfall(b, name, note, source, display, relative=False):
    org = shorten(b["org"].split("/")[-1], width=44, placeholder="...")
    limit = max(abs(b["closing"]), abs(b["opening"]))
    unit = display["unit"]
    decimals = display["decimals"]
    if limit < unit * 0.1 and unit == 1e6:
        unit = 1000
    suffix = {1e6: "M", 1000: "k", 1: ""}.get(unit, "")

    def label(n, sign=False):
        val = f"${abs(n):,.{decimals}f}{suffix}"
        return f"({val})" if n < 0 else ("+" if n > 0 and sign else "") + val

    nums = rounded([b[k] for k in FACTORS], unit, decimals)
    c = Chart(
        "01    /    Cost decomposition     +     " + name,
        f"Cash cost {'rises' if b['net'] >= 0 else 'falls'} by {money(abs(b['net']))} to {money(b['closing'])}",
        f"{org}   /   USD, scale {unit:,.0f}   /   {name}   /   Reported FX",
        note,
        source,
    )
    if not relative:
        c.shapes[2]["label"] = (
            f"{org}   /   {name}   /   Reported FX   /   Net {label(sum(nums), True)}"
        )
    if relative:
        c.shapes[2]["label"] = (
            f"{org}   /   Cumulative change from actuals   /   {name}   /   USD"
        )
    vals = [0 if relative else b["opening"]]
    for k in FACTORS:
        vals.append(vals[-1] + b[k])
    lo = min(0, min(vals))
    hi = max(0, max(vals))
    y = lambda v: 395 - 209 * (v - lo) / (hi - lo or 1)
    c.line(32, y(0), 968, y(0), MUTED if relative else LINE)
    for i, k in enumerate(("Actual", *FACTORS, "Plan")):
        x = 105 + i * 131
        a, z = (
            (0, vals[0])
            if i == 0
            else ((0, vals[-1]) if i == 6 else vals[i - 1 : i + 1])
        )
        color = (
            NAVY
            if i == 0
            else WHITE
            if i == 6
            else (CORAL if z > a else TEAL if z < a else SLATE)
        )
        c.rect(
            x - 42,
            min(y(a), y(z)),
            84,
            max(1, abs(y(a) - y(z))),
            color,
            NAVY if i == 6 else None,
            2.5 if i == 6 else 0,
        )
        if i < 6:
            c.line(x + 42, y(z), x + 89, y(z))
        value = (
            label(round(z / unit, decimals))
            if i in (0, 6)
            else label(nums[i - 1], True)
        )
        if 0 < i < 6 and nums[i - 1] == 0 and abs(z - a) >= 0.005:
            value = ("+" + value) if z > a else "(" + value + ")"
        if relative and i == 6:
            value = label(sum(nums), True)
        if relative and i in (0, 6):
            k = "Baseline" if not i else "Change"
        c.text(x, min(y(a), y(z)) - 21, value, 18, bold=True)
        c.text(x, 429, k, 18, bold=i in (0, 6))
    return c


def tornado(b, name, note, source):
    order = sorted(FACTORS, key=lambda k: -abs(b[k]))
    k = order[0]
    c = Chart(
        "02    /    Ranked impact     +     " + name,
        f"{k} has the largest impact at {money(b[k], True)}",
        "USD   /   Contribution to annual cash cost change   /   Dashed line marks zero",
        note,
        source,
    )
    c.line(545, 147, 545, 438, MUTED, 1.4, True)
    for i, k in enumerate(order):
        y = 174 + i * 58
        v = b[k]
        width = 292 * v / (abs(b[order[0]]) or 1)
        c.text(33, y, k, 19, "left", bold=True)
        c.rect(545 + min(width, 0), y - 19, abs(width), 38, CORAL if v >= 0 else TEAL)
        c.text(
            545 + width + (12 if v >= 0 else -12),
            y,
            money(v, True),
            18,
            "left" if v >= 0 else "right",
            bold=True,
        )
    return c


def heatmap(b, name, note, source):
    base = b["closing"]
    c = Chart(
        "03    /    Sensitivity     +     " + name,
        f"A 5% increase in paid FTE adds {money(base * 0.05)} at plan rates",
        "USD change vs plan   /   Rows vary paid FTE   /   Columns vary average cash rate",
        note,
        source,
    )
    offsets = [-0.1, -0.05, 0, 0.05, 0.1]

    def label(d):
        return f"{d:+.0%}" if d else "Plan"

    for i, u in enumerate(offsets):
        y = 182 + i * 51
        c.text(113, y + 25, label(u), 18, "right", bold=True)
        for j, v in enumerate(offsets):
            x = 145 + j * 163
            if i == 0:
                c.text(x + 79, 157, label(v), 18, bold=True)
            delta = base * (u + v + u * v)
            center = i == j == 2
            color = WHITE if center else CORAL if delta > 0 else TEAL
            weight = min(1, abs(u + v + u * v) / 0.19)
            tint = "#" + "".join(
                f"{round(255 + (int(color[k : k + 2], 16) - 255) * weight):02x}"
                for k in [1, 3, 5]
            )
            c.rect(x, y, 158, 47, tint, NAVY, 3 if center else 0.65)
            c.text(x + 79, y + 24, money(delta, True), 18, bold=center, bg=tint)
    return c


def comparison(plans, note, source, drift=False):
    high = max(
        max(b["opening"], b["closing"], b.get("forecast", 0)) for b in plans.values()
    )
    c = Chart(
        "04    /    Scenario comparison",
        f"Annual cash plans range from {money(min(b['closing'] for b in plans.values()))} to {money(max(b['closing'] for b in plans.values()))}",
        "USD   /   Common scale   /   Solid actuals, outlined plan"
        + (", hatched re-forecast" if drift else ""),
        note,
        source,
    )
    step = 918 / len(plans)
    c.line(41, 380, 959, 380, LINE)
    for i, (name, b) in enumerate(plans.items()):
        mid = 41 + step * (i + 0.5)
        cols = [("Actual", b["opening"]), ("Plan", b["closing"])]
        if drift:
            cols.append(("Revised", b["forecast"]))
        spacing = min(138, step / len(cols))
        for j, (label, val) in enumerate(cols):
            x = mid + spacing * (j - (len(cols) - 1) / 2)
            h = val * 195 / (high or 1)
            c.rect(
                x - 0.32 * spacing,
                380 - h,
                0.64 * spacing,
                h,
                NAVY if not j else WHITE,
                NAVY,
                2,
                j == 2,
            )
            c.text(x, 358 - h, money(val), 17, bold=True)
            c.text(x, 400, label, 16)
        c.text(mid, 434, name.title(), 19, bold=True)
    return c


def exhibits(results, c):
    source = "Source: headcount-ratio-engine " + (
        "synthetic demo" if c.get("synthetic") else "planning inputs"
    )
    plans = {name: r["bridge"][0] for name, r in results.items()}
    images = {}
    pages = {}
    for name, r in results.items():
        args = (name.title(), r["note"], source)
        b = plans[name]
        graphs = [
            waterfall(b, *args, c["display"]),
            tornado(b, *args),
            heatmap(b, *args),
        ]
        images[name] = [g.render(True) for g in graphs]
        pages[name] = {
            "groups": {b["org"]: graphs[0].shapes},
            "tornado": graphs[1].shapes,
            "heatmap": graphs[2].shapes,
        }
        pages[name]["changes"] = {}
        for child in r["bridge"]:
            delta = waterfall(child, *args, c["display"], relative=True)
            pages[name]["changes"][child["org"]] = delta.shapes
        for child in r["bridge"][1:]:
            g = waterfall(child, *args, c["display"])
            g.render()
            pages[name]["groups"][child["org"]] = g.shapes
    compare = comparison(plans, r["note"], source, "forecast" in b)
    compare.render()
    return images, dict(pages=pages, compare=compare.shapes)
