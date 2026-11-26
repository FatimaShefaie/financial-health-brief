# Business rules

Source: [Original Work Sim interview export](../../interviews/interview-r62mbg-20261126-1513.md).

## Source roles and owners

| Source | Role in the brief | Owner |
|---|---|---|
| Transaction ledger | Daily activity by status and month-to-date posted spend by category | Operations |
| Budget targets | Numeric monthly targets for comparison by category | Finance |
| Revenue snapshot | Revenue and outstanding balances on the two reporting dates | Finance |

Confirm questions about source versions or data quality with the responsible team through the operations owner. Use the Sheets with view-only access and show the source versions used in the draft.

## Transaction activity

Use rows dated exactly on the reporting date for the daily posted, pending-confirmed, and disputed-confirmed totals. Keep the three statuses separate. Only the posted total represents posted activity. Show the prior business day's posted total and the change from that total to the reporting day's posted total.

For pending or disputed rows with an unknown amount, leave the amount blank, exclude it from the totals, and flag the item for escalation through the operations owner. Preserve the transaction ID so reviewers can trace the item.

## Budget comparison

Compare month-to-date posted spend from the ledger with the numeric budget target for each category. A variance is material only when its absolute amount is strictly greater than both 10% of the budget baseline and 500 USD. Equality at either threshold does not qualify. Flag missing category mappings for review.

## Revenue and outstanding balances

Compare revenue and outstanding balances on the reporting date and the prior business day. Leave a comparison unresolved if a snapshot is missing or the figures cannot be reconciled. Route the item to Finance through the operations owner before drawing a conclusion.

## Missing sources and human review

If a required Sheet is missing or inaccessible, stop the run and identify the affected source. Document the unresolved failure and notify the responsible source owner through the operations owner. The Skill invalidates earlier CSVs and drafts at the required output paths when a source fails to load or validate.

The operations owner receives the draft for human review. Put the separated transaction activity first. Make figures traceable, support conclusions with source evidence, and show material changes, budget risks, revenue, balances, and unresolved items. The Skill performs read-only calculations and prepares a draft. The operations owner controls distribution and approves spending decisions, dispute handling, escalations, and changes.

## Open items

- **Academy business-day calendar.** Confirm which dates the academy treats as business days, including holidays and other closures.

## Confirmed dates for this brief

The Finance and Operations Manager confirmed **August 11, 2026** as the reporting date and **August 10, 2026** as its prior business day in the [Work Sim follow-up export](../../interviews/interview-r62mbg-20261126-1628.md). These dates match the live verification run. Supply both dates when running the Skill.
