# Repository conventions

- Python 3.11 or later, src layout, public entry point `hre`. Use `uv sync --locked`, `uv run pytest`, and `uv run python scripts/gate_check.py`.
- Only synthetic, clearly marked data belongs here. Do not commit operational files, private identifiers, mappings, salts or output directories. Keep any private runs outside this checkout.
- All arithmetic lives in deterministic tested Python. Use unrounded amounts for analysis. Preserve exact component reconciliation, including negative values. Quantify cash compensation only. State "Cash comp only, excludes SBC" on cost output.
- Retain the four org levels, optional team, scenario order and equal scales. Never silently change a staffing assumption to a benchmark.
- Keep report assets offline. Keep the third-party notice with the vendored script. Use a new explicitly sized image object per placement, and add an independent Python expectation for each workbook formula.
- Inspect every workbook page and both report screenshots for every fixture before recording a review. Never waive a failed check or auto-approve an inspection.
- No em dashes. Keep instructions usable by finance operators. Distribute source and skill files through the repository, without archives.
