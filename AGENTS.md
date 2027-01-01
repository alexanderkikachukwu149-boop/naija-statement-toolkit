# Development rules

- Keep this repository standalone. Never include unrelated private projects, customer data or credentials.
- Work locally and use fictional fixtures, no live financial records or bank credentials.
- Do not label a format as bank-supported until a legitimate sample establishes the schema. Do not infer debit/credit signs, ambiguous dates or currency.
- Preserve all rows; possible duplicates are hints, never silently dropped. Use exact integer minor units (kobo for NGN); do not mix currencies or silently convert values.
- Add regression tests for every change and report actual results. Preserve original files and refuse overwrites.
- Do not merge/deploy/publish, purchase services, or open external accounts without owner approval.
- Keep dependencies minimal; no unreviewed network calls, hooks or packages. Update README and roadmap after verified milestones.
