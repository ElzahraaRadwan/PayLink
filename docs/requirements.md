<<<<<<< Updated upstream
## User Stories

### US-01: Customer Registration
**Covers:** FR-1 | **Priority:** Must

As a new customer,  
I want to register for a PayLink wallet,  
so that I can start using the service with a basic verification level.

**Acceptance Criteria:**
- Given I am not yet registered  
  When I submit valid registration details  
  Then my account is created with verification level "Basic"
- Given my account has just been created  
  When I view my profile  
  Then my verification level is shown as "Basic"

---

### US-02: Upgrade to Verified
**Covers:** FR-2 | **Priority:** Should

As a customer with a Basic account,  
I want to be upgraded to Verified,  
so that I get higher limits.

**Acceptance Criteria:**
- Given my verification level is "Basic"  
  When my upgrade is completed  
  Then my verification level becomes "Verified"
- Given my verification level is "Basic"  
  When I make a payment  
  Then my daily limit is 5,000.00 EGP
- Given my verification level is "Verified"  
  When I make a payment  
  Then my daily limit is 30,000.00 EGP

---

### US-03: View Balance and Transaction History
**Covers:** FR-3 | **Priority:** Must

As a customer,  
I want to see my available balance, held balance and transaction history,  
so that I know how much I can spend and where my money went.

**Acceptance Criteria:**
- Given I am logged in  
  When I open my wallet  
  Then I see availableBalance and heldBalance in EGP with two decimals (e.g., 1,250.00 EGP)
- Given a payment is in progress with 352.50 EGP held  
  When I open my wallet  
  Then the 352.50 EGP appears in heldBalance and not in availableBalance
- Given I have past transactions  
  When I open my transaction history  
  Then I see each transaction with its details

---

### US-04: Top Up Wallet
**Covers:** FR-4 | **Priority:** Must

As a customer,  
I want to top up my wallet by simulated card or agent cash,  
so that I have funds available to pay bills.

**Acceptance Criteria:**
- Given I choose a simulated card top-up  
  When I submit 500.00 EGP and it succeeds  
  Then my availableBalance increases by 500.00 EGP
- Given I choose agent cash top-up  
  When the agent completes 500.00 EGP for me  
  Then my availableBalance increases by 500.00 EGP

---

### US-05: Ledger-Based Balances
**Covers:** FR-5 | **Priority:** Must

As the PayLink operator,  
I want every balance change recorded as a ledger entry, with balances computed from the ledger,  
so that every money movement is traceable and balances are consistent.

**Acceptance Criteria:**
- Given any operation changes a wallet balance (top-up, hold, release, charge, commission)  
  When the operation completes  
  Then a ledger entry is created for that movement
- Given a wallet has ledger entries  
  When the balances are calculated  
  Then availableBalance and heldBalance equal the sums computed from the ledger entries
- Given any balance in the system  
  When a change is needed  
  Then it is made by adding a ledger entry and never by overwriting the balance

---

### US-06: Manage Billers and Services
**Covers:** FR-6 | **Priority:** Must

As an admin,  
I want to add, edit and disable billers and services,  
so that the catalog of payable services stays accurate.

**Acceptance Criteria:**
- Given I am an admin  
  When I add a biller or service with valid details (including its required input fields and min and max amounts)  
  Then it is saved in the catalog
- Given an existing biller or service  
  When I edit its details  
  Then the changes are saved
- Given an active biller or service  
  When I disable it  
  Then customers can no longer pay it

---

### US-07: Browse Billers and Required Fields
**Covers:** FR-7 | **Priority:** Must

As a customer,  
I want to see the list of billers and the input fields each one requires,  
so that I know what information to provide.

**Acceptance Criteria:**
- Given I am logged in  
  When I open the biller list  
  Then I see the active billers and their services
- Given I select a biller  
  When its details load  
  Then I see the input fields it requires (e.g., meter number for electricity, phone number for mobile)

---

### US-08: Bill Inquiry
**Covers:** FR-8 | **Priority:** Must

As a customer,  
I want to run a bill inquiry and see the amount, fee and total before paying,  
so that I know the exact cost.

**Acceptance Criteria:**
- Given I selected a biller and entered its required fields  
  When I run an inquiry  
  Then I see the bill amount, the fee and the total
- Given an electricity bill of 350.00 EGP  
  When I run an inquiry  
  Then I see a fee of 2.50 EGP and a total of 352.50 EGP

---

### US-09: Pay a Bill
**Covers:** FR-9 | **Priority:** Must

As a customer,  
I want to pay a bill from my wallet,  
so that I can settle my utilities without leaving the app.

**Acceptance Criteria:**
- Given I completed an inquiry with a total of 352.50 EGP and my availableBalance covers it  
  When I confirm the payment  
  Then the payment is created and processed in the order of section 2.2 (checks, hold, biller call)
- Given my availableBalance is lower than the total  
  When I confirm the payment  
  Then the payment is Rejected and I am told the balance is insufficient
- Given the biller confirms the payment  
  When the payment is Completed  
  Then the held 352.50 EGP becomes a final charge and PayLink's fee income is credited

---

### US-10: Idempotent Requests
**Covers:** FR-10 | **Priority:** Must

As a customer,  
I want a repeated request with the same idempotency key to return the original result,  
so that I am never charged twice for one payment.

**Acceptance Criteria:**
- Given I submitted a payment with idempotency key K  
  When the same request with key K is sent again  
  Then the original result is returned
- Given the same request with key K is repeated  
  When the system processes it  
  Then no new payment, hold or ledger entry is created
- Given the app sent the same payment twice because the network was slow  
  When both requests arrive  
  Then there is one payment and one charge

---

### US-11: Payment Life Cycle
**Covers:** FR-11 | **Priority:** Must

As the PayLink operator,  
I want every payment to follow the life cycle in section 2.5 and no other transitions,  
so that payment states are always valid and predictable.

**Acceptance Criteria:**
- Given a payment is Initiated  
  When fraud checks pass and the wallet has enough funds  
  Then it becomes FundsHeld
- Given a payment is Initiated  
  When a fraud check fails or funds are insufficient  
  Then it becomes Rejected
- Given a payment is FundsHeld  
  When the request is sent to the biller  
  Then it becomes SentToBiller
- Given a payment is SentToBiller  
  When the biller confirms  
  Then it becomes Completed
- Given a payment is SentToBiller  
  When the biller refuses  
  Then it becomes Failed
- Given a payment is SentToBiller  
  When there is no answer within the timeout  
  Then it becomes Unknown
- Given a payment is Unknown  
  When the biller later confirms (callback, retry or settlement file)  
  Then it becomes Completed
- Given a payment is Unknown  
  When the biller later refuses, or reconciliation finds no payment  
  Then it becomes Failed
- Given a payment is Failed  
  When the hold is released to the wallet  
  Then it becomes Refunded
- Given a payment is Completed, Rejected or Refunded (final states), or any transition not listed above is attempted  
  When the transition is requested  
  Then it is rejected and the state does not change

---

### US-12: Hold and Release Funds
**Covers:** FR-12 | **Priority:** Must

As a customer,  
I want my funds held before the biller is called and released if the payment fails,  
so that my money is safe and is never lost on failed payments.

**Acceptance Criteria:**
- Given I confirm a payment of 352.50 EGP and the checks pass  
  When the system processes it  
  Then 352.50 EGP moves from availableBalance to heldBalance before the biller is called
- Given funds are held for a payment  
  When the biller refuses and the payment becomes Failed  
  Then the held 352.50 EGP is released back to availableBalance and the payment becomes Refunded
- Given a payment is Unknown  
  When the outcome is not yet confirmed  
  Then the money stays held and is not released
- Given any hold or release  
  When it occurs  
  Then a ledger entry is created
- Given a wallet whose availableBalance covers only one of two payments  
  When two payments from that wallet arrive at the same moment  
  Then one succeeds, the other is Rejected, and the balance never goes negative

---

### US-13: Timeout Handling and Retries
**Covers:** FR-13 | **Priority:** Must

As a customer,  
I want a timed-out payment to become Unknown and be re-queried,  
so that its real outcome is determined without me paying again.

**Acceptance Criteria:**
- Given a live biller does not answer within 10 seconds  
  When the timeout is reached  
  Then the payment becomes Unknown, I am told it is being processed, and the money stays held
- Given a payment is Unknown  
  When 1, 5 and 15 minutes have passed  
  Then the system re-queries the biller (up to 3 times)
- Given all 3 re-queries leave the payment unresolved  
  When the last attempt finishes  
  Then the payment waits for reconciliation
- Given a payment is Unknown  
  When no outcome is confirmed  
  Then it is never refunded automatically

---

### US-14: TopUpNet Callbacks
**Covers:** FR-14 | **Priority:** Must

As the PayLink operator,  
I want to accept asynchronous TopUpNet callbacks and ignore duplicates,  
so that payment results are applied correctly and only once.

**Acceptance Criteria:**
- Given TopUpNet replied "accepted" to a payment  
  When its callback arrives later with "success" or "failed"  
  Then the payment is updated according to the callback
- Given a callback was already processed  
  When the same callback (e.g., "success") arrives again  
  Then the payment completes only once and the duplicate is ignored and logged

---

### US-15: Multiple Biller Integrations
**Covers:** FR-15 | **Priority:** Must

As a customer,  
I want to pay bills through ElectroCo, AquaCo and TopUpNet,  
so that I can pay electricity, water and mobile bills from one wallet.

**Acceptance Criteria:**
- Given ElectroCo (REST/JSON), AquaCo (SOAP-style XML) and TopUpNet (asynchronous REST/JSON) are configured  
  When I view the biller list  
  Then all three are available
- Given each biller uses its own format, error codes and speed  
  When I pay a bill with any of them  
  Then the payment is processed in that biller's own format and the rest of the system is unaffected

---

### US-16: Fee Calculation
**Covers:** FR-16 | **Priority:** Must

As a customer,  
I want the correct service fee calculated for each service,  
so that I am charged a transparent and accurate fee.

**Acceptance Criteria:**
- Given an Electricity or Water bill of any amount  
  When the fee is calculated  
  Then the fee is 2.50 EGP
- Given a Mobile bill of 100.00 EGP  
  When the fee is calculated  
  Then the fee is 1.50 EGP (1.5% of the amount)
- Given a Mobile bill of 50.00 EGP, where 1.5% is below the minimum  
  When the fee is calculated  
  Then the fee is 1.00 EGP (the minimum)
- Given an Internet bill of up to 200.00 EGP (e.g., 200.00 EGP)  
  When the fee is calculated  
  Then the fee is 2.00 EGP
- Given an Internet bill above 200.00 EGP (e.g., 250.00 EGP)  
  When the fee is calculated  
  Then the fee is 4.00 EGP
- Given a promotion period (configurable start and end dates) for one chosen biller  
  When a payment to that biller is made inside the period  
  Then the fee is 0.00 EGP
- Given the same promotion  
  When a payment is made outside the period  
  Then the normal fee applies
- Given a promotion for one chosen biller (e.g., ElectroCo)  
  When a payment to a different biller (e.g., AquaCo) is made inside the period  
  Then the normal fee applies and not 0.00 EGP
- Given any fee rule above  
  When the fee is calculated  
  Then its values are read from configuration, not from code

---

### US-17: Agent-Assisted Payment and Commission
**Covers:** FR-17 | **Priority:** Should

As an agent,  
I want to pay a bill on behalf of a customer and earn commission,  
so that I can serve customers at my terminal and be rewarded for it.

**Acceptance Criteria:**
- Given I am an agent  
  When I submit a payment on behalf of a customer  
  Then the payment is created for that customer
- Given the payment is Completed with a service fee of 2.50 EGP  
  When commission is calculated  
  Then 1.00 EGP (40% of the fee) is credited to my wallet and recorded in the ledger

---

### US-18: Payment Limits
**Covers:** FR-18 | **Priority:** Must

As a customer,  
I want payments outside the allowed limits to be rejected with a clear reason,  
so that I understand why a payment did not go through.

**Acceptance Criteria:**
- Given a payment below 5.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the single-payment minimum
- Given a payment above 10,000.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the single-payment maximum
- Given I am a Basic customer and the payment would take my daily total above 5,000.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the daily limit
- Given I am a Verified customer and the payment would take my daily total above 30,000.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the daily limit
- Given any limit above  
  When it is checked  
  Then its value is read from configuration, not from code

---

### US-19: Rapid Payment Protection
**Covers:** FR-19 | **Priority:** Should

As the PayLink operator,  
I want an account blocked for 10 minutes after more than 5 payments in 60 seconds,  
so that suspicious rapid activity is stopped.

**Acceptance Criteria:**
- Given an account makes more than 5 payments within 60 seconds  
  When the threshold is exceeded  
  Then the account is blocked for 10 minutes
- Given an account is blocked  
  When a payment is attempted during the 10 minutes  
  Then the payment is rejected
- Given an account is blocked  
  When the 10 minutes have passed  
  Then the account is no longer blocked

---

### US-20: Payment Search for Support
**Covers:** FR-20 | **Priority:** Must

As a support employee,  
I want to search a payment by reference and see its full history,  
so that I can investigate and resolve customer issues.

**Acceptance Criteria:**
- Given a payment exists with reference R  
  When I search for R  
  Then the payment is returned
- Given I open the payment  
  When its details load  
  Then I see its full history, including every state change
=======
## User Stories

### US-01: Customer Registration
**Covers:** FR-1 | **Priority:** Must

As a new customer,  
I want to register for a PayLink wallet,  
so that I can start using the service with a basic verification level.

**Acceptance Criteria:**
- Given I am not yet registered  
  When I submit valid registration details  
  Then my account is created with verification level "Basic"
- Given my account has just been created  
  When I view my profile  
  Then my verification level is shown as "Basic"

---

### US-02: Upgrade to Verified
**Covers:** FR-2 | **Priority:** Should

As a customer with a Basic account,  
I want to be upgraded to Verified,  
so that I get higher limits.

**Acceptance Criteria:**
- Given my verification level is "Basic"  
  When my upgrade is completed  
  Then my verification level becomes "Verified"
- Given my verification level is "Basic"  
  When I make a payment  
  Then my daily limit is 5,000.00 EGP
- Given my verification level is "Verified"  
  When I make a payment  
  Then my daily limit is 30,000.00 EGP

---

### US-03: View Balance and Transaction History
**Covers:** FR-3 | **Priority:** Must

As a customer,  
I want to see my available balance, held balance and transaction history,  
so that I know how much I can spend and where my money went.

**Acceptance Criteria:**
- Given I am logged in  
  When I open my wallet  
  Then I see availableBalance and heldBalance in EGP with two decimals (e.g., 1,250.00 EGP)
- Given a payment is in progress with 352.50 EGP held  
  When I open my wallet  
  Then the 352.50 EGP appears in heldBalance and not in availableBalance
- Given I have past transactions  
  When I open my transaction history  
  Then I see each transaction with its details

---

### US-04: Top Up Wallet
**Covers:** FR-4 | **Priority:** Must

As a customer,  
I want to top up my wallet by simulated card or agent cash,  
so that I have funds available to pay bills.

**Acceptance Criteria:**
- Given I choose a simulated card top-up  
  When I submit 500.00 EGP and it succeeds  
  Then my availableBalance increases by 500.00 EGP
- Given I choose agent cash top-up  
  When the agent completes 500.00 EGP for me  
  Then my availableBalance increases by 500.00 EGP

---

### US-05: Ledger-Based Balances
**Covers:** FR-5 | **Priority:** Must

As the PayLink operator,  
I want every balance change recorded as a ledger entry, with balances computed from the ledger,  
so that every money movement is traceable and balances are consistent.

**Acceptance Criteria:**
- Given any operation changes a wallet balance (top-up, hold, release, charge, commission)  
  When the operation completes  
  Then a ledger entry is created for that movement
- Given a wallet has ledger entries  
  When the balances are calculated  
  Then availableBalance and heldBalance equal the sums computed from the ledger entries
- Given any balance in the system  
  When a change is needed  
  Then it is made by adding a ledger entry and never by overwriting the balance

---

### US-06: Manage Billers and Services
**Covers:** FR-6 | **Priority:** Must

As an admin,  
I want to add, edit and disable billers and services,  
so that the catalog of payable services stays accurate.

**Acceptance Criteria:**
- Given I am an admin  
  When I add a biller or service with valid details (including its required input fields and min and max amounts)  
  Then it is saved in the catalog
- Given an existing biller or service  
  When I edit its details  
  Then the changes are saved
- Given an active biller or service  
  When I disable it  
  Then customers can no longer pay it

---

### US-07: Browse Billers and Required Fields
**Covers:** FR-7 | **Priority:** Must

As a customer,  
I want to see the list of billers and the input fields each one requires,  
so that I know what information to provide.

**Acceptance Criteria:**
- Given I am logged in  
  When I open the biller list  
  Then I see the active billers and their services
- Given I select a biller  
  When its details load  
  Then I see the input fields it requires (e.g., meter number for electricity, phone number for mobile)

---

### US-08: Bill Inquiry
**Covers:** FR-8 | **Priority:** Must

As a customer,  
I want to run a bill inquiry and see the amount, fee and total before paying,  
so that I know the exact cost.

**Acceptance Criteria:**
- Given I selected a biller and entered its required fields  
  When I run an inquiry  
  Then I see the bill amount, the fee and the total
- Given an electricity bill of 350.00 EGP  
  When I run an inquiry  
  Then I see a fee of 2.50 EGP and a total of 352.50 EGP

---

### US-09: Pay a Bill
**Covers:** FR-9 | **Priority:** Must

As a customer,  
I want to pay a bill from my wallet,  
so that I can settle my utilities without leaving the app.

**Acceptance Criteria:**
- Given I completed an inquiry with a total of 352.50 EGP and my availableBalance covers it  
  When I confirm the payment  
  Then the payment is created and processed in the order of section 2.2 (checks, hold, biller call)
- Given my availableBalance is lower than the total  
  When I confirm the payment  
  Then the payment is Rejected and I am told the balance is insufficient
- Given the biller confirms the payment  
  When the payment is Completed  
  Then the held 352.50 EGP becomes a final charge and PayLink's fee income is credited

---

### US-10: Idempotent Requests
**Covers:** FR-10 | **Priority:** Must

As a customer,  
I want a repeated request with the same idempotency key to return the original result,  
so that I am never charged twice for one payment.

**Acceptance Criteria:**
- Given I submitted a payment with idempotency key K  
  When the same request with key K is sent again  
  Then the original result is returned
- Given the same request with key K is repeated  
  When the system processes it  
  Then no new payment, hold or ledger entry is created
- Given the app sent the same payment twice because the network was slow  
  When both requests arrive  
  Then there is one payment and one charge

---

### US-11: Payment Life Cycle
**Covers:** FR-11 | **Priority:** Must

As the PayLink operator,  
I want every payment to follow the life cycle in section 2.5 and no other transitions,  
so that payment states are always valid and predictable.

**Acceptance Criteria:**
- Given a payment is Initiated  
  When fraud checks pass and the wallet has enough funds  
  Then it becomes FundsHeld
- Given a payment is Initiated  
  When a fraud check fails or funds are insufficient  
  Then it becomes Rejected
- Given a payment is FundsHeld  
  When the request is sent to the biller  
  Then it becomes SentToBiller
- Given a payment is SentToBiller  
  When the biller confirms  
  Then it becomes Completed
- Given a payment is SentToBiller  
  When the biller refuses  
  Then it becomes Failed
- Given a payment is SentToBiller  
  When there is no answer within the timeout  
  Then it becomes Unknown
- Given a payment is Unknown  
  When the biller later confirms (callback, retry or settlement file)  
  Then it becomes Completed
- Given a payment is Unknown  
  When the biller later refuses, or reconciliation finds no payment  
  Then it becomes Failed
- Given a payment is Failed  
  When the hold is released to the wallet  
  Then it becomes Refunded
- Given a payment is Completed, Rejected or Refunded (final states), or any transition not listed above is attempted  
  When the transition is requested  
  Then it is rejected and the state does not change

---

### US-12: Hold and Release Funds
**Covers:** FR-12 | **Priority:** Must

As a customer,  
I want my funds held before the biller is called and released if the payment fails,  
so that my money is safe and is never lost on failed payments.

**Acceptance Criteria:**
- Given I confirm a payment of 352.50 EGP and the checks pass  
  When the system processes it  
  Then 352.50 EGP moves from availableBalance to heldBalance before the biller is called
- Given funds are held for a payment  
  When the biller refuses and the payment becomes Failed  
  Then the held 352.50 EGP is released back to availableBalance and the payment becomes Refunded
- Given a payment is Unknown  
  When the outcome is not yet confirmed  
  Then the money stays held and is not released
- Given any hold or release  
  When it occurs  
  Then a ledger entry is created
- Given a wallet whose availableBalance covers only one of two payments  
  When two payments from that wallet arrive at the same moment  
  Then one succeeds, the other is Rejected, and the balance never goes negative

---

### US-13: Timeout Handling and Retries
**Covers:** FR-13 | **Priority:** Must

As a customer,  
I want a timed-out payment to become Unknown and be re-queried,  
so that its real outcome is determined without me paying again.

**Acceptance Criteria:**
- Given a live biller does not answer within 10 seconds  
  When the timeout is reached  
  Then the payment becomes Unknown, I am told it is being processed, and the money stays held
- Given a payment is Unknown  
  When 1, 5 and 15 minutes have passed  
  Then the system re-queries the biller (up to 3 times)
- Given all 3 re-queries leave the payment unresolved  
  When the last attempt finishes  
  Then the payment waits for reconciliation
- Given a payment is Unknown  
  When no outcome is confirmed  
  Then it is never refunded automatically

---

### US-14: TopUpNet Callbacks
**Covers:** FR-14 | **Priority:** Must

As the PayLink operator,  
I want to accept asynchronous TopUpNet callbacks and ignore duplicates,  
so that payment results are applied correctly and only once.

**Acceptance Criteria:**
- Given TopUpNet replied "accepted" to a payment  
  When its callback arrives later with "success" or "failed"  
  Then the payment is updated according to the callback
- Given a callback was already processed  
  When the same callback (e.g., "success") arrives again  
  Then the payment completes only once and the duplicate is ignored and logged

---

### US-15: Multiple Biller Integrations
**Covers:** FR-15 | **Priority:** Must

As a customer,  
I want to pay bills through ElectroCo, AquaCo and TopUpNet,  
so that I can pay electricity, water and mobile bills from one wallet.

**Acceptance Criteria:**
- Given ElectroCo (REST/JSON), AquaCo (SOAP-style XML) and TopUpNet (asynchronous REST/JSON) are configured  
  When I view the biller list  
  Then all three are available
- Given each biller uses its own format, error codes and speed  
  When I pay a bill with any of them  
  Then the payment is processed in that biller's own format and the rest of the system is unaffected

---

### US-16: Fee Calculation
**Covers:** FR-16 | **Priority:** Must

As a customer,  
I want the correct service fee calculated for each service,  
so that I am charged a transparent and accurate fee.

**Acceptance Criteria:**
- Given an Electricity or Water bill of any amount  
  When the fee is calculated  
  Then the fee is 2.50 EGP
- Given a Mobile bill of 100.00 EGP  
  When the fee is calculated  
  Then the fee is 1.50 EGP (1.5% of the amount)
- Given a Mobile bill of 50.00 EGP, where 1.5% is below the minimum  
  When the fee is calculated  
  Then the fee is 1.00 EGP (the minimum)
- Given an Internet bill of up to 200.00 EGP (e.g., 200.00 EGP)  
  When the fee is calculated  
  Then the fee is 2.00 EGP
- Given an Internet bill above 200.00 EGP (e.g., 250.00 EGP)  
  When the fee is calculated  
  Then the fee is 4.00 EGP
- Given a promotion period (configurable start and end dates) for one chosen biller  
  When a payment to that biller is made inside the period  
  Then the fee is 0.00 EGP
- Given the same promotion  
  When a payment is made outside the period  
  Then the normal fee applies
- Given a promotion for one chosen biller (e.g., ElectroCo)  
  When a payment to a different biller (e.g., AquaCo) is made inside the period  
  Then the normal fee applies and not 0.00 EGP
- Given any fee rule above  
  When the fee is calculated  
  Then its values are read from configuration, not from code

---

### US-17: Agent-Assisted Payment and Commission
**Covers:** FR-17 | **Priority:** Should

As an agent,  
I want to pay a bill on behalf of a customer and earn commission,  
so that I can serve customers at my terminal and be rewarded for it.

**Acceptance Criteria:**
- Given I am an agent  
  When I submit a payment on behalf of a customer  
  Then the payment is created for that customer
- Given the payment is Completed with a service fee of 2.50 EGP  
  When commission is calculated  
  Then 1.00 EGP (40% of the fee) is credited to my wallet and recorded in the ledger

---

### US-18: Payment Limits
**Covers:** FR-18 | **Priority:** Must

As a customer,  
I want payments outside the allowed limits to be rejected with a clear reason,  
so that I understand why a payment did not go through.

**Acceptance Criteria:**
- Given a payment below 5.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the single-payment minimum
- Given a payment above 10,000.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the single-payment maximum
- Given I am a Basic customer and the payment would take my daily total above 5,000.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the daily limit
- Given I am a Verified customer and the payment would take my daily total above 30,000.00 EGP  
  When I submit it  
  Then it is rejected with a clear reason stating the daily limit
- Given any limit above  
  When it is checked  
  Then its value is read from configuration, not from code

---

### US-19: Rapid Payment Protection
**Covers:** FR-19 | **Priority:** Should

As the PayLink operator,  
I want an account blocked for 10 minutes after more than 5 payments in 60 seconds,  
so that suspicious rapid activity is stopped.

**Acceptance Criteria:**
- Given an account makes more than 5 payments within 60 seconds  
  When the threshold is exceeded  
  Then the account is blocked for 10 minutes
- Given an account is blocked  
  When a payment is attempted during the 10 minutes  
  Then the payment is rejected
- Given an account is blocked  
  When the 10 minutes have passed  
  Then the account is no longer blocked

---

### US-20: Payment Search for Support
**Covers:** FR-20 | **Priority:** Must

As a support employee,  
I want to search a payment by reference and see its full history,  
so that I can investigate and resolve customer issues.

**Acceptance Criteria:**
- Given a payment exists with reference R  
  When I search for R  
  Then the payment is returned
- Given I open the payment  
  When its details load  
  Then I see its full history, including every state change
>>>>>>> Stashed changes
