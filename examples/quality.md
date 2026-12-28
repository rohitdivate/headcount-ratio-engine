# Input and payroll checks

Run DB0F8CF89A3A | Cash comp only, excludes SBC

Prior payroll reconstructed from roster dates and rates. T12M. Check the opening amount against payroll before approving any change.

250 roster records, 144 driver observations and 108 FX rates.

Company totals use base, variable pay, employer taxes and benefits. Contractors are separate. A tie confirms arithmetic only. Verify the rates, forecast and productivity evidence independently.

| Case | Largest USD gap | Peak held seats | Peak queue | Below full capacity | Benchmark flags |
|---|---:|---:|---:|---:|---:|
| Conservative | 0.000000008 | 0 | 22 | 8 months | 0 |
| Base | 0.000000009 | 0 | 28 | 9 months | 0 |
| Aggressive | 0.000000006 | 0 | 29 | 10 months | 2 |

Use checks.json for full precision. Open each case’s approval_register.csv for proposed starts and unresolved requests. The owner and decision columns are blank for review. See benchmarks.csv for reference flags.
