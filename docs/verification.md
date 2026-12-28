# How to check the published example

**Synthetic data only. Cash comp only, excludes SBC.** The [offline dashboard](../examples/report.html), [workbook](../examples/workforce.xlsx) and [reconciliation file](../examples/checks.json) share run ID `DB0F8CF89A3A`.

## Verify the payroll number

1. On the dashboard select Base and expand **Check the numbers and assumptions**. Compare the opening $35,174,185.29 and proposed $42,650,462.75 with the first row of [bridge.csv](../examples/base/bridge.csv).
2. In [monthly.csv](../examples/base/monthly.csv), filter the level to company. Summing all levels double-counts the same employees. Compare the twelve monthly cash amounts with the annual close. Use [the ledger](../examples/base/ledger.csv) for the underlying monthly pay components.
3. Inspect [monthly contributions](../examples/base/bridge_monthly.csv). Each factor totals to its annual contribution at full precision. The dashboard rounds the unexplained amount to cents. The engine stops if the absolute difference reaches half a cent.
4. Verify that the April shortfall is a capacity issue. Required and productive FTE appear together in **Ratios & AI**. Do not interpret year-end paid FTE as available capacity in April.

## Release checks

Each case includes conservative, base and aggressive scenarios. The six cases cover 396 organization-level bridges and 104,496 recalculated spreadsheet formulas. Each reviewed workbook prints seven pages. Each offline board report prints four. The visual gate found zero text overlaps or clips. Recorded text and graphical contrast minima were 4.59 and 3.04 to one, rounded.

| Synthetic case | Result | Workbook pages | Board pages | Largest absolute bridge gap, USD | Largest formula difference |
|---|---|---:|---:|---:|---:|
| Normal | PASS | 7 | 4 | 1.863e-09 | 5.402e-08 |
| Scale | PASS | 7 | 4 | 7.451e-09 | 6.258e-07 |
| Contraction | PASS | 7 | 4 | 9.313e-10 | 5.215e-08 |
| Long Names | PASS | 7 | 4 | 1.863e-09 | 5.402e-08 |
| FX shock | PASS | 7 | 4 | 1.863e-09 | 5.960e-08 |
| Tiny | PASS | 7 | 4 | 9.095e-13 | 5.093e-11 |

[Inspection notes](inspection.json) are keyed to the actual rendered files. Changing the renderer or fonts may change the pixels. A reviewer must check changed images. Follow [the repository instructions](../README.md#attribution-and-verification) to reproduce the test suite and gate. After reviewing the normal fixture, use `uv run python scripts/examples.py` to regenerate the sample files.

## What the checks leave to finance

Reconciliation confirms arithmetic and consistency between outputs. It cannot confirm the completeness of payroll, forecast accuracy or a productivity assumption. Check these independently. The demo reconstructs historical payroll. A private run can use the optional matched monthly history table. The starter estimate assumes stable prior staffing and ARR, constant exchange rates and illustrative charges. See [implementation decisions](decisions.md) before approving a budget.
