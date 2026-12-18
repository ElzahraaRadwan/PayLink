# ADR-001: Modular Monolith Architecture Style

## Status

Accepted

## Context

PayLink is a payment platform that requires financial correctness, reliable wallet operations, and clear separation of responsibilities across its domain modules.

The system must support a target throughput of 100 payment transactions per second while allowing different team members to develop modules independently.

We need an architecture that provides clear module boundaries without introducing unnecessary deployment and communication complexity.

## Options Considered

### Option 1: Modular Monolith

A single application organized into independent domain modules with clearly defined interfaces.

**Pros:**
- Simple deployment and maintenance.
- Fast communication between modules through in-memory method calls.
- Easier management of database transactions across payment and wallet operations.
- Lower operational complexity compared to microservices.
- Modules can be developed and tested separately.

**Cons:**
- Modules share the same deployment unit.
- Requires strict boundaries to prevent unauthorized access to another module's internal implementation.
- Scaling individual modules independently is more difficult.

### Option 2: Full Microservices Architecture

Each domain module runs as an independent service with its own deployment and communication mechanisms.

**Pros:**
- Independent deployment and scaling.
- Better isolation between services.
- Different technologies can be used for different services.

**Cons:**
- Higher deployment and operational complexity.
- Network communication introduces latency.
- Distributed transactions make wallet and payment consistency more difficult.
- Requires additional infrastructure for service discovery, monitoring, and communication.

## Decision

We chose a Modular Monolith architecture with strict module boundaries.

Each domain module is responsible for its own business logic and exposes well-defined interfaces for other modules.

Notifications and Reconciliation can evolve through asynchronous event-based communication or an equivalent service split.

## Trade-offs

We accepted the limitation of deploying core modules together in exchange for simpler operations, lower communication overhead, and easier management of financial consistency.

This architecture also provides a possible migration path toward microservices in the future if independent scaling and deployment become necessary.
