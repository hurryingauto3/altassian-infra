# `sidecars/authz/` — Authorization Sidecar

Spec: [`docs/specs/007-authz-sidecar.md`](../../docs/specs/007-authz-sidecar.md)

Status: **Scaffolded — implementation pending.**

> authorization was done by another team
>
> [transcript L338-L339]

Another team owned the authorization sidecar at Atlassian, so we own only its
*contract*: a second stage of `envoy.service.auth.v3.Authorization` chained
after the auth sidecar (`sidecars/auth/`, spec 006). The policy engine is
pluggable; the spec picks **AWS Cedar** as the justified default.

Default failure mode: **fail-closed**.

## Planned layout

```
sidecars/authz/
├── pyproject.toml or Cargo.toml   # language TBD per spec §Open Questions
├── policies/
│   └── default.cedar              # starter Cedar policy
├── src/                           # gRPC ext_authz server
├── tests/
└── Dockerfile
```

## Local substitutes

- Internal policy registry → Cedar policy files in `policies/`.

See the spec for the two-stage ext_authz chaining model and the engine
selection rationale.
