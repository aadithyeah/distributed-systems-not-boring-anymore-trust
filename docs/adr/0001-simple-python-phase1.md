# ADR 0001: Simple Python Phase 1 slice before the Java stack

**Status:** Accepted for the first implementation.

## Context

The PRD targets Java 21 + Spring Boot, React + TypeScript, PostgreSQL,
Kafka, Redis, and Docker/Azure over a 24-week roadmap. That is the right
long-term stack, but it is a lot of infrastructure before the first payment
ever flows, and Java was not available in the environment where this first
implementation was built.

## Decision

Build the PRD's Phase 1 Payment Foundation (plus minimal Chaos and Academy
slices) as a **zero-dependency Python 3 standard-library app**
(`http.server`, in-memory store, `unittest`). Module boundaries mirror the
PRD's bounded contexts so the concepts — idempotency, the UNKNOWN rule,
provider routing, fault injection, state-verified missions — are real and
tested from day one.

## Consequences

- Anyone can run it with `python3 -m app`; no installs, no Docker.
- State is in-memory and payment creation is serialised by one lock:
  correct for learning, not a production design.
- The Java/Spring implementation remains the target; this slice is the
  executable specification for its Phase 1 behaviour and tests.
