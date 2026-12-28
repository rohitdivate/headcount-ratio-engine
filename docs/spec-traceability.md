# v1 coverage map

Module paths are relative to `src/hre`. Test names refer to `tests/test_model.py`, `tests/test_finance.py` and `tests/test_delivery.py`. Gate functions are in `scripts/gate_check.py`.

| No. | Capability | Implementation | Check |
|---:|---|---|---|
| 1 | Install and CLI | pyproject.toml, cli.py, CI | test_cli, test_operator_files |
| 2 | Operator workflows | SKILL.md, .claude, .codex, prompts | test_operator_files |
| 3 | Offline example | synthetic.py, run.py | test_pack, test_portfolio_outputs |
| 4 | Pseudonyms and mapping | io.scrub | test_scrub |
| 5 | Synthetic sources | synthetic.py, AGENTS.md | test_synthetic_sources, test_portfolio_outputs |
| 6 | Three file types and diagnostics | io.read, io.table | test_schema_and_bucket |
| 7 | Aggregated roster | io.table, engine.Model | test_schema_and_bucket |
| 8 | Hierarchy | engine.portfolio, drift.variance | test_portfolio_outputs, test_portfolios |
| 9 | Geography and FX | comp, engine.portfolio.bridges | test_one_factor, test_portfolio_outputs |
| 10 | Offers and requisitions | engine.Model.initial | test_lead_queue |
| 11 | Driver paths | io.generate, cli.py | test_generator |
| 12 | Stage references | configs/benchmarks, engine.portfolio | test_benchmark_aliases, test_portfolio_outputs |
| 13 | Trailing baseline | engine.baseline, run.py | test_short_and_freeze, test_rules |
| 14 | Leverage, demand, lead and ramp | engine.Model.demand, comp.cost | test_lead_queue, test_portfolio_outputs |
| 15 | Upward rounding | engine.rules.hires | test_rules |
| 16 | Manager span | engine.rules.managers, engine.Model | test_rules, test_backfill |
| 17 | Expected attrition and replacement | engine.Model.run | test_backfill |
| 18 | Freeze and absorption | engine.rules.absorb | test_short_and_freeze |
| 19 | Productivity layers | engine.rules.gain, required | test_rules |
| 20 | Recruiting throughput | engine.Model.run | test_lead_queue |
| 21 | Three scenarios | configs/scenarios.yaml, export.exhibits | test_pack, check_browser |
| 22 | Cash scope | comp.cost, hre.SCOPE | test_pack |
| 23 | Prorated cycles | comp.cycle | test_promotion_and_ramp |
| 24 | Internal moves | comp.cost | test_promotion_and_ramp |
| 25 | Variable and attainment | comp.cost | test_promotion_and_ramp |
| 26 | Employer charges | comp.payroll, configs/comp.yaml | test_wage_caps |
| 27 | Vendor costs | engine.portfolio | test_portfolio_outputs |
| 28 | Five-factor attribution | bridge.decomposition | test_all_orderings, test_portfolios, test_one_factor |
| 29 | Signed rounding | bridge.rounded | test_portfolios, test_all_orderings |
| 30 | Variance and restart | drift.splice, variance | test_historical_replay, test_drift_factors |
| 31 | Tab order | export.book | test_pack |
| 32 | Formula conventions | export.book, export.verify | test_pack, parity |
| 33 | Visual system | theme, export.exhibits | check_browser, check_colors, test_pack |
| 34 | Embedded and native exhibits | export.book, docs/google-sheets-canvas-prompt.md | test_pack, check_print |
| 35 | Offline report | templates/report.html, export.html | check_browser, test_pack |
| 36 | Failure reports | scripts/gate_check.py | check_fixture, finish, CI exit code |
| 37 | Text extents and overflow | export.exhibits.Chart.render | check_fixture, check_browser, check_print |
| 38 | Contrast | theme.contrast | check_colors, test_pack |
| 39 | Six end-to-end cases | synthetic.FIXTURES, export.verify | check_fixture, check_print, test_pack, test_portfolios, test_historical_replay |

## Release and onboarding checks

| Behavior | Implementation | Test |
|---|---|---|
| Stable hiring decisions and pay | engine.hiring_template, engine.Model | test_row_order_independent_including_hire_pay_and_queue |
| Promotions affect Price | comp.cost, engine.portfolio.bridges | test_promotion_is_price_only |
| Signed seats, recruiting queue and holds | engine.positions, engine.Model.run | test_dated_positions_respect_demand_and_capacity |
| Guided starter and validation | intake, cli.plan | test_starter_template_validation |
| Quick and full parity, workbook warnings and refresh | run.build, run.refresh, export.book | test_guided_estimate_and_refresh |
| Historical payroll, monthly attribution and checks | engine.Model.apply_history, assurance.reconcile | test_monthly_contributions_and_imported_history |
| Closed payroll detail and observed productivity | drift.closed_cost, drift.realization | test_splice_preserves_closed_cash_detail, test_close_report_and_observed_ai |
