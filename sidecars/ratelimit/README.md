# `sidecars/ratelimit/` — Rate-Limit Sidecar

Spec: [`docs/specs/008-rate-limit-sidecar.md`](../../docs/specs/008-rate-limit-sidecar.md)

Status: **Scaffolded — implementation pending.**

> rate limiting was done by another team
>
> [transcript L338-L339]

Another team owned the rate-limit sidecar, so again we own the *contract*.
The spec offers two paths:

- **Path A (default)**: Envoy's native `local_ratelimit` filter — no sidecar
  process, configured via xDS from `controlplane/` (spec 002).
- **Path B (optional)**: a standalone `envoy.service.ratelimit.v3.RateLimitService`
  implementation backed by Redis, for global (cross-proxy) limits.

Default failure mode: **fail-OPEN** (rate-limit outages must not cause
self-inflicted DoS) — this is deliberately the inverse of the auth sidecars.

## Planned layout

```
sidecars/ratelimit/
├── path-a-local/         # documentation + example xDS config (no service)
└── path-b-rls/
    ├── pyproject.toml or Cargo.toml
    ├── src/              # RLS gRPC server
    ├── descriptors/
    └── Dockerfile
```

See the spec for the descriptor model and the fail-open rationale.
