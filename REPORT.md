# Harbourline payment reconciliation, 23 Mar 2026 to 5 Apr 2026

This report compares three exports: the orders export (420 orders), the payment processor's notifications (424 distinct events) and the bank statement (50 lines). Amounts stay in their own currency; nothing is converted. All times are UTC.

## The short version

- **17 discrepancies** to deal with, in EUR, GBP and USD. Nothing is wrong in JPY.
- **Money involved:** EUR 856.50, GBP 794.73 and USD 879.60.
- **Cash at risk:** EUR 433.50, GBP 709.73 and USD 879.60. This money is owed, missing or still to recover.
- **Records to correct:** EUR 423.00 and GBP 85.00. Here the cash is right and only the records are wrong.
- **Payouts:** 48 of 50 daily payouts reached the bank to the cent.
  - The EUR payout for 1 Apr 2026 arrived EUR 150.00 short. The gap is exactly the refund on order ORD-100226, which our system was never told about.
  - Bank transfer TRF0566107079 (GBP 492.23) is listed twice on the statement for 30 Mar 2026.
  - The USD payout of USD 685.60 for 2 Apr 2026 never reached the bank. It was due on 4 Apr 2026.

## Do these first

7 high-priority items, most urgent first. The evidence for each is under "Every discrepancy".

| # | Item | Amount | First step |
|---:|---|---:|---|
| 1 | Order ORD-100241: customer disputed a payment (chargeback) | EUR 364.00 | Send evidence to the processor before the dispute deadline |
| 2 | USD payout for 2 Apr 2026: expected payout never reached the bank | USD 685.60 | Ask the processor where this payout went |
| 3 | Order ORD-100309: customer charged twice for one order | EUR 59.50 | Refund the extra charge |
| 4 | Order ORD-100008: customer charged for a cancelled order | GBP 59.50 | Refund the customer, or reinstate the order |
| 5 | Order ORD-100124: customer charged a different amount from the order total | USD 45.00 | Refund (or collect) the difference |
| 6 | Order ORD-100242: order marked as paid, but no money was collected | GBP 79.00 | Stop counting it as revenue and ask the customer to pay |
| 7 | Order ORD-100267: order marked as paid, but no money was collected | USD 149.00 | Stop counting it as revenue and ask the customer to pay |

Then work through the other 10 items below, in order.

## Money involved, by currency

Each column is in its own currency.

|  | EUR | GBP | JPY | USD |
|---|---:|---:|---:|---:|
| Owed back to customers | 59.50 | 59.50 | - | 45.00 |
| Sold but never collected | - | 79.00 | - | 149.00 |
| Payouts that never reached the bank | - | - | - | 685.60 |
| Taken back in customer disputes | 364.00 | - | - | - |
| Fees to claim back from the processor | 10.00 | - | - | - |
| Money we cannot yet explain | - | 571.23 | - | - |
| **Cash at risk** | **433.50** | **709.73** | **0** | **879.60** |
| Records to correct (the cash itself is right) | 423.00 | 85.00 | - | - |
| **Total** | **856.50** | **794.73** | **0** | **879.60** |

Order ORD-100152 counts in both EUR and GBP: customer charged in a different currency from the order.

## Every discrepancy

Grouped by kind, most urgent first. Each item lists its evidence and the IDs to look up. The finding ID is the same in report.json.

### 1. Customer disputed a payment (chargeback)

Priority: high. 1 item, EUR 364.00.

**What to do:** Send evidence to the processor before the response deadline. The amount and the dispute fee have already been taken; mark the order as disputed.

**Order ORD-100241**: EUR 364.00

- Dispute dp_Hqk9peWbXVq0cvNHET5BU3Ye on charge ch_SQhrrzq0DkW151283bmm9rTh opened 3 Apr 2026 09:41 UTC: reason 'fraudulent', status 'needs_response'.
- The processor took back EUR 349.00 plus a EUR 15.00 dispute fee.
- The order still says 'paid' in the books.
- IDs to look up: `ORD-100241`, `pi_VGAFuaTCTHsqcbmqmBBt00tE`, `dp_Hqk9peWbXVq0cvNHET5BU3Ye`, `ch_SQhrrzq0DkW151283bmm9rTh`
- Finding ID: `dispute_opened:ORD-100241`

### 2. Expected payout never reached the bank

Priority: high. 1 item, USD 685.60.

**What to do:** Ask the processor for this payout's status and trace number: it may have failed, been held, or gone to another account.

**USD payout for 2 Apr 2026**: USD 685.60

- Expected USD 685.60 on 4 Apr 2026 for USD activity on 2 Apr 2026 (UTC): 3 charges for USD 707.00, minus USD 21.40 in fees.
- The bank statement has no USD line dated 4 Apr 2026.
- IDs to look up: `ch_gtoKUUud02V576VjRT15oBgw`, `ch_2G58K4Fb9liokU529dx0zajw`, `ch_4KP4pAXlE24EJDnBmaoallal`
- Finding ID: `payout_missing:USD:2026-04-02`

### 3. Customer charged twice for one order

Priority: high. 1 item, EUR 59.50.

**What to do:** Refund the extra charge. Ask engineering to block double payment at checkout.

**Order ORD-100309**: EUR 59.50

- The order expects one payment of EUR 59.50; the processor took 2.
- Charge ch_8SLJQvXJ3qp4RDki715KWx7J for EUR 59.50 succeeded at 2 Apr 2026 13:47 UTC. Payment intent pi_ztcCnuPx08cLuP1eNjGYK6nz.
- Charge ch_MVYpR2AG17L6Jpnb37b0zBHV for EUR 59.50 succeeded at 2 Apr 2026 13:48 UTC. Payment intent pi_Wpn7Jpjc4S91ETTGrRJw7oMe.
- The order's own payment reference is pi_ztcCnuPx08cLuP1eNjGYK6nz, so the extra charge is ch_MVYpR2AG17L6Jpnb37b0zBHV.
- IDs to look up: `ORD-100309`, `pi_ztcCnuPx08cLuP1eNjGYK6nz`, `ch_MVYpR2AG17L6Jpnb37b0zBHV`, `pi_Wpn7Jpjc4S91ETTGrRJw7oMe`
- Finding ID: `duplicate_charge:ORD-100309`

### 4. Customer charged for a cancelled order

Priority: high. 1 item, GBP 59.50.

**What to do:** Refund the customer, unless the booking was delivered after all, in which case reinstate the order. Ask engineering why cancelling did not refund the payment.

**Order ORD-100008**: GBP 59.50

- The order is 'cancelled' (last updated 23 Mar 2026 09:19 UTC).
- Charge ch_G0aetpUgU0DYsdXxsFdxX4ZN for GBP 59.50 succeeded at 23 Mar 2026 09:03 UTC.
- The processor shows no refund.
- IDs to look up: `ORD-100008`, `pi_pzu8iJuF5pRs57l06ZRwYhWf`, `ch_G0aetpUgU0DYsdXxsFdxX4ZN`
- Finding ID: `payment_on_cancelled_order:ORD-100008`

### 5. Customer charged a different amount from the order total

Priority: high. 1 item, USD 45.00.

**What to do:** Refund the difference (or collect it, if the customer paid too little) and correct the order. Ask engineering how the charge amount was calculated.

**Order ORD-100124**: USD 45.00

- The order is for USD 249.00.
- Charge ch_28x2rNN5ReWg3Mw0GeByBaZG for USD 294.00 succeeded at 27 Mar 2026 06:30 UTC.
- The customer was overcharged by USD 45.00.
- IDs to look up: `ORD-100124`, `pi_y87aUiJ0iDcCRK198nSmGLER`, `ch_28x2rNN5ReWg3Mw0GeByBaZG`
- Finding ID: `amount_mismatch:ORD-100124`

### 6. Order marked as paid, but no money was collected

Priority: high. 2 items, GBP 79.00 and USD 149.00.

**What to do:** Do not count this as revenue. Ask the customer to pay or cancel the booking. Ask engineering why the order was marked paid.

**Order ORD-100242**: GBP 79.00

- The only payment attempt, charge ch_NVHSkQ61aaXcJlSe3kEj1Dfc, failed at 30 Mar 2026 18:42 UTC (card_declined).
- The order was marked 'paid' at 30 Mar 2026 18:42 UTC.
- The GBP payout for 30 Mar 2026 matches the bank to the cent (TRF1080737748) without this order, so no money arrived for it.
- IDs to look up: `ORD-100242`, `pi_yfSsDkJljHxpmSy2pi4AnXoH`, `ch_NVHSkQ61aaXcJlSe3kEj1Dfc`
- Finding ID: `paid_without_payment:ORD-100242`

**Order ORD-100267**: USD 149.00

- No payment event was received for payment reference pi_MUK5RFzBCEDiPUqQ1T1LdDkW.
- The order was marked 'paid' at 31 Mar 2026 21:55 UTC.
- The USD payout for 31 Mar 2026 matches the bank to the cent (TRF1113354487) without this order, so no money arrived for it.
- IDs to look up: `ORD-100267`, `pi_MUK5RFzBCEDiPUqQ1T1LdDkW`
- Finding ID: `paid_without_payment:ORD-100267`

### 7. Customer paid, but the order still says pending

Priority: medium. 1 item, EUR 79.00.

**What to do:** Mark the order as paid and make sure the customer has their booking. Ask engineering why the payment did not update the order.

**Order ORD-100339**: EUR 79.00

- The order is 'pending' (last updated 3 Apr 2026 14:49 UTC).
- Charge ch_Tymhgxwd7R0h2aD7Y9xPfLCL for EUR 79.00 succeeded at 3 Apr 2026 14:49 UTC.
- The processor shows no refund.
- IDs to look up: `ORD-100339`, `pi_RGsdQKdMrBehTe74jYgvzAzZ`, `ch_Tymhgxwd7R0h2aD7Y9xPfLCL`
- Finding ID: `payment_on_pending_order:ORD-100339`

### 8. Customer charged in a different currency from the order

Priority: medium. 1 item, GBP 85.00.

**What to do:** Record the payment in the currency actually received and agree with the customer whether the price stands. Ask engineering to fix the checkout currency.

**Order ORD-100152**: GBP 85.00

- The order is for GBP 85.00.
- Charge ch_GGoqRtC6ly3YNsRcjCwoCAVW for EUR 85.00 succeeded at 28 Mar 2026 01:01 UTC.
- Same figure, different currency: the checkout used the wrong currency.
- IDs to look up: `ORD-100152`, `pi_tx299RdU00rxjGRWTT1fjtpF`, `ch_GGoqRtC6ly3YNsRcjCwoCAVW`
- Finding ID: `currency_mismatch:ORD-100152`

### 9. Refund made, but not recorded in the books

Priority: medium. 2 items, EUR 109.00.

**What to do:** Record the refund against the order: revenue is overstated by this amount. Ask engineering why the refund did not update the order.

**Order ORD-100102**: EUR 40.00

- Refund re_hQqBYPdB4xaahm7sV6CgFhNz for EUR 40.00 at 27 Mar 2026 15:24 UTC.
- The books show 'paid' with EUR 0.00 refunded (last updated 26 Mar 2026 13:12 UTC).
- IDs to look up: `ORD-100102`, `pi_Wqq1SwdpJujKppRva1s7cdTL`, `re_hQqBYPdB4xaahm7sV6CgFhNz`, `ch_DRiS9mTVV7N7N1pUy8jpcRmL`
- Finding ID: `refund_not_in_books:ORD-100102`

**Order ORD-100168**: EUR 69.00

- Refund re_zTCqNlrlPgHUqeWboBkW3Lfs for EUR 30.00 at 29 Mar 2026 13:24 UTC.
- Refund re_Jb6Yib4Cs5X0VLRvh470B5h1 for EUR 69.00 at 30 Mar 2026 17:04 UTC.
- The books show 'partially refunded' with EUR 30.00 refunded (last updated 29 Mar 2026 13:24 UTC).
- The order was refunded in full, so it should say 'refunded'.
- IDs to look up: `ORD-100168`, `pi_ZeVtVFZ8YpK6fGvJ19vQMnHs`, `re_zTCqNlrlPgHUqeWboBkW3Lfs`, `re_Jb6Yib4Cs5X0VLRvh470B5h1`, `ch_wu11ATvG4xqnW4LP0d6SK2QD`
- Finding ID: `refund_not_in_books:ORD-100168`

### 10. Money received that matches no order

Priority: medium. 1 item, GBP 79.00.

**What to do:** Look the charge up in the processor dashboard to find the customer. If the order is missing from our export, restore it; if not, refund the charge.

**Charge ch_FnsEGycstR8zGhqYb0x4kqij**: GBP 79.00

- Charge ch_FnsEGycstR8zGhqYb0x4kqij for GBP 79.00 succeeded at 31 Mar 2026 14:22 UTC.
- Its payment intent pi_x3cFwrQgSMnSXuArBkwWyMYu is on no order, and its order reference ORD-100512 is not in the orders export.
- IDs to look up: `ch_FnsEGycstR8zGhqYb0x4kqij`, `pi_x3cFwrQgSMnSXuArBkwWyMYu`, `ORD-100512`
- Finding ID: `unmatched_charge:ch_FnsEGycstR8zGhqYb0x4kqij`

### 11. Same bank transfer listed twice in the statement

Priority: medium. 1 item, GBP 492.23.

**What to do:** Check the live bank balance. If the money arrived once (most likely: the reference is identical), delete the duplicate line from the cash book. If it arrived twice, tell the processor.

**Bank line TRF0566107079 on 30 Mar 2026**: GBP 492.23

- Reference TRF0566107079 for GBP 492.23 appears twice on the statement for 30 Mar 2026.
- Only one GBP payout was due that day (activity on 28 Mar 2026), and the first line matches it to the cent.
- IDs to look up: `TRF0566107079`
- Finding ID: `duplicate_bank_line:TRF0566107079`

### 12. Refund made, but its notification never reached our system

Priority: low. 1 item, EUR 150.00.

**What to do:** No money is missing: the bank payout confirms the refund went out. Ask engineering to add the missing refund record and find out why the webhook was lost.

**Order ORD-100226**: EUR 150.00

- The books show 'refunded' with EUR 150.00 refunded (last updated 1 Apr 2026 10:17 UTC).
- The processor shows no refund for this order.
- The EUR payout for 1 Apr 2026 reached the bank (TRF2658282020, 3 Apr 2026) EUR 150.00 short of the processor activity we hold: exactly this refund. So the refund did go out; only its notification is missing.
- IDs to look up: `ORD-100226`, `pi_sCuhv0hs5RaA5EAK1j5k9ibj`, `ch_MSEAuwifgQ7d0CGX6EouSavU`, `TRF2658282020`
- Finding ID: `refund_event_missing:ORD-100226`

### 13. Processor fee above the contracted rate

Priority: low. 3 items, EUR 10.00.

**What to do:** Claim the difference back from the processor, quoting the charge ids.

**Charge ch_Snxc4Tp7Upzo1dpYKMeRjAmb on order ORD-100101**: EUR 1.80

- Charge ch_Snxc4Tp7Upzo1dpYKMeRjAmb for EUR 129.00 succeeded at 26 Mar 2026 13:12 UTC.
- Fee taken: EUR 3.99. The contract (1.5% + EUR 0.25) gives EUR 2.19.
- The fee taken works out at about 2.9% + EUR 0.25.
- IDs to look up: `ORD-100101`, `ch_Snxc4Tp7Upzo1dpYKMeRjAmb`, `pi_hKfF231cV7cYsjVJeiBLdZLf`
- Finding ID: `fee_above_contract:ch_Snxc4Tp7Upzo1dpYKMeRjAmb`

**Charge ch_llHVevNgFR7tlbMiSWcjDn8v on order ORD-100117**: EUR 6.98

- Charge ch_llHVevNgFR7tlbMiSWcjDn8v for EUR 499.00 succeeded at 26 Mar 2026 22:11 UTC.
- Fee taken: EUR 14.72. The contract (1.5% + EUR 0.25) gives EUR 7.74.
- The fee taken works out at about 2.9% + EUR 0.25.
- IDs to look up: `ORD-100117`, `ch_llHVevNgFR7tlbMiSWcjDn8v`, `pi_lA5zQ9EdcY0A7TDqctx5cCm1`
- Finding ID: `fee_above_contract:ch_llHVevNgFR7tlbMiSWcjDn8v`

**Charge ch_pTD1bNzyygmA5vMqRLDlABwZ on order ORD-100093**: EUR 1.22

- Charge ch_pTD1bNzyygmA5vMqRLDlABwZ for EUR 87.35 succeeded at 26 Mar 2026 09:38 UTC.
- Fee taken: EUR 2.78. The contract (1.5% + EUR 0.25) gives EUR 1.56.
- The fee taken works out at about 2.9% + EUR 0.25.
- IDs to look up: `ORD-100093`, `ch_pTD1bNzyygmA5vMqRLDlABwZ`, `pi_E0cBZbVj7NRMw4tMDQDzD8n9`
- Finding ID: `fee_above_contract:ch_pTD1bNzyygmA5vMqRLDlABwZ`

## Checked and fine

These look wrong at first sight but are correct. Nothing needs doing.

- **Repeated and late notifications.** The processor sometimes sends a notification twice, or after a later one. Each was counted once, in the processor's own time order.
- **Retried payments.** 7 orders had a declined card followed by a successful retry. Each customer was charged once.
- **Order numbers written differently.** In 5 processor notifications, the order number is in lower case or has a trailing space. Each still matches its order.
- **Payments just before midnight UTC.** 8 payments happened between 23:00 and midnight UTC, which is already the next day in Dublin. The processor counts each one in that UTC day's payout, and so does this report.
- **Fees of exactly half a cent.** For 243 payments the contracted fee comes to exactly half a cent. The processor rounds these up, and so does this report: the processor's fee matches in 241 of 243. The others are listed above as fee differences.
- **Same amount on different days.** The bank received USD 241.48 for activity on 24 Mar 2026 and 29 Mar 2026. These are separate payouts that happen to be equal, not a duplicate.
- **Refunds in several parts.** 1 order received a refund in more than one part. Every part counts, and together they match the refund in the books.
- **Weekend payouts.** Payouts reach the bank 2 calendar days after the activity, weekends included. 14 payouts landed on a Saturday or Sunday and matched.
- **Orders that took no money.** No payment was taken for 8 cancelled orders, 24 failed orders and 11 pending orders, as expected.
- **JPY.** Every JPY order, payment and payout reconciles. Nothing to do.

## How this was checked

1. Every order was compared with what the processor did for it: payments, refunds and disputes. Processor activity is linked to an order by its payment reference, or by the order number when the reference is missing.
2. Every processor payment, refund and dispute was traced back to an order.
3. Every processor fee was checked against the contract (1.5% + EUR 0.25 in EUR, 1.5% + GBP 0.20 in GBP, 2.9% + USD 0.30 in USD and 3.6% in JPY), rounded to the cent with half a cent rounding up.
4. Each payout was rebuilt for its currency and UTC day: payments, minus the fees actually taken, minus refunds, minus disputes and their fees. It should reach the bank 2 calendar days later, and was compared with the bank statement to the cent.
5. Amounts are counted in whole cents (whole yen for JPY), so nothing is lost to rounding along the way.
6. Order times in the export are Europe/Dublin local time and were converted to UTC. Processor times are already UTC.

## Appendix: every daily payout

The activity day is the UTC day of the processor activity a payout covers; the bank date is when it should arrive.

| Currency | Activity day | Bank date | Expected | Received | Bank reference | Result |
|---|---|---|---:|---:|---|---|
| EUR | 23 Mar 2026 | 25 Mar 2026 | 3,118.65 | 3,118.65 | TRF3263885049 | Matched |
| EUR | 24 Mar 2026 | 26 Mar 2026 | 2,407.65 | 2,407.65 | TRF0973591393 | Matched |
| EUR | 25 Mar 2026 | 27 Mar 2026 | 1,280.63 | 1,280.63 | TRF1900925531 | Matched |
| EUR | 26 Mar 2026 | 28 Mar 2026 | 2,250.42 | 2,250.42 | TRF0777009558 | Matched |
| EUR | 27 Mar 2026 | 29 Mar 2026 | 890.02 | 890.02 | TRF4913538121 | Matched |
| EUR | 28 Mar 2026 | 30 Mar 2026 | 3,257.51 | 3,257.51 | TRF8514512443 | Matched |
| EUR | 29 Mar 2026 | 31 Mar 2026 | 1,253.78 | 1,253.78 | TRF8340544031 | Matched |
| EUR | 30 Mar 2026 | 1 Apr 2026 | 1,691.75 | 1,691.75 | TRF7916319496 | Matched |
| EUR | 31 Mar 2026 | 2 Apr 2026 | 2,660.97 | 2,660.97 | TRF2841530961 | Matched |
| EUR | 1 Apr 2026 | 3 Apr 2026 | 1,555.85 | 1,405.85 | TRF2658282020 | Short by 150.00, explained by Order ORD-100226 |
| EUR | 2 Apr 2026 | 4 Apr 2026 | 2,253.77 | 2,253.77 | TRF1696970463 | Matched |
| EUR | 3 Apr 2026 | 5 Apr 2026 | 1,235.78 | 1,235.78 | TRF8931351347 | Matched |
| EUR | 4 Apr 2026 | 6 Apr 2026 | 2,282.92 | 2,282.92 | TRF7929633597 | Matched |
| EUR | 5 Apr 2026 | 7 Apr 2026 | 1,125.58 | 1,125.58 | TRF9557633718 | Matched |
| GBP | 23 Mar 2026 | 25 Mar 2026 | 973.67 | 973.67 | TRF6901812130 | Matched |
| GBP | 24 Mar 2026 | 26 Mar 2026 | 1,118.92 | 1,118.92 | TRF4418977120 | Matched |
| GBP | 25 Mar 2026 | 27 Mar 2026 | 864.01 | 864.01 | TRF2858029010 | Matched |
| GBP | 26 Mar 2026 | 28 Mar 2026 | 1,166.51 | 1,166.51 | TRF9465166481 | Matched |
| GBP | 27 Mar 2026 | 29 Mar 2026 | 1,977.89 | 1,977.89 | TRF5294224093 | Matched |
| GBP | 28 Mar 2026 | 30 Mar 2026 | 492.23 | 492.23 | TRF0566107079 | Matched, but listed twice on the statement |
| GBP | 29 Mar 2026 | 31 Mar 2026 | 1,265.95 | 1,265.95 | TRF6182673497 | Matched |
| GBP | 30 Mar 2026 | 1 Apr 2026 | 458.91 | 458.91 | TRF1080737748 | Matched |
| GBP | 31 Mar 2026 | 2 Apr 2026 | 517.29 | 517.29 | TRF3240520971 | Matched |
| GBP | 1 Apr 2026 | 3 Apr 2026 | 634.61 | 634.61 | TRF8290778645 | Matched |
| GBP | 2 Apr 2026 | 4 Apr 2026 | 771.70 | 771.70 | TRF5753106104 | Matched |
| GBP | 3 Apr 2026 | 5 Apr 2026 | 1,623.20 | 1,623.20 | TRF0302130292 | Matched |
| GBP | 4 Apr 2026 | 6 Apr 2026 | 760.30 | 760.30 | TRF8810222966 | Matched |
| GBP | 5 Apr 2026 | 7 Apr 2026 | 1,627.99 | 1,627.99 | TRF8195182715 | Matched |
| JPY | 24 Mar 2026 | 26 Mar 2026 | 2,892 | 2,892 | TRF9252370123 | Matched |
| JPY | 25 Mar 2026 | 27 Mar 2026 | 19,280 | 19,280 | TRF0019294186 | Matched |
| JPY | 26 Mar 2026 | 28 Mar 2026 | 38,367 | 38,367 | TRF5336212455 | Matched |
| JPY | 27 Mar 2026 | 29 Mar 2026 | 23,714 | 23,714 | TRF1284041806 | Matched |
| JPY | 29 Mar 2026 | 31 Mar 2026 | 14,267 | 14,267 | TRF0489314364 | Matched |
| JPY | 30 Mar 2026 | 1 Apr 2026 | 9,447 | 9,447 | TRF4943849681 | Matched |
| JPY | 2 Apr 2026 | 4 Apr 2026 | 31,619 | 31,619 | TRF1624915934 | Matched |
| JPY | 4 Apr 2026 | 6 Apr 2026 | 43,187 | 43,187 | TRF9577229226 | Matched |
| USD | 23 Mar 2026 | 25 Mar 2026 | 811.04 | 811.04 | TRF1507711882 | Matched |
| USD | 24 Mar 2026 | 26 Mar 2026 | 241.48 | 241.48 | TRF5094319690 | Matched |
| USD | 25 Mar 2026 | 27 Mar 2026 | 345.15 | 345.15 | TRF8351464107 | Matched |
| USD | 26 Mar 2026 | 28 Mar 2026 | 446.13 | 446.13 | TRF0611749031 | Matched |
| USD | 27 Mar 2026 | 29 Mar 2026 | 1,552.77 | 1,552.77 | TRF3013736913 | Matched |
| USD | 28 Mar 2026 | 30 Mar 2026 | 1,208.67 | 1,208.67 | TRF7858824583 | Matched |
| USD | 29 Mar 2026 | 31 Mar 2026 | 241.48 | 241.48 | TRF7074505876 | Matched |
| USD | 30 Mar 2026 | 1 Apr 2026 | 269.34 | 269.34 | TRF1745826265 | Matched |
| USD | 31 Mar 2026 | 2 Apr 2026 | 482.96 | 482.96 | TRF1113354487 | Matched |
| USD | 1 Apr 2026 | 3 Apr 2026 | 993.78 | 993.78 | TRF7197203343 | Matched |
| USD | 2 Apr 2026 | 4 Apr 2026 | 685.60 | - | - | **Missing** |
| USD | 3 Apr 2026 | 5 Apr 2026 | 306.12 | 306.12 | TRF2595321286 | Matched |
| USD | 4 Apr 2026 | 6 Apr 2026 | 337.31 | 337.31 | TRF1322035078 | Matched |
| USD | 5 Apr 2026 | 7 Apr 2026 | 1,619.85 | 1,619.85 | TRF7352454322 | Matched |
