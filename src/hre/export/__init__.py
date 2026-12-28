import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from hre import ROOT


def html(data, out):
    base = ROOT / "templates"
    env = Environment(loader=FileSystemLoader(base), autoescape=True)
    env.policies["json.dumps_kwargs"] = {"sort_keys": False}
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
    from .exhibits import exhibits

    images, data = exhibits(results, c)
    for name, r in results.items():
        monthly = [x for x in r["monthly"] if x["org"] == r["root"]]
        data["pages"][name].update(r["brief"])
    data.update(
        source="Synthetic demo" if c.get("synthetic") else "Planning inputs",
        period=c["start"] + " to " + monthly[-1]["month"],
        note=r["note"],
    )
    if len(results) == 1:
        data["guide"] = (
            "Review the company totals, then check the assumptions below. Change the waterfall scope to inspect a group."
        )
        if c.get("starter"):
            data["guide"] = (
                "First estimate using stable prior staffing, flat prior ARR and constant FX. Confirm payroll and rates before approval."
            )
    (out / "exhibits.json").write_text(json.dumps(data, allow_nan=False))
    html(data, out)
    workbook(results, c, images, out)
