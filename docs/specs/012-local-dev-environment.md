# 012 — Local Dev Environment

Status: Draft

## Transcript Evidence

> Maybe if people are interested, I could actually go through and build some of these things from scratch on stream or just a video uploaded
>
> [transcript L443-L448]

The repository's recreation goal is grounded in the speaker's invitation to build the systems from scratch [transcript L443-L448].

## Scope

Provide a default local development environment that runs without cloud credentials and demonstrates the main request path: provision, render config, route traffic, and observe logs (synthesis).

## Non-Goals

Do not require AWS, real DNS, real certificates, or production credentials in the default path.

## Local Substitutes

Use Docker Compose for broker, worker, Redis, SQLite volume, control plane, Envoy, backend, and optional sidecars (synthesis).

## Open Questions

- Should `make demo` or `docker compose up` be the canonical first-run command?
- How much fixture data should ship by default?
