"""Independent LibreOffice round trip for the gate and integration tests."""

import json
import subprocess
from pathlib import Path

from openpyxl import load_workbook


def convert(folder, fmt):
    folder = Path(folder).resolve()
    target = folder / "recalc" if fmt == "xlsx" else folder
    target.mkdir(exist_ok=True)
    path = target / ("workforce." + fmt)
    stamp = path.stat().st_mtime_ns if path.exists() else None
    subprocess.run(
        [
            "soffice",
            "--headless",
            "--convert-to",
            fmt,
            "--outdir",
            str(target),
            str(folder / "workforce.xlsx"),
        ],
        check=True,
        timeout=180,
    )
    assert path.is_file() and stamp != path.stat().st_mtime_ns
    return path


def parity(folder, recalc=True):
    folder = Path(folder)
    if recalc:
        convert(folder, "xlsx")
    expected = json.loads((folder / "formula_values.json").read_text())
    w = load_workbook(
        folder / "recalc" / "workforce.xlsx", data_only=True, read_only=True
    )
    source = load_workbook(folder / "workforce.xlsx", read_only=True)
    maximum = 0
    count = 0
    for ws in w:
        sheet = expected[ws.title]
        formulas = {
            cell.coordinate
            for row in source[ws.title]
            for cell in row
            if cell.data_type == "f"
        }
        assert formulas == sheet.keys(), (ws.title, formulas ^ sheet.keys())
        for row in ws:
            for cell in row:
                assert cell.data_type != "e", (ws.title, cell.coordinate, cell.value)
                if getattr(cell, "coordinate", None) in sheet:
                    want = sheet.pop(cell.coordinate)
                    if isinstance(want, str):
                        assert want == cell.value, (cell.coordinate, want, cell.value)
                    else:
                        delta = abs(cell.value - want)
                        assert delta < 0.01, (
                            ws.title,
                            cell.coordinate,
                            want,
                            cell.value,
                        )
                        maximum = max(maximum, delta)
                    count += 1
        assert not sheet
    w.close()
    source.close()
    return count, maximum
