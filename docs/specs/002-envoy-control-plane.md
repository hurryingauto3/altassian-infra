# 002 — Envoy Control Plane

Status: Draft

## Transcript Evidence

> this is actually a i open sourced this this software and i called it sovereign
>
> [transcript L153-L157]

The control plane, called Sovereign, ran a FastAPI app and accepted templates and context as configuration [transcript L153-L160]. Templates represented Envoy resource types such as clusters, routes, and listeners [transcript L160-L166].

## Scope

Recreate a local Envoy management server that renders resource templates from dynamic context and serves Envoy-compatible discovery responses (synthesis).

The primary context source is broker-managed state; a secondary source may mimic an S3 bucket with local JSON [transcript L167-L180].

## Non-Goals

Do not attempt to be a complete Sovereign clone. The first implementation only needs enough xDS surface to drive the local Envoy demo (synthesis).

## Local Substitutes

Use Jinja templates and local files for context sources (synthesis). Polling is acceptable for the first implementation because the transcript describes polling data from various places [transcript L177-L180].

## Open Questions

- Should the first demo use REST xDS, gRPC xDS, or static bootstrap plus file-watched dynamic config?
- How much type validation should happen before rendering templates?
