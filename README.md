# Headcount Ratio Engine

Plan hiring from demand, estimate the value of productivity and explain the year-over-year cash change down to a team. The engine runs locally on Python 3.11 or later. All included data, operating assumptions and benchmarks are synthetic.

**Cash comp only, excludes SBC.** Payroll includes base, variable, employer charges and benefits. The separate workforce total adds contractor spend. AI tooling costs are outside the model.

## 60-second quickstart

From a clone of the repository, run

```sh
uv sync --locked
uv run hre demo
```

For pip, use an activated virtual environment and run

```sh
python -m pip install -e .
hre demo
```

After installation the demo works offline. It creates `hre_demo_output/` with a 250-person synthetic SaaS roster, 40 roles, the US, UK and India, two historical years and a monthly one-year plan. Choose another destination with `--out DIR`. For a uv checkout, prefix the remaining commands with `uv run`.

| Open | Decision it supports |
|---|---|
| `summary.md`, `run.log` | Establish the period, scenario, baseline window and scope before comparing numbers. |
| `workforce.xlsx` | Review the seven-tab pack. Stress the yellow assumptions, then inspect live scenario schedules and charts. Rebuild for a changed hiring policy or refreshed publication images. |
| `report.html` | Select the scenario, org level and scope. Compare total cost with cumulative change, export a 3x PNG or use Print Board PDF. No server required. |
| `base/monthly.csv`, `base/ratios.csv` | Compare paid FTE with productive capacity. Check hiring queues, start delays, excess staffing and absorption time. |
| `base/bridge.csv`, `base/benchmarks.csv` | Trace FX and productivity, then examine stage comparisons before approving requests. |
| `base/events.csv`, `base/ledger.csv` | Audit request dates, starts and employee-month payroll. Also available for conservative and aggressive. |

### Read the numbers like a CFO

1. Start with the opening payroll, proposed close and exit FTE. Confirm the period and currency. A year-end seat and a paid employee-month measure different things.
2. Check the ratio and capacity schedules before approving hiring. A queue suggests a recruiting constraint. FTE above required staffing can coexist with a capacity gap during onboarding.
3. Read volume alongside productivity. The engine reruns demand without productivity gains and compares paid exposure. Check mix and FX before treating a geographic change as a saving.
4. Test the budget against changes in average rate and paid FTE. Review below-minimum manager spans and compare with editable benchmarks. Stage references never set targets automatically.
5. At each close, import actuals and refresh the remaining months. Use the variance causes to distinguish a start delay from a recurring rate change.

## Finance operators

Give your assistant the [local skill](SKILL.md) and the paths to private working files. It runs the CLI and explains the generated numbers. Claude Code can use `/hre-demo`, `/hre-scrub`, `/hre-plan`, `/hre-drift` and `/hre-report` from this clone. For Codex, install the skill or use [.codex/prompts](.codex/prompts). In Cowork, add the local folder and ask it to follow SKILL.md. For example, "Show me why actual cost drifted from plan through June." See [operator examples](prompts/finance.md).

## Inputs and configuration

Use one file per stem in a directory. CSV, the first worksheet of XLSX, and JSON arrays of objects can be mixed. Use exact column names, ISO dates, YYYY-MM months, percentages as fractions and unscaled local money. Each org uses `company, division, department` and optional `team`. Reserve slash and vertical bar for hierarchy and policy keys.

| File stem | Fields |
|---|---|
| roster, individual | Org fields plus employee_id, role, track (IC or Manager), level (L1 to L7), country, currency, start_date, base, variable, employment_type and status or end_date. Annual base and variable are separate. For open or signed use expected_start, with start_date as fallback. |
| roster, bucket | Org fields plus role, level, country, headcount and avg_comp (annual base). Supply track, currency, variable, start_date and end_date when relevant. Split dissimilar employees before averaging. |
| drivers | month, driver, value, optional scope (full org path or group name). Provide historical and forecast months. Supply attainment as a named driver for sales. |
| fx | month, currency, rate in reporting USD per local unit for every required month, including USD at 1. |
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

## Attribution and verification

The five inputs to each bridge are local rate, unassisted volume, job and market shares, the productivity change in paid exposure, and FX. The engine evaluates every subset and weights marginal effects exactly as in all 120 orderings. The five contributions must reconcile within half a cent. Signed largest-remainder rounding keeps the displayed components tied to the net. Read [methodology](docs/methodology.md), [chart standards](docs/chart-standards.md), [the optional Sheets prompt](docs/google-sheets-canvas-prompt.md) and [spec coverage](docs/spec-traceability.md).

Development verification requires LibreOffice Calc, Poppler, Chromium and a compatible sans-serif font. CI installs those tools. For an environment without system Chromium, install it with `uv run playwright install chromium`.

```sh
uv run pytest
uv run python scripts/gate_check.py
```

The gate writes `gate_report.json`, `gate_report.md` and `artifacts/gate/`. Inspect all seven workbook pages and the screen and print captures per fixture. A review record is valid only for the identical set of PNGs. A different platform or renderer may require fresh review.

MIT license for this project. The vendored ECharts script is distributed with its [license](templates/echarts-LICENSE) and [notice](templates/echarts-NOTICE).
