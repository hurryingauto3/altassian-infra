# 009 — Observability Agent

Status: Draft

## Transcript Evidence

> let's just say uh observability agent there and that can cover that can cover logging tracing metrics
>
> [transcript L224-L229]

The AMI contents included an observability agent category covering logging, tracing, and metrics [transcript L224-L229]. The speaker later emphasizes logs and metrics as part of onboarding and debugging operational systems [transcript L361-L374].

## Scope

Define local observability expectations for the broker, worker, control plane, Envoy, backend, and sidecars (synthesis).

## Non-Goals

Do not require a hosted observability vendor.

## Local Substitutes

Use structured logs, health endpoints, and optional local metrics scraping (synthesis).

## Open Questions

- Should a local OpenTelemetry collector be included in the first Compose demo?
- Which request IDs should flow across the broker, control plane, Envoy, and backend?
