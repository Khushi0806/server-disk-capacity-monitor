# Server Disk Capacity Monitor

A Python 3.10+ command-line tool that validates daily disk/inode CSV snapshots and evaluates JSON capacity rules. It uses only the Python standard library.

## Run

From the project root, use `python alerts.py disk_usage.csv rules.json`. For usage, run `python alerts.py --help`. No installation step or third-party packages are required. Run tests with `python -m unittest discover -s tests -v`.

## Rules

- `utilization_pct`: fires at or above disk use threshold; rearms only below threshold minus hysteresis.
- `daily_growth_gb`: fires when the minimum daily increase holds for the configured consecutive days; gaps and insufficient growth break the streak.
- `days_to_full`: divides remaining capacity by the arithmetic mean of all daily changes in the lookback window; predicts only when that mean is positive and displays whole days rounded down.
- `inode_divergence`: fires when inode use minus disk use reaches its threshold after being below it on the previous calendar day.

## Inputs and assumptions

CSV columns are `date,host,used_gb,total_gb,inode_pct`; dates use `YYYY-MM-DD`. Rows are sorted by host/date. Duplicate host-days, malformed fields, negative storage, zero capacity, storage above capacity, and inode percentages outside 0-100 are rejected. Days-to-full windows require every calendar transition in the lookback; a missing date invalidates that window. The assessment does not specify this missing-transition policy.

## AI assistance and verification

AI-assisted development included initial project generation, an independent requirements audit, correction of the `days_to_full` average (which initially excluded zero and negative changes), additional edge-case and CLI tests, and final QA. The corrected rule averages all lookback transitions and predicts only when the average is positive. See `AI_PROMPTS.md` for prompt records and outcomes.

## Verified on Windows

- `python -m unittest discover -s tests -v`: 46 tests passed, 0 failed.
- `python alerts.py disk_usage.csv rules.json`: ran successfully and generated four alerts covering all four rule types, sorted by date and numeric rule ID.
- `python alerts.py --help`: executed successfully.
- Missing CSV and missing JSON inputs produce the expected error diagnostics.
- No-alert scenario: exit code 0; stdout and stderr were empty. The original input files remained unchanged.
