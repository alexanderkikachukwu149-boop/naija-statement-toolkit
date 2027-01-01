# Evidence for Nigerian export formats — 2027-01-01

We deliberately distinguish format documentation from actual verified imports. No real account, statement, credential or payment was accessed.

| Provider / source | What public documentation establishes | Toolkit support status |
|---|---|---|
| [Bankstract output schema](https://github.com/logickoder/bankstract/blob/main/README.md#output) | Date/narration/debit/credit/balance/reference/currency/has_time; separate debit and credit; padded time flagged | Independent layout reader tested with invented records; not a direct PDF/XLSX parser or a certified bank import. |
| [Paystack dashboard data exports](https://support.paystack.com/en/articles/2124802) | Merchant reports can be exported as CSV with configurable columns. Successful-transaction export can include reversed records. | Not certified; payment status, fees, payouts and reversals require merchant-specific treatment. Do not map a gross amount to a bank deposit blindly. |
| [Moniepoint business statement download](https://support.moniepoint.com/topics/account-information-and-updates-234/how-do-i-download-my-statement-of-account-430) | Business statement types can be downloaded as Excel or PDF. | A restricted standard XLSX range extractor is now synthetic-tested; The generic restricted readable-PDF and clean-scan workflows are now synthetic-tested, but direct Moniepoint PDF import is not certified; legacy XLS remains unsupported. No real Moniepoint workbook or automatic provider-specific extraction tested. Select the worksheet/range and map the extracted CSV explicitly. |
| [Access Bank WaaS CSV](https://waas-docs.accessbankplc.com/latest/transactions-%26-transfers/download-transactions/) | Wallet API transaction export documents transaction reference, date, debit/credit accounts, amount, status and narration. | NOT a personal account statement. Separate review adapter implemented and synthetic-tested: explicit wallet and NGN perspective; failed, unrelated, self, unknown and repeated/conflicting reference groups preserved but withheld from candidate totals. No real export tested. No API calls or credentials. |

## Next validation milestones

- Prefer public schemas with distinct posted debit and credit fields, or a locally generated fictional fixture derived from a documented layout.
- For account-relative transfer or status-based feeds, define accounting semantics before coding. Preserve rejected or excluded records in a review report rather than silently dropping them.
- Do not use real statements in this repository; if a user wants to validate their own file, use the local application only, and never share the file or values. Use synthetic fixtures for reproducible tests.
- Bank-specific promotional claims require evidence of an actual supported layout, documented currency/direction and regression tests. A successful custom mapping is not proof of all statements from that bank.

## OFX / QFX bank statement subset

Official [FDX specifications](https://financialdataexchange.org/about-fdx/ofx-work-group/) distinguish XML 2.x and SGML 1.x. The [2.2 statement-transaction table](https://financialdataexchange.org/common/Uploaded%20files/OFX%20files/OFX%202.2.pdf#page=225) identifies TRNAMT sign as movement direction; FITID is an account/provider-scope identifier. We use explicit CURDEF, refuse currency overrides/corrections/pending or other unsupported scopes, retain repeated IDs and source ordinals, and keep reported statement balances separate. Two original synthetic XML/SGML fixtures and CLI/UI regression tests exercise this documented subset. No real institution export validated.
