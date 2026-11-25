## Problem Summary

**PayLink** is a backend system designed to enable customers and agents to pay the bills of electricity, water, mobile and internet from a digital wallet.

--- 
## Stakeholders
* **A customer**: a person who want to pay the bill
* **Agents**: a merchant who is paying instead of peaople for payments made at the agent's terminal
* **An admin**: the person who manages the billers and services
* **A biller**: a company that issues bills and receives payments
* **A support employee**: a support team member responsible for handling customer inquiries, reviewing payment histories, auditing logs, and blocking or unblocking accounts
* **Engineering team**: the software developers of the system
---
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
- Given I attempt to pay a bill  
  When the total amount exceeds my daily limit or single-payment limit  
  Then the payment is Rejected with a clear reason (see US-18 for limits)
- Given a biller refuses the payment  
  When the failure is confirmed  
  Then the payment becomes Failed and the hold is released (see US-12 for refunds)
- Given my payment times out or becomes Unknown  
  When the system is waiting for confirmation  
  Then I am told the payment is being processed, and the money stays held (see US-13 for retries)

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
- Given I pay an AquaCo water bill  
  When the payment amount exceeds the bill amount  
  Then AquaCo rejects it with an error code, and the payment becomes Failed and the hold is released (covers Hard Case #3)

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

---

### US-21: Account Blocking and Unblocking
**Covers:** FR-21 | **Priority:** Should

As a support employee,  
I want to block and unblock customer accounts,  
so that I can prevent blocked accounts from performing payments when necessary.

**Acceptance Criteria:**
- Given I am an authorized support employee  
  When I block a customer account  
  Then the account status is updated to "Blocked"
- Given a customer account is blocked  
  When the customer attempts to perform a payment  
  Then the payment is rejected
- Given a customer account is blocked  
  When I unblock the account  
  Then the account status is updated to "Active"

---

### US-22: Payment Notifications
**Covers:** FR-22 | **Priority:** Must

As a customer,  
I want to receive SMS and push notifications when a payment is completed or fails,  
so that I can stay informed about the status of my payments.

**Acceptance Criteria:**
- Given I have completed a payment successfully  
  When the payment is processed  
  Then I receive an SMS notification and a push notification
- Given I have initiated a payment  
  When the payment fails  
  Then I receive an SMS notification and a push notification

---

### US-23: Notification Retry
**Covers:** FR-23 | **Priority:** Should

As a system administrator,  
I want failed notifications to be retried up to 3 times and marked as undelivered if all retries fail,  
so that notification delivery failures can be handled and tracked.

**Acceptance Criteria:**
- Given a notification delivery attempt has failed  
  When the system retries delivering the notification  
  Then the system retries the delivery up to 3 times
- Given a notification has failed after 3 retry attempts  
  When the system finishes the retry process  
  Then the notification status is marked as "Undelivered"

---

### US-24: Configuration Management
**Covers:** FR-24 | **Priority:** Should

As an admin,  
I want to edit fee and limit values without redeploying the system,  
so that I can adjust payment configurations when needed without interrupting the system.

**Acceptance Criteria:**
- Given I am an authorized admin  
  When I update a service fee value  
  Then the updated fee is saved and applied without redeploying the system
- Given I am an authorized admin  
  When I update a payment limit value  
  Then the updated limit is saved and applied without redeploying the system

---

### US-25: Audit Log
**Covers:** FR-25 | **Priority:** Must

As an admin,  
I want every money movement and administrative action to be recorded in an audit log,  
so that actions can be traced, reviewed, and investigated when necessary.

**Acceptance Criteria:**
- Given a money movement occurs in the system  
  When the money movement is processed  
  Then the system records it in the audit log including who performed it, when it occurred, and why it occurred
- Given I perform an administrative action  
  When the action is executed  
  Then the system records it in the audit log including who performed it, when it occurred, and why it occurred


---


## Non-Functional Requirements 


### NFR-01: Correctness
**Covers:** Correctness | **Target:** Zero double charges and zero negative balances in the concurrency and duplicate tests.

As a customer,  
I want my payments to be processed correctly without duplicate charges or negative wallet balances,  
so that I can use my wallet safely and trust the payment system.

---

### NFR-02: Performance
**Covers:** Performance | **Target:** 100 payments per second sustained for 1 minute against mock billers.

As a customer,  
I want the system to process payments efficiently at a rate of 100 payments per second,  
so that I can complete my payments without unnecessary delays even when the system is under load.

---

### NFR-03: Resilience
**Covers:** Resilience | **Target:** A biller outage does not stop payments to other billers.

As a customer,  
I want to be able to pay available billers even when another biller is unavailable,  
so that I can continue using the payment service without being affected by unrelated biller outages.

---

### NFR-04: Modifiability
**Covers:** Modifiability | **Target:** Adding a biller touches only the Biller Integration module and configuration.

As a developer,  
I want to add new billers by modifying only the Biller Integration module and configuration,  
so that I can extend the system without changing unrelated modules.

---

### NFR-05: Auditability
**Covers:** Auditability | **Target:** 100% of money movements have an audit record with who, when and why.

As an auditor,  
I want every money movement to have a complete audit record containing who performed it, when it occurred, and why it occurred,  
so that I can trace and review all money movements in the system.

---

### NFR-06: Testability
**Covers:** Testability | **Target:** At least 70% line coverage on domain logic, measured in CI.

As a developer,  
I want the domain logic to be covered by automated tests with at least 70% line coverage,  
so that I can verify the system's behavior and detect defects through automated testing.

---


## Ambiguities and Decisions

The following ambiguities were found while writing and reviewing our user stories. Each one is recorded with its source in the Brief, the decision we made, its status, and the user story it relates to.

| # | Ambiguity / Question | Source in Brief | Decision Made | Status | Related US |
|---|---|---|---|---|---|
| A1 | While TopUpNet has replied "accepted" but the callback has not arrived yet, which payment state should the payment be in? The life cycle (2.5) has no "Accepted" state. | Section 2.4 + Section 2.5 | The payment stays in **SentToBiller** until the callback arrives. If the callback does not arrive within the live-biller timeout (10 s), the payment moves to **Unknown** and follows the retry rules. | Open | US-14 |
| A2 | When an agent earns commission (40% of the service fee), which balance of the agent's wallet is credited — available or held? | Section 2.6 (Agent commission) | The commission is credited to the agent's **availableBalance** at the moment the payment becomes **Completed**, and a ledger entry is created. | Open | US-17 |
| A3 | The promotion says "the fee is 0 for one chosen biller (configurable start and end dates)". Who chooses the biller, and where is it configured? | Section 2.6 (Promotion) | The **admin** chooses the biller and the start/end dates through configuration (FR-24). The choice is stored as a biller ID plus a date range. | Open | US-16 |
| A4 | Hard Case #7 says "the nightly settlement file lists a payment PayLink has as Failed" — which FR owns this? | Section 2.7 (Hard Case #7) + FR-26 | This belongs to **FR-26 (Reconciliation)**, not to the payment stories. It is **deferred** to the reconciliation story. | Deferred | FR-26 |
| A5 | Should account blocking prevent all account activities or only payment-related operations? | FR-21 | Blocking prevents **payment operations only**; authorized support employees can still manage account status and view history. | Open | US-21 |
| A6 | The Brief says notifications are retried 3 times, but does not define the **interval** between retries, nor whether **push notifications** follow the same rule as SMS/email. | Section 2.6 (Notification retry) | Retries use **exponential backoff** (1 min, 5 min, 15 min). Push notifications follow the same 3-retry rule. | Open | US-23 |
| A7 | FR-22 says notifications are sent on completion and on failure, but the Brief does not say whether a payment in **Unknown** state triggers a notification, nor what content a failure notification should contain. | FR-22 + Section 2.5 | On Unknown, the customer gets a "being processed" notification. On failure, the notification includes the biller's reason (e.g., "AquaCo refused: amount exceeds bill"). | Open | US-22 |
| A8 | FR-24 says admins can edit fees/limits without redeploying, but the Brief does not define whether changes apply **immediately** to in-flight payments, whether config is **versioned**, or which role can edit it. | FR-24 + Section 2.6 | Changes apply immediately to **new** payments only (in-flight payments keep the quoted fee). Config is versioned with an audit trail. Only the **admin** role can edit. | Open | US-24 |
| A9 | FR-25 says every money movement and admin action is logged with "who, when, and why", but the Brief does not define the **retention period**, whether **support actions** are logged, or the **format of the "why" field**. | FR-25 + NFR-05 | Audit logs are retained indefinitely (Phase 1). Support search actions are logged. The "why" field is a free-text reason plus a reason code. | Open | US-25 |
| A10 | The correctness target mentions zero double charges and zero negative balances, but it is unclear whether these conditions should be tested individually or together under concurrent payment requests. | Section 3.3 (Correctness) | Both conditions should be verified through concurrent payment and duplicate-request tests to ensure that neither double charges nor negative balances occur. | Open | NFR-01 |
| A11 | Should the performance target of 100 payments per second be measured using real billers or simulated biller responses? | Section 3.3 (Performance) | The performance test should use mock billers to measure the system's ability to sustain 100 payments per second for one minute without depending on external services. | Open | NFR-02 |
| A12 | The resilience requirement states that a biller outage should not affect other billers, but it does not explicitly clarify how the system should isolate failures between biller integrations. | Section 3.3 (Resilience) | Biller integrations should be isolated so that the unavailability of one biller does not prevent payments from being processed through other available billers. | Open | NFR-03 |
| A13 | The initial interpretation of the modifiability target could allow changes to multiple modules when adding a new biller, rather than limiting changes to the Biller Integration module and configuration. | Section 3.3 (Modifiability) | Adding a new biller should require modifications only to the Biller Integration module and configuration, without changing unrelated modules. | Open | NFR-04 |
| A14 | The auditability target specifies that every money movement must have a record containing who, when, and why, but the initial description did not clearly distinguish the required audit information from general application logs. | Section 3.3 (Auditability) | Audit records should explicitly capture the responsible user, timestamp, and reason for every money movement, independently of ordinary application logs. | Open | NFR-05 |
