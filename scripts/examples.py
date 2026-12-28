"""Curate only the reviewed synthetic demonstration for offline distribution."""

import hashlib
import json
import shutil
from pathlib import Path

import pymupdf
from PIL import Image

from hre.intake import template
from hre.io import inputs
from hre.synthetic import synthetic


def publish_local():
    src = Path("artifacts/gate/normal")
    dest = Path("examples")
    report = json.loads(Path("gate_report.json").read_text())["normal"]
    reviews = json.loads(Path("docs/inspection.json").read_text())
    key = hashlib.sha256(
        b"".join(p.read_bytes() for p in sorted(src.rglob("*.png")))
    ).hexdigest()
    if (
        report["status"] != "PASS"
        or key not in reviews
        or key != report["inspection_key"]
    ):
        raise ValueError("Review the normal synthetic run first.")
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        config = synthetic(d)
        original = json.loads((src / "run.json").read_text())
        if (
            original["tables"] != inputs(d)
            or not config["synthetic"]
            or original["config"].get("fixture") != "normal"
        ):
            raise ValueError("Use the built-in synthetic case only.")
    dest.mkdir(exist_ok=True)
    for filename in [
        "workforce.xlsx",
        "report.html",
        "board.pdf",
        "run.json",
        "exhibits.json",
        "checks.json",
        "summary.md",
        "quality.md",
    ]:
        shutil.copyfile(src / filename, dest / filename)
    for case in original["scenarios"]:
        (dest / case).mkdir(exist_ok=True)
        for stem in [
            "bridge",
            "bridge_monthly",
            "monthly",
            "ledger",
            "approval_register",
            "benchmarks",
        ]:
            path = Path(case) / (stem + ".csv")
            shutil.copyfile(src / path, dest / path)
    with Image.open(src / "screen.png") as im:
        im.crop((0, 0, im.width, 1115)).save(dest / "dashboard.png")
    with pymupdf.open(src / "workforce.pdf") as pdf:
        pdf[0].get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2)).save(dest / "workbook.png")
    with tempfile.TemporaryDirectory() as d:
        for filename, example in [
            ("starter.xlsx", False),
            ("synthetic-starter.xlsx", True),
        ]:
            path = Path(d) / filename
            template(path, example)
            shutil.copyfile(path, dest / filename)


if __name__ == "__main__":
    publish_local()
