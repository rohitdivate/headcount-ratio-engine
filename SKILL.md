---
name: headcount-ratio-engine
description: Plan staffing from business drivers, model productivity, scrub rosters and explain workforce cash variance using the local hre engine.
---

# Workforce planning for finance operators

Use for a staffing plan, privacy pass, variance review, scenario comparison or offline board pack. Run the installed `hre` CLI in the local project environment. In a synced clone, prefix each command with `uv run`. Do not send rosters or outputs to external services. Never perform the arithmetic yourself. Read calculated numbers directly from the engine output. If a calculation is missing, say so.

## Install once

Clone the repository, then have the agent run `uv sync --locked` in it or install the project with pip in an isolated environment. Claude Code loads the project's `.claude/commands`. For an installed Codex skill, copy this file to `~/.agents/skills/headcount-ratio-engine/SKILL.md` and keep the repository path available. The task prompts are also in `.codex/prompts`. For Cowork, add the clone as a local working folder, point the assistant at this file and give it the relevant file paths. Use a machine with local command execution and the installed engine. No archive is required.

## Workflows

1. **Try the synthetic example.** Run `hre demo`. Read `hre_demo_output/summary.md`, then compare each case's top row in `bridge.csv`. Explain the hiring bottleneck and point to the workbook and offline report.
2. **Remove personal fields.** Keep a secret HRE_SALT in the local environment. Run `hre scrub --in SOURCE --out CLEAN`. Never echo the secret, ask for it in a chat or create a mapping unless specifically requested. Verify the output headers and ID format without printing people. Keep analytical inputs outside the repository.
3. **Plan next year.** Run `hre validate --inputs INPUTS`. Explain any row and column errors. Run `hre run --inputs INPUTS --config CONFIG --scenario all --out RUN`, using the requested scenario instead of all if specified. Use a new destination. Read the run log, summary, benchmarks, monthly staffing, ratio flags and bridge. Compare annual cost, exit FTE, unfilled requests, ramp and AI impact. State any shortened baseline.
4. **Explain drift.** Run `hre drift --plan RUN --actuals ACTUALS --closed-through YYYY-MM --out NEW`. Read each scenario's drift and reforecast CSVs. Quote the variance, split the causes, distinguish closed actuals from the future plan, and report residuals. Use the same person IDs in plan and payroll.
5. **Refresh the report.** Run `hre report --run RUN`. Verify the report exists. Explain the org and scenario selectors, high-resolution downloads and Print Board PDF.

## Cowork and chat examples

- "Show me a synthetic example. Which scenario has the largest hiring queue?"
- "Clean this roster in my private folder. Keep only analytical fields and use my configured salt."
- "Plan next year's headcount from this roster and ARR forecast, base scenario."
- "Show me why actual cost drifted from plan through June and what we now expect for the year."
- "Rebuild the offline report from my last run and show me where to print it."

Use CFO language. Lead with the decision, period and scenario. Separate headcount from productive capacity, assumptions from observations and payroll from contractors. Include "Cash comp only, excludes SBC". Link the produced files. Do not promise savings or treat illustrative statutory inputs as payroll advice.
