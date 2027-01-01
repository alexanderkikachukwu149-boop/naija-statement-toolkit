# Private pilot facilitator record

Status: **blank template, no human sessions completed**. Save completed copies outside the source repository, only with participant consent. Do not record names, email addresses, bank details, private statement contents, screenshots of personal records or identifying device paths.

For each voluntary session, use a code such as P01. Record capability flags from the optional `doctor --json` output only after the participant agrees. Do not collect raw diagnostic logs. Record assistance rather than coaching participants toward the answer.

| Pilot code | Task | Outcome (pass / partial / blocked / not attempted) | Minutes | Help needed? | Fictional reproduction / UI confusion |
| --- | --- | --- | --- | --- | --- |
| P__ | | not attempted | | | |

Use [the scoring guide](first-use-trial.md) after participants have attempted [their tasks](pilot-participant.md). Separate application defects, unsupported formats and unfamiliarity. Retest confirmed defects against the same fictional input. Do not manufacture missing observations.

## Locally controlled original-format evaluation (separate from the fictional pilot)

This is a protocol for a volunteer using their own original export on their own computer. Do not collect, upload or copy the original statement. Do not use the original as a repository fixture. The volunteer can decide not to share any information.

1. Keep the original unchanged. Select only the intended account, currency, date and number convention.
2. Check the column/range mapping against the source. For scanned material, inspect each row; stop if legibility is inadequate.
3. Independently compare source transaction count, gross debit/credit totals and balance movement where available. Never send the values. Record only match / mismatch / unavailable for each control.
4. Compare the number of imported rows to the original; check that unmatched or withheld rows are explicitly explained. If uncertain, mark the attempt inconclusive.
5. Record the format family (CSV, XLSX, OFX/QFX, readable PDF, scan), capability flags, outcome, and a fictional reproduction of any issue if possible. No account/provider identifiers are required; optionally identify a provider only if the volunteer explicitly chooses to share this and it is not identifying.

One successful local import is evidence for that specific layout and configuration, not a certification for every statement from that provider. Public documentation may support a fictional fixture; do not infer real-world compatibility from it.

## Release decision

Keep all tests and feedback truthful. Before releasing, resolve any defect that changes amounts, suppresses rows or makes privacy boundaries unclear. Confirm source identity, license and publication scope with the owner. Do not publish participant records or financial outputs.
