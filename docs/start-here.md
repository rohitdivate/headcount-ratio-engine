# A first payroll decision in one minute

**Cash comp only, excludes SBC.** All examples use synthetic data. The estimates include employer taxes and benefits. Contractors sit outside payroll.

## Read the example without installing anything

Open the [board PDF](../examples/board.pdf) or download the [single-file report](../examples/report.html) and open it locally. Start with **Base**. Only the scenario selector changes the company figures.

| What to ask | What the synthetic plan says | How to check |
|---|---|---|
| How much more cash? | Payroll rises $7.5M to $42.7M, up 21.3%. | Expand **Check the numbers and assumptions**. Compare the plan and prior totals with [the first row of the bridge](../examples/base/bridge.csv). |
| What is driving that? | Staffing volume adds $9.9M. Modeled productivity offsets $2.8M. | Review all five factors together. Price includes promotions. Productivity includes regular and AI gains. |
| Which month needs attention? | April capacity covers 86.1% of need. The plan has 36 delayed starts over the year. | Open **Ratios & AI** in the [workbook](../examples/workforce.xlsx). Compare April productive FTE with required FTE and check [proposed starts](../examples/base/approval_register.csv). |
| Can I rely on the baseline? | The engine reconstructs $35.2M in prior payroll. | Match your own opening balance against paid payroll. The [checks](../examples/quality.md) confirm arithmetic. They cannot verify your business assumptions. |

The workbook, report and checks carry the same run ID. Use matching files. Figures shown in millions are rounded. Reconciliation uses full precision.

## Make a first estimate

1. Save the [blank starter](../examples/starter.xlsx) privately. See a [four-row example](../examples/synthetic-starter.xlsx) for the format. This small example is independent of the 250-person demo.
2. In **Start here**, enter the year, latest annual recurring revenue in USD and growth as a percentage. Confirm attrition. Leave both productivity assumptions at zero unless there is evidence to support them.
3. In **Teams**, enter one row for each group sharing role, country, level and pay. Enter annual base and variable pay per person in local currency. List managers separately. Use IC for individual contributors. Enter zero for no variable pay. Paste values, without formulas or personal details.
4. Add USD per local currency for each country used. Save the workbook. With the [local skill](../SKILL.md) installed, ask your assistant for the following.

> Run a quick base estimate from my workbook in a new private folder. Show the payroll change, the month with the lowest staffing coverage and the reconciliation. Flag any estimates that need verification. Then create the full offline dashboard and workbook in a different folder.

The quick estimate and full pack use the same calculations. The starter assumes today's staff and ARR held steady throughout the prior year. It uses constant FX, one ARR driver, target variable pay, an illustrative merit cycle and illustrative country rates. Use the [detailed input route](../README.md#inputs-and-configuration) to calibrate a budget with historical payroll, other demand drivers, changing FX, promotions and contractors.

## Change the hiring plan safely

Open **Inputs** in the output workbook. Yellow cells in columns B through E apply immediate multipliers to the schedules. Charts embedded on the executive summary retain the published inputs.

To change hiring, reset B through E to 1, change growth, regular productivity, AI ceiling or attrition in F through I and save a copy. **Refresh required** appears on every sheet. Keep the original run folder with its run.json file. Ask your local assistant to perform this step.

> Refresh the original plan from my edited workbook into a new folder. Compare the two base cases, show which assumptions changed and give me the new run ID and reconciliation.

The refresh reads only policy columns F through I. For roster, payroll or driver changes, update the source files and run the plan again.

## Before authorizing a hire

- Confirm the opening payroll, approved rates and timing with payroll owners.
- Review demand, start date, onboarding and full-year cost for each position. The register provides blank owner and decision columns. Save approvals in a separate private copy.
- Compare the plan with a zero-productivity case. The engine excludes software and compute costs. Observed workload reductions alone do not establish a cash saving.
- For a monthly close, supply matching pseudonymous IDs and actual payroll. Review any estimated or unallocated amounts in the reforecast ledger before signing off.
