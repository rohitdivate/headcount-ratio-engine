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


def test_guided_estimate_and_refresh(tmp_path):
    from hre.export.verify import convert
    from hre.run import refresh

    wb = tmp_path / "synthetic.xlsx"
    quick = tmp_path / "estimate"
    full = tmp_path / "full"
    invoke("template", "--out", wb, "--example")
    summary = invoke("plan", "--workbook", wb, "--out", quick, "--quick")
    assert "First estimate" in summary and "Largest gap $0.00" in summary
    assert "Check hiring dates" in summary
    assert not (quick / "workforce.xlsx").exists()
    invoke("plan", "--workbook", wb, "--out", full)
    for relative in [
        "checks.json",
        "quality.md",
        "base/bridge.csv",
        "base/monthly.csv",
        "base/approval_register.csv",
        "base/bridge_monthly.csv",
    ]:
        assert (quick / relative).read_bytes() == (full / relative).read_bytes()
    original = (full / "run.json").read_bytes()
    book = load_workbook(full / "workforce.xlsx")
    s = book["Inputs"]
    folder = tmp_path / "edits"
    folder.mkdir()
    edited = folder / "workforce.xlsx"
    assert "Refresh required" in s["A11"].value
    s["F6"] = 0.65
    book.save(edited)
    readback = load_workbook(convert(folder, "xlsx"), data_only=True, read_only=True)
    assert all(sh["A2"].value.startswith("Refresh required") for sh in readback)
    readback.close()
    revised = tmp_path / "revised"
    invoke("refresh", "--run", full, "--workbook", edited, "--out", revised)
    assert (full / "run.json").read_bytes() == original
    before = json.loads(original)["config"]
    after = json.loads((revised / "run.json").read_text())["config"]
    assert after["run_id"] != before["run_id"]
    assert after["driver_growth_basis"] == before["driver_growth_basis"] == 0.2
    assert after["scenarios"]["base"]["growth"] == 0.65

    def payroll(folder):
        return pd.read_csv(folder / "base/bridge.csv").closing.iloc[0]

    assert payroll(revised) > payroll(full)
    with pytest.raises(ValueError, match="does not match"):
        refresh(revised, edited, tmp_path / "mismatch")
    with pytest.raises(ValueError, match="empty output"):
        refresh(full, edited, full)
    for key, val, pattern in [
        ("H6", 1, "invalid ai"),
        ("H6", "=0.3", "invalid ai"),
        ("B6", 1.2, "sensitivity indices"),
    ]:
        # Each save consumes the embedded image streams. Reopen the source copy.
        book = load_workbook(full / "workforce.xlsx")
        book["Inputs"][key] = val
        book.save(edited)
        with pytest.raises(ValueError, match=pattern):
            refresh(full, edited, tmp_path / "bad")


def test_starter_template_validation(tmp_path):
    from hre.intake import load, template

    path = tmp_path / "private.xlsx"
    template(path)
    with pytest.raises(ValueError, match="B6"):
        load(path)
    w = load_workbook(path)
    guide = w["Start here"]
    guide["B6"] = 1000000
    guide["B7"] = 0.1
    w.save(path)
    with pytest.raises(ValueError, match="Teams!A6"):
        load(path)
    t = w["Teams"]
    for j, v in enumerate(
        ["Customer", "Support", "Support rep", "IC", "L2", "UK", 4, 54000, 0], 1
    ):
        t.cell(7, j).value = v
    w.save(path)
    with pytest.raises(ValueError, match="B14"):
        load(path)
    guide["B14"] = 1.23
    w.save(path)
    tables, c = load(path)
    assert len(tables["roster"]) == 1 and tables["roster"][0]["currency"] == "GBP"
    assert not c["synthetic"] and not c["promotions"]
    t["G7"] = 2.5
    w.save(path)
    with pytest.raises(ValueError, match="Teams row 7 column headcount"):
        load(path)


def test_close_report_and_observed_ai(tmp_path):
    from hre.drift import drift
    from hre.engine import Model
    from hre.intake import load, template
    from hre.run import build

    path = tmp_path / "synthetic.xlsx"
    template(path, True)
    t, c = load(path)
    run = tmp_path / "run"
    build(t, c, run, "base")
    actual = tmp_path / "close"
    actual.mkdir()
    model = Model(t, c, "base")
    frame = pd.DataFrame([p for p in model.run()[0] if p["month"] <= "2027-03"])
    frame = frame.drop(columns=["base_cash", "variable_cash", "tax", "benefits"])
    frame.loc[0, "local"] += 1000 / frame.loc[0, "fte"]
    frame.to_csv(actual / "actuals.csv", index=False)
    obs = actual / "realization.csv"
    obs.write_text("month,role,value\n2027-03,Account executive,0.07\n")
    out = tmp_path / "out"
    drift(run, actual, "2027-03", out)
    result = json.loads((out / "exhibits.json").read_text())["pages"]["base"]
    assert "+$1,000.00" in result["title"] and result["proof"][-1][-1] == "$0.00"
    assert "estimated" in result["info"][0]
    costs = pd.read_csv(out / "base/reforecast_ledger.csv")
    assert (
        costs.cash
        - costs[
            ["base_cash", "variable_cash", "tax", "benefits", "unallocated_cash"]
        ].sum(axis=1)
    ).abs().max() < 0.005
    ai = pd.read_csv(out / "base/ai_realization.csv")
    assert ai.percentage_point_gap[0] == pytest.approx(7)
    obs.write_text("month,role,value\n2027-04,Account executive,0.07\n")
    with pytest.raises(ValueError, match="closed plan month"):
        drift(run, actual, "2027-03", tmp_path / "unclosed")
