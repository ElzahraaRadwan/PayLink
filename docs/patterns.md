# Design patterns: Payment Processing + Notifications

Module owner: Sarah. These are the 4 patterns used in this module (the project needs 5 in total; the
other patterns belong to the other modules: Adapter and Factory for billers, Strategy for fees).

> **Parts marked `TODO (Sarah)`** are the AI refactoring prompt, the AI answer and your critique of it.
> The brief grades your judgement of the AI output, so those parts must come from a real exchange you did
> and understood. The "What went wrong or changed during review" parts are real events from the work on
> this module and you can use them as material for the critique.

## Where each pattern lives

| Pattern | Folder / file | Used for | Tests |
|---|---|---|---|
| State | `src/payment_processing/payment.py` | Payment life cycle of section 2.5 (FR-11) | `tests/test_payment_processing.py` (60 tests: 9 allowed transitions, 47 refused pairs, final states, history) |
| Chain of Responsibility | `src/payment_processing/fraud_rules.py` (built in `build_default_chain`, called by `payment_service.py`) | Blocked account, single limit, daily limit, velocity (FR-18, FR-19) | `tests/test_payment_processing.py` (limit, velocity and block tests, at least 14) |
| Observer | `src/payment_processing/events.py` and `src/notifications/notification_service.py` | SMS and push after a payment completes, fails or becomes Unknown (FR-22, FR-23) | `tests/test_notifications.py` (12 tests) |
| Command | `src/payment_processing/retry.py` (run by `src/payment_processing/worker.py`) | Re-query of an Unknown payment after 1, 5 and 15 minutes (FR-13) | `tests/test_payment_processing.py` (about 20 tests on timeout, re-query, callback deadline) and `tests/test_payment_worker.py` |

---

## 1. State: the payment life cycle

**Problem.** A payment has 8 states and only 9 transitions are legal (section 2.5). If every place that changes
the status checks the rules by itself, one forgotten check allows an illegal move (for example refunding a payment
that is Unknown, which the brief forbids).

**Code before (the simple version, to show the problem).**
```python
def complete(payment):
    if payment.status in ("SentToBiller", "Unknown"):
        payment.status = "Completed"
    else:
        raise ValueError("bad transition")
# the same if/else is repeated for fail, time_out, refund, reject... in every place that changes the status
```

**AI refactoring prompt:** `TODO (Sarah)`
Suggested structured prompt: *Role: senior Python developer. Context: PayLink payment life cycle, 8 states and the
9 transitions of the table below (paste section 2.5). Task: refactor this status code to the State pattern.
Constraints: any event not in the table must raise an error and leave the state unchanged; keep a history of every
change with a reason; no floating point. Output: the code and a one-paragraph explanation.*

**AI answer:** `TODO (Sarah)`

**Your critique (what was wrong, unnecessary or risky):** `TODO (Sarah)`

**Final code** (`payment.py`): each state class accepts only its own events, everything else is refused by the base class.
```python
class _SentToBiller(PaymentState):
    status = PaymentStatus.SENT_TO_BILLER

    def complete(self) -> PaymentState:  # biller confirms
        return COMPLETED

    def fail(self) -> PaymentState:  # biller refuses
        return FAILED

    def time_out(self) -> PaymentState:  # no answer within the timeout
        return UNKNOWN
```
`Payment._apply` asks the current state for the next state, so an illegal event raises `InvalidTransition` before
anything changes. The three final states (Completed, Rejected, Refunded) have no methods at all.

**Why this pattern.** The rules live in one place, new states or events do not touch the other states, and the tests
can try every (state, event) pair: 8 states x 7 events = 56 pairs, 9 allowed and 47 refused.

**What went wrong or changed during review.**
- The first version of the user story US-11 squeezed 9 transitions into 4 acceptance criteria. The tests now cover
  every pair, so nothing depends on how the story was worded.
- The class diagram shows `Payment.transitionTo(newState)`. The code uses one method per event instead
  (`funds_held`, `complete`, `fail`...), because with one generic method any state could be requested.
  `_apply` is the code version of `transitionTo`.

---

## 2. Chain of Responsibility: fraud checks

**Problem.** Before the money is held, four checks must run in order and the first failure must stop the payment with a
clear reason. In one big function, adding or reordering a rule means editing code that already works.

**Code before (the simple version, to show the problem).**
```python
def check(ctx):
    if is_blocked(ctx): return "The account is blocked"
    if ctx.amount < MIN or ctx.amount > MAX: return "Out of the single-payment limit"
    if daily_total(ctx) + ctx.amount > limit_for(ctx): return "Daily limit exceeded"
    if recent_payments(ctx) > 5: block(ctx); return "Too many payments"
    return None
```

**AI refactoring prompt:** `TODO (Sarah)`
Suggested structured prompt: *Role: senior Python developer. Context: PayLink fraud checks (blocked account, single
limit 5.00 to 10,000.00 EGP, daily limit 5,000.00 Basic / 30,000.00 Verified, more than 5 payments in 60 seconds blocks
10 minutes). Task: refactor this function to Chain of Responsibility. Constraints: each rule is its own class with
one job; the first failing rule returns a clear reason; all numbers come from a configuration object; exact decimals.*

**AI answer:** `TODO (Sarah)`

**Your critique:** `TODO (Sarah)`

**Final code** (`fraud_rules.py`):
```python
class FraudRule(ABC):
    def set_next(self, rule: "FraudRule") -> "FraudRule":
        self._next = rule
        return rule

    def check(self, ctx: FraudContext) -> FraudResult:
        result = self.evaluate(ctx)
        if not result.passed:
            return result
        return self._next.check(ctx) if self._next else PASSED

def build_default_chain() -> FraudRule:
    blocked = BlockedAccountRule()
    blocked.set_next(SinglePaymentLimitRule()).set_next(DailyLimitRule()).set_next(VelocityRule())
    return blocked
```

**Why this pattern.** Each rule is tested alone and the order is visible in one line. A new rule is a new class
and one more `set_next`.

**What went wrong or changed during review.**
- The brief lists the checks as daily limit, velocity, blocked account without saying the order. The chain starts with
  the blocked-account rule so a blocked customer is rejected at once and the velocity rule does not extend the block.
- The velocity rule counts the payment being checked as one of the payments in the window, so the **6th** payment
  inside 60 seconds is the one rejected.
- The limits are checked on the **total** (bill amount + fee). That is a decision the brief does not make; it is
  row A15 in the Ambiguities table.

---

## 3. Observer: notifications

**Problem.** A completed or failed payment must send an SMS and a push message, but a payment must never fail
because the SMS provider is down (hard case 5), and Payment Processing should not know how messages are sent.

**Code before (the simple version, to show the problem).**
```python
def complete(payment):
    wallet.commit_hold(...)
    payment.status = "Completed"
    sms.send(payment.phone, "Payment completed")   # if the provider is down, the payment breaks here
    push.send(payment.device, "Payment completed")
```

**AI refactoring prompt:** `TODO (Sarah)`
Suggested structured prompt: *Role: senior Python developer. Context: PayLink payments publish events
(completed, failed, unknown) and Notifications sends SMS and push. Task: refactor to the Observer pattern.
Constraints: a failing subscriber must never break the payment; a failed message is retried 3 times after 1, 5 and
15 minutes and then marked undelivered; message texts in one template file.*

**AI answer:** `TODO (Sarah)`

**Your critique:** `TODO (Sarah)`

**Final code** (`events.py`): the payment publishes an event and does not know who listens.
```python
class EventBus:
    def subscribe(self, event_type: Type, handler: Callable) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: object) -> None:
        for handler in list(self._handlers[type(event)]):
            try:
                handler(event)
            except Exception:  # a broken subscriber must never break a payment
                logger.exception("Subscriber failed for %s", type(event).__name__)
```
`NotificationService.register(bus)` subscribes to `PaymentCompleted`, `PaymentFailed` and `PaymentUnknown`.

**Why this pattern.** Notifications can be replaced by a message broker consumer (the architecture task) without
changing the payment code: the bus is the only thing that changes.

**What went wrong or changed during review.**
- The first version retried a failed SMS immediately and sent nothing when a payment became Unknown. That
  contradicted the team's decisions A6 (retry after 1, 5 and 15 minutes) and A7 (tell the customer it is being
  processed). Both were fixed and have tests.
- **Risk that remains:** the bus only logs a failing subscriber and moves on. With a real broker the failed message
  needs a retry or a dead-letter queue, otherwise errors are only visible in the logs.

---

## 4. Command: re-query of Unknown payments

**Problem.** When a biller does not answer, the payment becomes Unknown and must be asked again after 1, 5 and
15 minutes. The three asks must be scheduled, run later, and cancelled when an answer arrives.

**Code before (the simple version, to show the problem).**
```python
time.sleep(60);  requery(reference)
time.sleep(240); requery(reference)
time.sleep(600); requery(reference)   # blocks a thread, is lost on restart and cannot be cancelled
```

**AI refactoring prompt:** `TODO (Sarah)`
Suggested structured prompt: *Role: senior Python developer. Context: a payment in state Unknown is re-queried at
1, 5 and 15 minutes after the timeout and then waits for reconciliation. Task: model each re-query as a Command
object and write a scheduler that runs the due commands. Constraints: a confirmed or refused answer cancels the
remaining commands; an injectable clock so tests do not sleep; never refund automatically.*

**AI answer:** `TODO (Sarah)`

**Your critique:** `TODO (Sarah)`

**Final code** (`retry.py`):
```python
class Command(ABC):
    @abstractmethod
    def execute(self) -> PaymentStatus: ...


@dataclass
class QueryBillerCommand(Command):
    reference: str
    requery: Callable[[str], PaymentStatus]

    def execute(self) -> PaymentStatus:
        return self.requery(self.reference)
```
`RetryScheduler.schedule` creates the three commands with their due times, `run_due()` executes the ones whose time
has come, and `BackgroundWorker` (`worker.py`) calls `run_due()` every few seconds.

**Why this pattern.** A command is a small object that can be stored, executed later and dropped. The tests move a
fake clock forward and never sleep.

**What went wrong or changed during review.**
- The first version had no deadline for TopUpNet: a payment the biller "accepted" stayed SentToBiller forever.
  Decision A1 says no callback within 10 seconds makes it Unknown; the scheduler now keeps that deadline too.
- Nothing called `run_due()`, so the re-queries never ran by themselves. That was found while reviewing the module
  and fixed with `BackgroundWorker` (built test-first).
- **Risk that remains:** the pending commands are kept in memory and are lost if the application restarts. The real
  version should store them in the database (or use a delayed message in the broker).
- **Honest note:** this is the least necessary pattern of the four. A simple list of (time, reference) pairs would
  also work; the brief only suggests Command, and it is optional.
