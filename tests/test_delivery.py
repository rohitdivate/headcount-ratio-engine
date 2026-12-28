import json
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from typer.testing import CliRunner

from hre import SCOPE
from hre.cli import app
from hre.export.book import TABS
from hre.export.verify import parity
from hre.io import read, scrub
from hre.theme import CORAL, NAVY, SLATE, TEAL, WHITE, contrast

runner = CliRunner()


def invoke(*args):
    result = runner.invoke(app, [str(x) for x in args])
    assert result.exit_code == 0, (result.output, result.exception)
    return result.output


def test_scrub(tmp_path, monkeypatch):
    source = tmp_path / "test.csv"
    source.write_text(
        "employee_id,name,email,notes,country,base\n001,A,a@example.invalid,private,US,100\n"
    )
    monkeypatch.setenv("HRE_SALT", "synthetic-test")
    out = tmp_path / "anonymous.csv"
    invoke("scrub", "--in", source, "--out", out)
    text = out.read_text()
    assert "private" not in text and "synthetic-test" not in text
    assert set(read(out)) == {"employee_id", "country", "base"}
    code = read(out).employee_id[0]
    assert len(code) == 20
    scrub(source, out, "synthetic-test", tmp_path / "mapping.csv")
    assert (
        read(out).employee_id[0] == code
        and read(tmp_path / "mapping.csv").original[0] == "001"
    )
    scrub(source, out, "different")
    assert read(out).employee_id[0] != code
    with pytest.raises(ValueError):
        scrub(source, out, "different", out)


def test_cli():
    assert "250 roster" in invoke("validate", "--inputs", "data/synthetic/normal")
    for cmd in ("demo", "run", "report", "drift", "validate", "scrub", "drivers"):
        invoke(cmd, "--help")


def test_generator(tmp_path):
    path = tmp_path / "path.json"
    invoke(
        "drivers",
        "generate",
        "--driver",
        "ARR",
        "--start",
        "2026-01",
        "--value",
        "100",
        "--annual",
        ".2",
        "--months",
        "13",
        "--out",
        path,
    )
    assert read(path).value.iloc[-1] == pytest.approx(120)


def test_pack(tmp_path):
    # Run the actual entry point including bundled resources and all six output families.
    invoke("demo", "--out", tmp_path)
    book = load_workbook(tmp_path / "workforce.xlsx")
    assert book.sheetnames == TABS
    assert len(book.worksheets[0]._images) == 9
    for sheet in book:
        assert (
            sheet.freeze_panes
            and sheet.page_setup.fitToWidth == sheet.page_setup.fitToHeight == 1
        )
        assert sheet.print_area and not sheet.sheet_view.showGridLines
        assert SCOPE in sheet["A3"].value
        for row in sheet:
            for cell in row:
                if cell.value is not None:
                    assert cell.font.name == "Arial"
    for tab in ("Scenarios", "Monthly HC", "Cost"):
        assert 50 <= book[tab]._charts[0].gapWidth <= 60
    for name in ("conservative", "base", "aggressive"):
        b = pd.read_csv(tmp_path / name / "bridge.csv")
        assert set(b.scope) == {SCOPE} and b.residual.abs().max() < 0.005
        assert set(b.level) == {"company", "division", "department", "team"}
    assert parity(tmp_path)[1] < 0.01
    html = (tmp_path / "report.html").read_text()
    invoke("report", "--run", tmp_path)
    assert html == (tmp_path / "report.html").read_text()
    assert (
        "renderer:'svg'" in html
        and "<script src=" not in html
        and "Apache License" in html
    )
    assert chr(8212) not in html
    data = json.loads((tmp_path / "exhibits.json").read_text())
    assert len(data["pages"]) == 3
    assert all(
        contrast(fill, WHITE) >= 3 and contrast(NAVY, fill) >= 4.5
        for fill in (CORAL, TEAL, SLATE)
    )


def test_operator_files():
    for p in [
        "SKILL.md",
        "README.md",
        "AGENTS.md",
        "LICENSE",
        ".github/workflows/ci.yml",
        "docs/spec-traceability.md",
    ]:
        assert Path(p).is_file()
    for name in ("demo", "plan", "drift", "scrub", "report"):
        for d in (".claude/commands", ".codex/prompts"):
            assert "hre" in (Path(d) / f"hre-{name}.md").read_text()


def test_synthetic_sources():
    for source in Path("data/synthetic").glob("*/roster.csv"):
        people = read(source)
        assert set(people.company) == {"Synthetic SaaS"}
        assert people.employee_id.str.fullmatch("S[0-9]{4}").all()
        assert not set(people).intersection({"name", "email", "notes"})
    for directory in (
        "src",
        "tests",
        "templates",
        "docs",
        "configs",
        "prompts",
        ".claude",
        ".codex",
    ):
        for source in Path(directory).rglob("*"):
            if source.is_file() and source.suffix in {
                ".md",
                ".py",
                ".html",
                ".js",
                ".yaml",
            }:
                assert chr(8212) not in source.read_text()
