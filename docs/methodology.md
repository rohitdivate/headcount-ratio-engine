# How the plan reconciles

All examples are synthetic. Cash comp only, excludes SBC. Rates are illustrative assumptions. Store money in local units and FX as USD per local currency unit. Keep unrounded values until presentation.

## Capacity and staffing

The model reconstructs historical active positions from inclusive start and exclusive end months. For a role in one org, the baseline is total scoped driver units divided by active employee-months in the last twelve driver months. When fewer than twelve observations exist, use at most the latest three. Check the log and exhibit footer. Reconstructed history applies supplied base and target rates to active months. To use paid historical cash, supply a complete history table for the prior comparison period. This replaces monthly loaded cost for matched roster IDs and keeps roster-based staffing and ratios. The model rejects mismatched FX, duplicate IDs per month and incomplete coverage.

A positive role shift uses future demand. The series is held at either boundary. Let R denote the baseline units per FTE, g the annual regular improvement, t the plan month number starting at one and a the AI workload reduction. The effective capacity is

    R * (1 + g * t / 12) / (1 - a)

A cap rule limits effective capacity to its configured maximum. For a logistic rollout, a is zero before start, then ceiling divided by one plus exp of negative steepness times months from midpoint. A role override for the month takes precedence. Required IC staffing is driver units divided by this capacity. With a zero historical ratio the opening count is retained. With a positive baseline and zero future demand, target staffing is zero.

G&A steps and Engineering shares are iterated against total planned staffing, including managers. A team with I ICs and maximum span S needs ceil(I / S) managers. Under-span teams are flagged. Nothing in the simulation dismisses employees to meet a target. Expected monthly loss is active FTE times one minus the twelfth root of one minus the annual probability. Attrition retains its fractional value. The model withholds vacancies until their replacement lag permits a start. It rounds the remaining positive gap up, reserves pending requests, and processes due starts in request order. A staffed surplus stops new requests. Absorption time holds the target and attrition rate constant. A missing value denotes no finite crossing.

Paid FTE and productive capacity differ. For each start, the month-zero ramp is the first entry of the curve. The ledger applies that fraction to capacity and to sales variable pay. A ramp shortfall is visible in coverage. It does not create a second permanent request for a filled seat.

## Cash cost

Monthly wages are annual base divided by twelve plus annual variable target divided by twelve. For sales, multiply the variable portion by monthly attainment and ramp. Merit runs before promotion. For eligible people the prorated rate is the stated increase times the smaller of one and completed months divided by twelve. A promotion changes level and pay on the existing record. It creates no automatic vacancy.

Compute local employer charges per surviving worker before multiplying by expected FTE. Social contributions use the remaining calendar-year cap. Medicare is uncapped. Employer NI uses a monthly share of the annual secondary threshold. Provident contributions use a monthly wage cap and ESI applies up to its configured wage limit. Benefits are a percentage of wages. The most recent applicable country row governs. Contractor spend is converted separately and added only to total workforce cost.

## Exact bridge

Build one cell per org, role, grade, country, currency and matched month. Run the planner twice with identical capacity limits and hiring rules. The counterfactual turns off regular and AI gains. Define

- A as prior paid FTE, U as counterfactual paid FTE and C as planned paid FTE in the cell.
- V as the company total of A or U across the horizon, measured in employee-months.
- M as the cell share of company A or U. When one period is empty carry the other period's share.
- P as the average local loaded rate per paid FTE for the prior or planned cell. Use the observed side for missing rates and the counterfactual rate for counterfactual-only jobs.
- D as zero or C minus U. This captures the effect of productivity on filled seats, including interactions with hiring limits.
- F as the period's monthly reporting FX.

The value of any coalition is the sum over its org's cells of

    P * (V * M + D) * F

Switch P, V, M, D and F independently. The empty coalition reproduces prior payroll. The full coalition reproduces plan payroll. Company denominators are retained in every subgroup so contributions sum across the hierarchy. Volume includes the carry-in of earlier hires. Within-cell wage and load changes are price. Use the entry grade in these cells for continuing employees. A promotion changes operating grade and pay while preserving the original cohort for Price attribution. A change in the grade composition of new hires or markets can change Mix. Constant FX reprices the full planned quantities at prior rates. This view differs from the Shapley FX amount because Shapley shares interactions across factors.

For each factor and each predecessor subset of size k, weight the marginal change by k! (4-k)! / 5!. Evaluating the 32 distinct coalitions gives precisely the same average as 120 permutations. For the monthly breakdown, restrict the cells to the month and retain the annual denominators. Summing each monthly attribution reproduces the corresponding annual factor. Floating-point residuals at or above half a cent fail the run.

Scale signed contributions to the display increment. Floor each one, then award increments by descending fractional remainder until they reach the independently rounded net. Break equal remainders in factor order. No allocation crosses zero. Both sign and magnitude are preserved for losses rounded away from zero. Tiny charts switch to thousands. The net is printed with the waterfall, and each anchor is independently shown at display precision.

## In-year reconciliation

Match the pair of employee ID and month. Missing or early rows for a known planned ID and changes in FTE at the planned rate count as timing. An unmatched actual ID is unbudgeted. A changed role, org, level or country transfers the planned cost out and adds the new local rate at planned destination FX. Remaining differences go to rate/FX. Sum each paired posting up its own hierarchy and verify plan plus causes equals actuals.

Freeze closed records. Replace the saved planning state's active workers with the final closed roster and retain outstanding requests and backfill timers. Apply updated drivers and future FX, then rerun only open months. A full ledger with base, target, start date and year-to-date wages preserves the exact compensation state. Read actual, plan and re-forecast side by side in reforecast.csv.

Closed USD cost equals reported monthly loaded local cost per FTE times FX times FTE. A complete reported split must tie within half a cent. If the four fields are omitted, use the planned component proportions and label them as estimates. A copied plan row with unchanged component amounts and a changed total is also marked as estimated. Reject partial components and conflicting non-plan splits. When no planned proportions are available, carry the total as unallocated cash. The payment split used in a closed month never replaces annual contractual terms.

Observed AI reductions are optional. Match each closed month and ratio-driven role with the AI curve or exact override. The percentage-point gap is 100 times the observed fraction less 100 times the planned fraction. This comparison does not change payroll or open hiring assumptions.
