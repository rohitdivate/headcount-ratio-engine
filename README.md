# Headcount Ratio Engine

**What would next year's workforce cost, and which hires need review?** Start with a 250-person synthetic company. The base plan increases payroll by $7.5M to $42.7M. Check April before approving starts. After allowing for onboarding, capacity covers just 86.1% of required staffing.

[Open the four-page board PDF](examples/board.pdf)  |  [Download the offline dashboard](examples/report.html)  |  [Explore Excel](examples/workforce.xlsx)  |  [Get the blank starter](examples/starter.xlsx)

**Cash comp only, excludes SBC.** Payroll includes base, variable pay, employer taxes and benefits. Contractor spend is separate. All included company data, employer rates and benchmarks are synthetic.

[![Synthetic base case showing the payroll change, hiring risk and five cost drivers](examples/dashboard.png)](examples/report.html)

## Your first minute

1. **See the decision.** Open the PDF immediately or download the dashboard and open it in a browser. Both work offline. No installation, sign-in or roster is needed to review the example.
2. **Challenge the number.** Expand **Check the numbers and assumptions**. Trace the $7.5M change to the [company bridge](examples/base/bridge.csv) and compare the [monthly contributions](examples/base/bridge_monthly.csv). The unexplained difference rounds to $0.00. The opening payroll is reconstructed. Check it against payroll records before relying on a private plan.
3. **Stress the plan.** Switch scenarios and check the staffing bottleneck. The waterfall selectors narrow that chart only. The AI bar includes regular productivity. Treat it as a forecast assumption until there is evidence for the improvement.

[Verify the payroll and release checks](docs/verification.md)  |  [Review proposed starts](examples/base/approval_register.csv)  |  [Read the finance guide](docs/start-here.md)

## Try your own estimate

Save the [blank starter](examples/starter.xlsx) in a private folder. See the [filled example](examples/synthetic-starter.xlsx) for the format. The starter uses a separate, smaller synthetic company. Fill in **Start here** and **Teams**, with one row per group of similar employees. Use annual rates per person. Leave out names, emails and IDs.

With the project available to a local assistant, use this request.

> Follow SKILL.md. Run a quick estimate from my starter workbook. Tell me the payroll change, where hiring falls short and which assumptions I should check. Show the reconciliation. Keep the files private.

For an initial estimate, the model assumes flat prior annual recurring revenue (ARR), stable prior staffing and constant exchange rates. For approval, reconcile against payroll, validate the local rates, and use [detailed inputs](#inputs-and-configuration) for changing staffing, demand and FX.

## 60-second quickstart

The engine runs locally on Python 3.11 or later. From a clone, install once and try either the small guided example or the full demo.

~~~sh
uv sync --locked
uv run hre plan --workbook examples/synthetic-starter.xlsx --out ../estimate --quick
uv run hre demo
~~~

For pip, use an activated virtual environment and run

~~~sh
python -m pip install -e .
hre demo
~~~

After installation, all planning commands work offline. The full demo creates `hre_demo_output/` with 250 people, 40 roles, the US, UK and India, two historical years and three one-year scenarios. Use `--out DIR` for another destination. In a uv checkout, prefix the remaining commands with `uv run`.

| Open | Decision it supports |
|---|---|
| `summary.md`, `run.log` | Establish the period, scenario, baseline window and scope before comparing numbers. |
| `workforce.xlsx` | Review the seven-tab pack. Stress the yellow assumptions, then inspect live scenario schedules and charts. Rebuild for a changed hiring policy or refreshed publication images. |
| `report.html` | Select the scenario, org level and scope. Compare total cost with cumulative change, export a 3x PNG or use Print Board PDF. No server required. |
| `base/monthly.csv`, `base/ratios.csv` | Compare paid FTE with productive capacity. Check hiring queues, start delays, excess staffing and absorption time. |
| `base/bridge.csv`, `base/benchmarks.csv` | Trace FX and productivity, then examine stage comparisons before approving requests. |
| `base/events.csv`, `base/ledger.csv` | Audit request dates, starts and employee-month payroll. Also available for conservative and aggressive. |
| `checks.json`, `quality.md` | Check the run ID, residuals, monthly reconciliation, benchmark flags and hiring constraints. |
| `base/bridge_monthly.csv`, `base/approval_register.csv` | Trace annual drivers to months and assign an owner to each hiring decision in a private copy. |

### Review or revise in Excel

[![Synthetic Excel executive summary with waterfall, driver ranking and sensitivity table](examples/workbook.png)](examples/workforce.xlsx)

In **Inputs**, B through E are live sensitivity indices for the schedules. F through I are policy inputs for an engine refresh. Reset the indices to 1, edit the policy cells and save a copy. The sheet titles warn when the plan needs a refresh. Rebuild to recalculate staffing, attribution, embedded images and the offline report. Keep the original run folder and choose a new destination.

~~~sh
hre template --out ../private/starter.xlsx
hre plan --workbook ../private/starter.xlsx --out ../private/estimate --quick
hre plan --workbook ../private/starter.xlsx --out ../private/full
hre refresh --run ../private/full --workbook ../private/edited.xlsx --out ../private/revised
~~~

Fill the starter before running the plan. Edit the full output workbook for the refresh. The quick mode outputs numerical schedules, checks and a summary only. For the included 250-person workbook, use `--run examples` with your edited copy.

### Read the numbers like a CFO

1. Start with the opening payroll, proposed close and exit FTE. Confirm the period and currency. A year-end seat and a paid employee-month measure different things.
2. Check the ratio and capacity schedules before approving hiring. A queue suggests a recruiting constraint. FTE above required staffing can coexist with a capacity gap during onboarding.
3. Read volume alongside productivity. The engine reruns demand without productivity gains and compares paid exposure. Check mix and FX before treating a geographic change as a saving.
4. Test the budget against changes in average rate and paid FTE. Review below-minimum manager spans and compare with editable benchmarks. Stage references never set targets automatically.
5. At each close, import actuals and refresh the remaining months. Use the variance causes to distinguish a start delay from a recurring rate change.

## Finance operators

Give your assistant the [local skill](SKILL.md) and the paths to private working files. It runs the CLI and explains the generated numbers. Claude Code can use `/hre-start`, `/hre-refresh`, `/hre-demo`, `/hre-scrub`, `/hre-plan`, `/hre-drift` and `/hre-report` from this clone. For Codex, install the skill or use [.codex/prompts](.codex/prompts). In Cowork, add the local folder and ask it to follow SKILL.md. For example, "Show me why actual cost drifted from plan through June." See [operator examples](prompts/finance.md).

## Inputs and configuration

Use one file per stem in a directory. CSV, the first worksheet of XLSX, and JSON arrays of objects can be mixed. Use exact column names, ISO dates, YYYY-MM months, percentages as fractions and unscaled local money. Each org uses `company, division, department` and optional `team`. Reserve slash and vertical bar for hierarchy and policy keys.

| File stem | Fields |
|---|---|
| roster, individual | Org fields plus employee_id, role, track (IC or Manager), level (L1 to L7), country, currency, start_date, base, variable, employment_type and status or end_date. Annual base and variable are separate. For open or signed use expected_start, with start_date as fallback. |
| roster, bucket | Org fields plus role, level, country, headcount and avg_comp (annual base). Supply track, currency, variable, start_date and end_date when relevant. Split dissimilar employees before averaging. |
| drivers | month, driver, value, optional scope (full org path or group name). Provide historical and forecast months. Supply attainment as a named driver for sales. |
| fx | month, currency, rate in reporting USD per local unit for every required month, including USD at 1. |
| history, optional | month, employee_id, local and fx. Supply loaded monthly cost per FTE for each active roster ID over the last twelve historical driver months. FX must match the monthly table. |
| contractors, optional | month, org fields, country, currency, spend in local units. Use only one source per contractor. |
| overrides, optional | month, role, value for monthly AI workload reduction. This wins over the curve and YAML override. |

Use [the example configuration](configs/demo.yaml) as a starting point. Set synthetic to false for private inputs. Remove example promotion IDs, set the start and horizon, and review local rates, stage, manager bounds and driver names. Neighboring `scenarios.yaml`, `comp.yaml` and `benchmarks/STAGE.yaml` replace the bundled defaults. In the roles map set driver, signed shift, annual productivity, sales, or ai_mode with cap. Key attrition_rates by role or `role|level|country`. When division names differ, map G&A and Engineering to their local labels in benchmark_divisions. Override team spans by full path under spans. Set recruiting_cap to a number, null, or a map of recruiting groups and assign teams in recruiters. See [decisions](docs/decisions.md) for defaults.

```sh
hre validate --inputs data/synthetic/normal
hre run --inputs data/synthetic/normal --config configs/demo.yaml --scenario all --out hre_demo_output
hre drivers generate --driver ARR --start 2025-01 --value 31000000 --annual 0.24 --months 36 --out hre_demo_output/path.csv
hre report --run hre_demo_output
```

Use `--monthly` for monthly growth and `--seasonality` for twelve comma-separated factors starting in January. The run selector accepts all, conservative, base or aggressive. The stress cases use the same input format. Their scenario overrides are applied by `hre.synthetic.synthetic`.

## Privacy and close process

Use a private directory outside version control. Set HRE_SALT through your local secret manager. Use the same secret and text IDs for each related file. The scrubber keeps analytical fields from a fixed schema, drops personal free text, and derives stable 20-character salted SHA-256 pseudonyms. An optional `--mapping FILE` writes a separate local crosswalk. Avoid putting secrets into shell history. Scrubbed outputs still contain sensitive pay information. Keep `run.json` and the ledger private.

```sh
hre scrub --in ../private/source.csv --out ../private/inputs/roster.csv
hre drift --plan hre_demo_output --actuals ../private/close --closed-through 2027-06 --out ../private/revised
```

The actuals folder contains `actuals.csv`, `.json` or `.xlsx`. Use the ledger structure with one row per employee and closed month. Required fields are month, employee_id, org fields, role, level, country, currency, local (loaded monthly cash per FTE) and fx. Include fte, track, start_date, annual base, annual variable and ytd wages to preserve exact payroll state. Optional drivers and fx files update future assumptions. Read the per-case `drift.csv`, `reforecast.csv` and `reforecast_ledger.csv` alongside the updated report.

Closed cash always uses local cost times FX times FTE. Include all four monthly USD fields `base_cash`, `variable_cash`, `tax` and `benefits` for observed detail. With totals only, the ledger identifies amounts allocated by planned proportions and unmatched amounts under `unallocated_cash`. Check `component_source`. Update annual base, variable and year-to-date wages to carry a recurring pay change forward.

An optional `realization.csv` in the close folder takes month, role and value. Use one observed AI workload reduction fraction per ratio-driven role and closed month. Read the observed and planned fractions and the percentage-point difference in `ai_realization.csv`. No financial savings are inferred from these measurements.

## Attribution and verification

The five inputs to each bridge are local rate, unassisted volume, job and market shares, the productivity change in paid exposure, and FX. The engine evaluates every subset and weights marginal effects exactly as in all 120 orderings. The five contributions must reconcile within half a cent. Signed largest-remainder rounding keeps the displayed components tied to the net. Read [methodology](docs/methodology.md), [chart standards](docs/chart-standards.md), [the optional Sheets prompt](docs/google-sheets-canvas-prompt.md) and [spec coverage](docs/spec-traceability.md).

Development verification requires LibreOffice Calc, Poppler, Chromium and a compatible sans-serif font. CI installs those tools. For an environment without system Chromium, install it with `uv run playwright install chromium`.

```sh
uv run pytest
uv run python scripts/gate_check.py
```

The gate writes `gate_report.json`, `gate_report.md` and `artifacts/gate/`. Inspect all seven workbook pages and the screen and print captures per fixture. A review record is valid only for the identical set of PNGs. A different platform or renderer may require fresh review.

MIT license for this project. The vendored ECharts script is distributed with its [license](templates/echarts-LICENSE) and [notice](templates/echarts-NOTICE).
