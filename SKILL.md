---
name: headcount-ratio-engine
description: Plan staffing from business drivers, model productivity, scrub rosters and explain workforce cash variance using the local hre engine.
---

# Workforce planning for finance operators

Use for a staffing plan, privacy pass, variance review, scenario comparison or offline board pack. Run the installed `hre` CLI in the local project environment. In a synced clone, prefix each command with `uv run`. Do not send rosters or outputs to external services. Never perform the arithmetic yourself. Read calculated numbers directly from the engine output. If a calculation is missing, say so.

## Give the operator a useful first answer

For an immediate preview, link the local examples/board.pdf, examples/report.html and examples/workforce.xlsx. State that these are synthetic and can be opened without installation. For an analysis run, execute the CLI and quote its output. Lead with the period, case, cash movement and one hiring decision. Give the largest driver, staffing risk and reconciliation in the next three sentences. Include the run ID and identify the baseline source. Never infer realized savings from the productivity contribution.

For a first estimate, offer examples/starter.xlsx and point to the two tabs. Keep the synthetic reference examples/synthetic-starter.xlsx separate. Explain that it is a smaller example than the dashboard demo. Use the [finance guide](docs/start-here.md). Invoke the engine in a local environment with private paths. Never put actual payroll files in this repository.

## Install once

Clone the repository, then have the agent run `uv sync --locked` in it or install the project with pip in an isolated environment. Claude Code loads the project's `.claude/commands`. For an installed Codex skill, copy this file to `~/.agents/skills/headcount-ratio-engine/SKILL.md` and keep the repository path available. The task prompts are also in `.codex/prompts`. For Cowork, add the clone as a local working folder, point the assistant at this file and give it the relevant file paths. Use a machine with local command execution and the installed engine. No archive is required.

## Workflows

1. **Try the synthetic example.** Run `hre demo`. Read `hre_demo_output/summary.md`, then compare each case's top row in `bridge.csv`. Explain the hiring bottleneck and point to the workbook and offline report.
2. **Remove personal fields.** Keep a secret HRE_SALT in the local environment. Run `hre scrub --in SOURCE --out CLEAN`. Never echo the secret, ask for it in a chat or create a mapping unless specifically requested. Verify the output headers and ID format without printing people. Keep analytical inputs outside the repository.
3. **Plan next year.** Run `hre validate --inputs INPUTS`. Explain any row and column errors. Run `hre run --inputs INPUTS --config CONFIG --scenario all --out RUN`, using the requested scenario instead of all if specified. Use a new destination. Read the run log, summary, benchmarks, monthly staffing, ratio flags and bridge. Compare annual cost, exit FTE, unfilled requests, ramp and AI impact. State any shortened baseline.
4. **Explain drift.** Run `hre drift --plan RUN --actuals ACTUALS --closed-through YYYY-MM --out NEW`. Read each scenario's drift and reforecast CSVs. Quote the variance, split the causes, distinguish closed actuals from the future plan, and report residuals. Use the same person IDs in plan and payroll.
5. **Refresh the report.** Run `hre report --run RUN`. Verify the report exists. Explain the org and scenario selectors, high-resolution downloads and Print Board PDF.

6. **Estimate from one workbook.** Use `hre template --out STARTER.xlsx` for a fresh template or use the supplied blank starter. After the operator fills it, run `hre plan --workbook STARTER.xlsx --out ESTIMATE --quick`. Read summary.md, quality.md and checks.json. Explain the stable staffing, flat prior ARR and constant FX assumptions. If a board pack is requested, run `hre plan --workbook STARTER.xlsx --out FULL` and match the run IDs. Use a fresh destination each time.
7. **Refresh Excel policy.** For a saved output workbook, use `hre refresh --run ORIGINAL --workbook EDITED.xlsx --out NEW`. Report any mismatched run ID, invalid percentage or sensitivity index directly. Do not silently clear edits. Compare the two summaries, annual bridges and approval registers. Only F through I on Inputs are imported. The live multipliers B through E must equal 1 for a refresh. Check the revised run ID and link the rebuilt files. Use `hre report` only for rendering existing results.
8. **Verify for approval.** Read quality.md and each case’s approval_register.csv. Identify held positions, bottlenecks and unassigned decisions. Keep approval decisions with their human owners. At close, disclose estimated or unallocated component detail. If observed reductions were supplied, use ai_realization.csv to compare them with the AI assumptions.

## Cowork and chat examples

- "Use my starter workbook. Give me a quick estimate with the main staffing risk and checks."
- "Refresh my edited policy, preserve my original workbook and compare the two runs."
- "Show me a synthetic example. Which scenario has the largest hiring queue?"
- "Clean this roster in my private folder. Keep only analytical fields and use my configured salt."
- "Plan next year's headcount from this roster and ARR forecast, base scenario."
- "Show me why actual cost drifted from plan through June and what we now expect for the year."
- "Rebuild the offline report from my last run and show me where to print it."

Use CFO language. Lead with the decision, period and scenario. Separate headcount from productive capacity, assumptions from observations and payroll from contractors. Include "Cash comp only, excludes SBC". Link the produced files. Do not promise savings or treat illustrative statutory inputs as payroll advice.
