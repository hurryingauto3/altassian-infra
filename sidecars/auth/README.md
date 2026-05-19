# `sidecars/auth/` — Authentication Sidecar (Rust, ext_authz)

Spec: [`docs/specs/006-auth-sidecar.md`](../../docs/specs/006-auth-sidecar.md)

Status: **Scaffolded — implementation pending.**

> the authentication and the authentication sidecar was created by me written
> of course in the Lord's language rust
>
> [transcript L335-L339]

A Rust gRPC server implementing `envoy.service.auth.v3.Authorization` (the
`Check` RPC). Envoy on the proxy host calls it via the `ext_authz` filter for
every request entering the platform. Per the spec, the default failure mode
is **fail-closed**.

## Planned layout

```
sidecars/auth/
├── Cargo.toml               # tonic + prost + envoy-types
├── build.rs                 # tonic-build wiring
├── src/
│   ├── main.rs              # gRPC server bootstrap
│   ├── service.rs           # impl envoy::service::auth::v3::Authorization
│   └── auth.rs              # token/JWT validation (local substitute)
├── tests/
└── Dockerfile
```

## Local substitutes

- The real Atlassian identity system → a shared-secret token or local JWT
  validation (synthesis).

See the spec for the full `CheckRequest`/`CheckResponse` contract and the
fail-closed rationale.
