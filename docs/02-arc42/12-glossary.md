# 12. Glossary

Terms used in the code, the reports and these documents.

| Term | Definition |
|------|------------|
| Activity date | The UTC day on which the processor timestamped a charge, refund or dispute. One payout per currency covers one activity date |
| ADR | Architecture Decision Record: one decision with its context and consequences, in `docs/04-adr/` |
| Advisory lock | A PostgreSQL lock taken by name; here it lets only one `recon run` work at a time |
| arc42 | A 12-section template for describing a software architecture: this folder |
| Bank line | One row of the bank statement export: value date, reference, description, currency and amount |
| Books | Harbourline's own records, exported as `orders.csv` from the Booking Application |
| C4 model | Architecture diagrams at four zoom levels (context, container, component, code), in `docs/03-c4-model/` |
| Cash at risk | Exposure that is real money owed, missing or to recover: every category except records to correct |
| Charge | A card payment attempt at the processor; it succeeds or fails |
| Checked and fine | Data that looks wrong but is correct, such as repeated webhooks or a declined card retried successfully; counted in the report, not reported as a problem |
| Contract fee | The fee Harbourline agreed with the processor for each currency, for example 1.5% + 0.25 for EUR, rounded half-up to the minor unit |
| Discrepancy | The brief's word for a problem found; the code calls it a finding |
| Dispute | A customer's challenge of a charge through their card issuer; the processor withdraws the amount plus a dispute fee |
| Expected payout | What the processor should pay for one currency and activity date: charges, minus the fees taken, the refunds, and the disputes with their fees |
| Exposure | Money at stake, per currency and category; never converted between currencies |
| Finding | One discrepancy, with its type, IDs, currency, amount, evidence, exposure and recommended action |
| Idempotent | Giving the same result however many times it is repeated |
| Livemode | A flag on each processor event; events with `livemode` false are test-mode events and are ignored |
| MADR | Markdown Any Decision Records, the ADR format used here (version 4.0) |
| Minor unit | The smallest unit of a currency: a cent for EUR, GBP and USD, a yen for JPY |
| Natural key | An identifier that comes with the data itself, such as an event id or an order id, used here to store each fact once |
| Occurrence | The number of an exact repeat of a bank line within one statement: 1 for the first, 2 for the second |
| Payment intent | The processor's id for one attempt to collect an order's money; orders store it as `payment_ref` |
| Payout | The processor's daily transfer per currency to the bank, net of fees |
| Processor | The payment processor, which takes card payments and sends webhook events |
| Records to correct | Exposure where only the books are wrong and the cash itself is right (category `book_correction`) |
| Refund | Money returned to a customer for a charge; the processor keeps its fee |
| RTM | Requirements Traceability Matrix: each requirement linked to its design, code and tests, in `docs/05-rtm/` |
| UTC | Coordinated Universal Time: the processor's clock, and the clock of the payout day |
| Value date | The day a payout reaches the bank: the activity date plus two calendar days |
| Webhook event | A message the processor sends when something happens to a charge, refund or dispute; delivered at least once and not always in order |
