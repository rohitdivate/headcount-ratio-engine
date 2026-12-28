import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from hre import ROOT

from .exhibits import exhibits, money


def html(data, out):
    base = ROOT / "templates"
    env = Environment(loader=FileSystemLoader(base), autoescape=True)
    doc = env.get_template("report.html").render(
        data=data,
        source=data["source"],
        period=data["period"],
        note=data["note"],
        license="\n".join(
            (base / ("echarts-" + name)).read_text() for name in ["NOTICE", "LICENSE"]
        ),
        vendor=(base / "echarts.min.js").read_text(),
    )
    (Path(out) / "report.html").write_text(doc, encoding="utf8")


def pack(results, c, out):
    from .book import workbook

    images, data = exhibits(results, c)
    for name, r in results.items():
        monthly = [x for x in r["monthly"] if x["org"] == r["root"]]
        data["pages"][name]["stats"] = {
            "Ending FTE": f"{monthly[-1]['fte']:,.1f}",
            "Annual plan": money(r["bridge"][0]["closing"]),
            "Contractors": money(sum(x["contractors"] for x in monthly)),
            "End queue": str(int(monthly[-1]["queued"])),
            "Delayed starts": str(int(sum(x["delayed"] for x in monthly))),
        }
    data.update(
        source="Synthetic demo" if c.get("synthetic") else "Planning inputs",
        period=c["start"] + " to " + monthly[-1]["month"],
        note=r["note"],
    )
    (out / "exhibits.json").write_text(json.dumps(data, allow_nan=False))
    html(data, out)
    workbook(results, c, images, out)
