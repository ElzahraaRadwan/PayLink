# Rows to add to "Ambiguities and Decisions" in requirements.md

Same columns as your table. Numbers continue after A14.

| # | Ambiguity / Question | Source in Brief | Decision Made | Status | Related US |
|---|---|---|---|---|---|
| A15 | Do the single-payment and daily limits apply to the bill amount only, or to the total including the service fee? | Section 2.2 step 1 + Section 2.6 | The limits apply to the **total** (bill amount + fee), because that is what the wallet is charged. | Open | US-18 |
| A16 | Does the daily limit reset at midnight, or is it a rolling 24 hours? Which time zone? | Section 2.6 (Daily payment limit) | The **calendar day** (UTC for now; Cairo time can be set later). | Open | US-18 |
| A17 | Which payments count toward the daily limit? | Section 2.6 | Payments that are FundsHeld, SentToBiller, Unknown or Completed count. Rejected, Failed and Refunded do not, because the money is back. | Open | US-18 |
| A18 | For "more than 5 payments in 60 seconds", does a rejected attempt count as a payment? | Section 2.6 (Velocity rule) | **Every payment attempt counts**, including rejected ones. The 6th attempt inside 60 seconds is rejected and blocks the account. | Open | US-19 |
| A19 | The retries "after 1, 5 and 15 minutes": counted from the timeout, or one after the other? | Section 2.6 (Retries) | Counted **from the timeout**: at 1, 5 and 15 minutes after the payment became Unknown. | Open | US-13 |
