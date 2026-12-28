"""End-to-end financial, rendering and interoperability checks. Run at repository root."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path

import pymupdf
from PIL import Image
from playwright.sync_api import sync_playwright

from hre.bridge import FACTORS
from hre.export.verify import parity
from hre.run import demo
from hre.synthetic import FIXTURES
from hre.theme import CORAL, NAVY, SLATE, TEAL, WHITE, contrast

ROOT = Path("artifacts/gate")
MEASURE = """(all)=>{
 const failures=[];
 let count=0,views=0;
 function test(id){
  let container=document.querySelector('#'+id),svg=container.querySelector('svg'),box=svg.getBoundingClientRect(),outer=container.getBoundingClientRect();
  if(!box.width||Math.abs(box.width-outer.width)>1||Math.abs(box.height-outer.height)>1)failures.push('SVG overflow '+id);
  const boxes=[];
  for(let el of svg.querySelectorAll('text')){
    let b=el.getBoundingClientRect();
    if(!b.width||!b.height||b.left<box.left||b.right>box.right||b.top<box.top||b.bottom>box.bottom)failures.push('Clip '+el.textContent);
    for(let old of boxes){
      const area=Math.max(0,Math.min(b.right,old.right)-Math.max(b.left,old.left))*Math.max(0,Math.min(b.bottom,old.bottom)-Math.max(b.top,old.top));
      if(area>1)failures.push('Overlap '+el.textContent);
    }
    boxes.push(b);
    const fill=getComputedStyle(el).fill;
    if(!['rgb(5, 28, 44)','rgb(51, 51, 51)','rgb(102, 102, 102)'].includes(fill))failures.push('Ink '+fill);
  }
  if(!boxes.length)failures.push('Empty exhibit');
  count+=boxes.length;views++;
 }
 if(all){
  for(let scenario of Object.keys(data.pages)){
    $('scenario').value=scenario;update();
    test('tornado');test('heatmap');
    for(let l of Array.from($('level').options)){
      $('level').value=l.value;changeLevel();
      for(let g of Array.from($('group').options)){
        $('group').value=g.value;
        for(let mode of ['changes','groups']){$('mode').value=mode;changeGroup();test('waterfall');}
      }
    }
  }
  $('scenario').value='base';$('level').value='0';update();
 }
 for(let id of Object.keys(charts)) test(id);
 for(let el of document.querySelectorAll('article,header,nav,button,.rail,footer,.kpis')){
  if(el.clientWidth && (el.scrollWidth>el.clientWidth+1||el.scrollHeight>el.clientHeight+1)) failures.push('Container '+el.tagName);
 }
 return {failures,count,views};
}"""


def check_browser(folder):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium"), args=["--no-sandbox"]
        )
        page = browser.new_page(viewport={"width": 1440, "height": 950}, offline=True)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda req: errors.append(req.url) if req.url.startswith("http") else None,
        )
        page.set_content((folder / "report.html").read_text())
        # Check the finance disclosure at phone width for every published case.
        page.locator("summary").click()
        for width in (320, 390, 1440):
            page.set_viewport_size({"width": width, "height": 950})
            for case in page.locator("#scenario option").all_text_contents():
                name = case.lower()
                page.select_option("#scenario", name)
                assert page.locator("#proof tr").count() == 8
                assert "$0.00" in page.locator("#verify").inner_text()
                assert name + "/bridge.csv" in page.locator("#basis").inner_text()
                assert page.evaluate(
                    "document.documentElement.scrollWidth===innerWidth"
                )
        page.locator("summary").click()
        page.evaluate("window.scrollTo(0,0)")
        checks = []
        for media in ("screen", "print"):
            page.emulate_media(media=media)
            result = page.evaluate(MEASURE, True)
            assert not result["failures"], result["failures"][:6]
            checks.append(result)
            page.screenshot(path=str(folder / (media + ".png")), full_page=True)
            if media == "screen":
                for i, button in enumerate(page.locator("article button").all()):
                    with page.expect_download(timeout=8000) as info:
                        button.click()
                    tmp = info.value.path()
                    with Image.open(tmp) as im:
                        assert (
                            im.size == (3000, 1620)
                            and im.convert("L").getextrema()[0] < 100
                        )
            else:
                page.pdf(
                    path=str(folder / "board.pdf"),
                    prefer_css_page_size=True,
                    print_background=True,
                )
        assert not errors, errors
        browser.close()
    with pymupdf.open(folder / "board.pdf") as pdf:
        assert len(pdf) == 4, len(pdf)
        for p in pdf:
            assert "Exact Shapley" in p.get_text() and "Source" in p.get_text()
            assert "Download High" not in p.get_text()
            for w in p.get_text("words"):
                assert p.rect.contains(pymupdf.Rect(w[:4]))
    return sum(x["count"] for x in checks), sum(x["views"] for x in checks)


def check_print(folder):
    path = folder / "workforce.pdf"
    with pymupdf.open(path) as pdf:
        assert len(pdf) == 7, len(pdf)
        for p in pdf:
            assert len(p.get_text()) > 200 and "###" not in p.get_text(), p.get_text()
            for word in p.get_text("words"):
                assert p.rect.contains(pymupdf.Rect(word[:4]))
        assert len(pdf[0].get_images()) >= 3
    subprocess.run(
        ["pdftoppm", "-png", "-r", "200", str(path), str(folder / "page")], check=True
    )
    for i in range(1, 8):
        with Image.open(folder / f"page-{i}.png") as page:
            assert min(page.size) >= 2100 and page.convert("L").getextrema()[0] < 60
    return 7


def check_colors(folder):
    data = json.loads((folder / "exhibits.json").read_text())
    scenes = [data["compare"]]
    for s in data["pages"].values():
        scenes.extend(
            [s["tornado"], s["heatmap"], *s["groups"].values(), *s["changes"].values()]
        )
    text = []
    fills = []
    for scene in scenes:
        for g in scene:
            if g["type"] == "text":
                assert g["color"] not in (TEAL, SLATE, CORAL)
                text.append(contrast(g["color"], g["bg"]))
            if g["type"] == "rect" and g["color"] in (TEAL, CORAL, SLATE, NAVY):
                fills.append(contrast(g["color"], WHITE))
    for ink, bg in [
        ("0000FF", "FFF9C4"),
        ("008000", "F2F2F2"),
        ("000000", "FFFFFF"),
        ("666666", "F8FAFC"),
    ]:
        text.append(contrast("#" + ink, "#" + bg))
    assert min(text) >= 4.5 and min(fills) >= 3
    return [min(text), min(fills)]


def check_fixture(name, record):
    folder = ROOT / name
    folder.mkdir(parents=True, exist_ok=True)

    results = demo(folder, name)
    bridges = [b for r in results.values() for b in r["bridge"]]
    record["max_residual"] = max(abs(b["residual"]) for b in bridges)
    assert record["max_residual"] < 0.005
    assert all(
        abs(sum(b["display_" + k] for k in FACTORS) - b["display_net"]) < 1e-8
        for b in bridges
    )
    b = results["base"]["bridge"][0]
    if name == "scale":
        assert b["closing"] > 120e6
    if name == "contraction":
        assert (
            b["net"] < 0 and b["AI"] < 0 and b["Price"] > 0 > b["Price"] + b["Volume"]
        )
    if name == "tiny":
        assert b["closing"] < 50000
    record.update(
        bridges=len(bridges), matplotlib="Renderer extents passed", overlaps=0, clips=0
    )
    record["min_contrast_text_graphic"] = check_colors(folder)
    record["svg_labels"], record["svg_views"] = check_browser(folder)
    record["html_pages"] = 4


def convert_all(names):
    # One isolated office invocation per output format keeps CI startup overhead bounded.
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        staging = Path(temp).resolve()
        files = []
        for name in names:
            files.append(str(staging / (name + ".xlsx")))
            shutil.copyfile(ROOT / name / "workforce.xlsx", files[-1])
        for fmt in ("pdf", "xlsx"):
            output = staging / fmt
            output.mkdir()
            subprocess.run(
                [
                    "soffice",
                    "--headless",
                    "--convert-to",
                    fmt,
                    "--outdir",
                    str(output),
                    *files,
                ],
                check=True,
                timeout=420,
            )
            for name in names:
                dest = ROOT / name
                if fmt == "xlsx":
                    dest = dest / "recalc"
                dest.mkdir(exist_ok=True)
                shutil.copyfile(
                    output / (name + "." + fmt), dest / ("workforce." + fmt)
                )


def finish(name, record):
    folder = ROOT / name
    record["workbook_pages"] = check_print(folder)
    record["formula_cells"], record["max_formula_diff"] = parity(folder, recalc=False)
    assert record["workbook_pages"] == 7 and record["max_formula_diff"] < 0.01
    paths = sorted(folder.rglob("*"))
    record["artifacts"] = [str(p) for p in paths if p.is_file()]
    record["inspection_key"] = hashlib.sha256(
        b"".join(p.read_bytes() for p in paths if p.suffix == ".png")
    ).hexdigest()
    record["status"] = "PASS"


def save(report):
    inspection = Path("docs/inspection.json")
    reviews = json.loads(inspection.read_text()) if inspection.exists() else {}
    lines = [
        "# Financial and visual gate",
        "",
        "All fixtures use synthetic data. Cash comp only, excludes SBC.",
        "",
    ]
    for name, r in report.items():
        r["inspection"] = reviews.get(
            r.get("inspection_key", ""), "Manual review pending"
        )
        lines.extend(["## " + name + " | " + r["status"], ""])
        for k, v in r.items():
            if k != "artifacts":
                lines.append("- " + k.replace("_", " ") + " = " + str(v))
        lines += (
            ["", "**Artifact paths**", ""]
            + ["- `" + p + "`" for p in r.get("artifacts", [])]
            + [""]
        )
    Path("gate_report.md").write_text("\n".join(lines))
    Path("gate_report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", choices=FIXTURES)
    args = parser.parse_args()
    prev = Path("gate_report.json")
    report = json.loads(prev.read_text()) if prev.exists() and args.fixture else {}
    ready = []
    for name in [args.fixture] if args.fixture else FIXTURES:
        print("Checking", name, flush=True)
        record = report[name] = {"status": "RUNNING"}
        try:
            check_fixture(name, record)
            ready.append(name)
        except Exception:
            record.update(status="FAIL", error=traceback.format_exc())
            print(record["error"], flush=True)
        save(report)
    if ready:
        try:
            convert_all(ready)
        except Exception:
            for name in ready:
                report[name].update(status="FAIL", error=traceback.format_exc())
            save(report)
            raise
    for name in ready:
        record = report[name]
        try:
            finish(name, record)
        except Exception:
            record.update(status="FAIL", error=traceback.format_exc())
            print(record["error"], flush=True)
        save(report)
        print(name, record["status"], flush=True)
    raise SystemExit(int(any(x["status"] != "PASS" for x in report.values())))
