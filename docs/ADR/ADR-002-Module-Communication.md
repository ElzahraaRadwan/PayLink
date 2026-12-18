# ADR-002: Hybrid Module Communication (Ports & Event Bus)

## Status

Accepted

## Context

Core payment operations such as fraud checks, holding wallet funds, and communicating with billers must execute in a controlled order.

However, secondary operations such as sending notifications, audit logging, and reconciliation should not block or cause an already completed payment to fail.

We need a communication approach that maintains financial correctness while reducing unnecessary dependencies between modules.

## Options Considered

### Option 1: Synchronous Direct Calls for Everything

All modules communicate through direct function or method calls.

**Pros:**
- Simple and straightforward code flow.
- Easy to understand, debug, and test.
- No additional messaging infrastructure is required.

**Cons:**
- Modules become more tightly coupled.
- Slow secondary operations can increase payment response time.
- If an SMS provider becomes unavailable, payment processing may be delayed unnecessarily.

### Option 2: Hybrid Communication (Synchronous Ports + Asynchronous Event Bus)

Core operations use synchronous interfaces, while secondary operations communicate through asynchronous events.

**Pros:**
- Core financial operations remain predictable.
- Events such as `PaymentCompleted` and `PaymentFailed` decouple Notifications and Reconciliation from PaymentProcessing.
- Secondary operations can run independently without blocking the payment response.
- Supports asynchronous retries when notification delivery fails.

**Cons:**
- More complex testing because event subscribers must be tested separately.
- Requires event handling and failure management.
- Introduces eventual consistency for secondary operations.

### Option 3: HTTP Network Calls Between Modules

Modules communicate through HTTP requests using separate APIs.

**Pros:**
- Provides stronger service independence through well-defined APIs.
- Makes it easier to migrate modules into separate microservices in the future.
- Allows modules to be deployed and scaled independently.

**Cons:**
- Introduces network latency compared to direct in-memory method calls.
- Requires handling network failures, timeouts, and retries.
- Increases operational complexity and makes distributed communication harder to test and maintain.

## Decision

We chose Hybrid Communication.

Synchronous interfaces (Ports) are used for core operations such as Wallet, Fraud, and Biller calls.

An asynchronous Event Bus is used for secondary operations such as Notifications, Audit Logging, and Reconciliation.

This approach keeps critical payment operations predictable while allowing secondary modules to process events independently.

## Trade-offs

We accepted additional complexity in event handling and eventual consistency for secondary operations in exchange for better module decoupling and payment resilience.

Notifications and other event consumers can retry failed operations asynchronously without affecting the result of an already completed payment.
