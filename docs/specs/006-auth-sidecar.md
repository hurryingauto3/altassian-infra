# 006 — Auth Sidecar (Rust, ext_authz)

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L287-L344]
- Depends on: 003 (Envoy proxy fleet — the proxy that calls this sidecar), 004 (AMI build pipeline — the sidecar is baked/downloaded onto the image), 002 (control plane — supplies the dynamic Envoy config that wires the filter), 012 (local dev environment — compose wiring)
- Local-only: yes

## Summary

The auth sidecar is the one sidecar the speaker explicitly says he wrote himself, in Rust. It is a local process co-located with each Envoy proxy that Envoy consults, per request, to decide whether a request is *authenticated* before it reaches a backend service. We recreate it as an Envoy `ext_authz` gRPC authorization server implementing the `envoy.service.auth.v3.Authorization` service (the `Check` RPC). The transcript is specific about two things only: that it was a Rust sidecar created by the speaker's team, and that it was provisioned onto the AMI and could receive dynamic local configuration. Everything about the *authentication scheme itself* (token format, identity provider, claims) is `(synthesis)` — the transcript does not describe it, so the local recreation uses a deliberately simple, swappable token check.

## Transcript Evidence

> some of them were contributed by other teams and some of them were created by me and our team the authentication and the authentication sidecar was created by me written of course in the Lord's language rust
>
> [transcript L335-L339]

> we need to use a sidecar model where Envoy is talking out the side and then these are their own services running locally on the on the proxy so these would be like containers essentially you've got this sidecar model
>
> [transcript L332-L336]

> and so they were able to to contribute these sidecars, which, by the way, were set up and were downloaded and configured onto the AMI by this provisioning, AMI provisioning flow
>
> [transcript L339-L341]

> and they too can actually receive configuration which is dynamic over the wire locally and make it even more programs so we're solving all these concerns before they hit these uh these backends
>
> [transcript L342-L344]

Authentication is named as one of the edge concerns handled at the proxy rather than on every backend [transcript L308-L317].

## Goals

- Implement an Envoy-compatible `ext_authz` gRPC server in Rust that returns allow/deny for each request (faithful to "written ... in the Lord's language rust" [transcript L335-L339]).
- Run as a local container co-located with Envoy, reachable over loopback, matching the described sidecar model [transcript L332-L336].
- Accept dynamic configuration delivered locally at runtime, matching [transcript L342-L344] (synthesis: implemented as a watched config file / SIGHUP rather than a real fleet-wide control bus).
- Provide a default `docker compose up` path that authenticates a demo token with **no cloud credentials**.

## Non-Goals

- Do not model Atlassian's real authentication scheme, identity provider, session model, or customer identity systems — the transcript describes none of this.
- Do not implement authorization (policy / who-can-do-what); that is spec 007. This sidecar answers only "is the caller authenticated".
- Do not implement rate limiting (spec 008) or DDoS protection (handled by CloudFront per [transcript L318-L320]).
- No production-grade crypto hardening claims (see `SECURITY.md`).

## Architecture

Envoy runs the `ext_authz` HTTP filter early in the HTTP filter chain. For every matching request, Envoy issues a gRPC `Check` call to the local auth sidecar over loopback before the request is routed to a cluster. The sidecar inspects request metadata (headers, method, path), validates the credential, and returns `OK` (optionally injecting identity headers upstream) or `DENIED` with an HTTP status.

```mermaid
sequenceDiagram
    participant C as Customer
    participant E as Envoy proxy (spec 003)
    participant A as Auth sidecar (Rust, this spec)
    participant B as Backend service
    C->>E: HTTP request (+ credential)
    E->>A: gRPC Check(CheckRequest) [envoy.service.auth.v3.Authorization]
    alt credential valid
        A-->>E: CheckResponse OK (OkHttpResponse, +x-auth-* headers)
        E->>B: forward request
        B-->>E: response
        E-->>C: response
    else credential invalid / missing
        A-->>E: CheckResponse DENIED (DeniedHttpResponse, 401/403)
        E-->>C: 403 Forbidden
    end
```

The filter sits before the authz filter (spec 007) and rate-limit filter (spec 008) in the chain so an unauthenticated request is rejected as early as possible — consistent with the "deal with certain concerns here before it reaches" framing [transcript L300-L317].

## Public Interface

The contract is the Envoy external authorization gRPC API. This is the load-bearing surface we own.

- Service: `envoy.service.auth.v3.Authorization`
- Method: `rpc Check(envoy.service.auth.v3.CheckRequest) returns (envoy.service.auth.v3.CheckResponse)`
- Request: `CheckRequest` → `AttributeContext` → `request.http` (method, path, host, scheme, headers, optional body).
- Response: `CheckResponse` with a `google.rpc.Status` and oneof:
  - `ok_response` (`OkHttpResponse`): allow; may set/append upstream headers (e.g. `x-auth-subject`).
  - `denied_response` (`DeniedHttpResponse`): deny; carries an HTTP `status` and body. Envoy returns `403 (Forbidden)` for unauthorized requests by default.

Envoy filter config snippet (delivered dynamically by the control plane, spec 002 — shown statically here):

```yaml
http_filters:
  - name: envoy.filters.http.ext_authz
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.ext_authz.v3.ExtAuthz
      transport_api_version: V3
      grpc_service:
        envoy_grpc:
          cluster_name: auth_sidecar
        timeout: 0.25s
      failure_mode_allow: false        # see Operational Concerns — fail-closed
      with_request_body:
        max_request_bytes: 8192
        allow_partial_message: true
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
clusters:
  - name: auth_sidecar
    type: STATIC
    typed_extension_protocol_options:
      envoy.extensions.upstreams.http.v3.HttpProtocolOptions:
        "@type": type.googleapis.com/envoy.extensions.upstreams.http.v3.HttpProtocolOptions
        explicit_http_config: { http2_protocol_options: {} }
    load_assignment:
      cluster_name: auth_sidecar
      endpoints:
        - lb_endpoints:
            - endpoint: { address: { socket_address: { address: 127.0.0.1, port_value: 9191 } } }
```

(gRPC mode is chosen over HTTP `http_service` mode: it carries typed attributes and is the mode the Rust `envoy-types` crate targets directly.)

## Data Model

`CheckRequest` fields the sidecar reads (subset; synthesis on which fields we actually use):

| Field | Source | Used for |
| --- | --- | --- |
| `attributes.request.http.method` | inbound request | optional method allow-listing |
| `attributes.request.http.path` | inbound request | path-scoped exemptions (e.g. `/healthz`) |
| `attributes.request.http.host` | inbound request | tenant hint (logging only) |
| `attributes.request.http.headers["authorization"]` | inbound request | credential extraction |
| `attributes.request.http.headers["x-request-id"]` | Envoy | correlation in logs |

`CheckResponse` the sidecar emits:

| Field | Value on allow | Value on deny |
| --- | --- | --- |
| `status.code` | `OK` (0) | `PERMISSION_DENIED` (7) |
| `ok_response.headers` | append `x-auth-subject`, `x-auth-method` | — |
| `denied_response.status` | — | `Forbidden` (403) or `Unauthorized` (401) |
| `denied_response.body` | — | short JSON error string |

Credential model (synthesis — transcript says nothing about token format): demo accepts either a static bearer token from config, or an HS256 JWT validated against a local secret, selected by config. Subject is taken from the token (`sub` claim or the configured principal).

## Configuration

Environment variables / config file (all synthesis — transcript only states config arrives dynamically and locally [transcript L342-L344]):

| Var | Default | Meaning |
| --- | --- | --- |
| `AUTH_LISTEN_ADDR` | `0.0.0.0:9191` | gRPC bind address |
| `AUTH_MODE` | `static_token` | `static_token` or `jwt_hs256` |
| `AUTH_STATIC_TOKEN` | `demo-token` | accepted bearer in static mode |
| `AUTH_JWT_SECRET` | (unset) | HS256 secret in jwt mode |
| `AUTH_EXEMPT_PATHS` | `/healthz,/livez` | always-allow path prefixes |
| `AUTH_CONFIG_FILE` | `/etc/auth-sidecar/config.toml` | watched file; reload on change/SIGHUP |

Dynamic local config (synthesis): the sidecar watches `AUTH_CONFIG_FILE` and reloads on modification or `SIGHUP`, standing in for the described "configuration which is dynamic over the wire locally" [transcript L342-L344]. A real over-the-wire local bus is an open question.

## Local Substitutes

| Production concept (described or implied) | Local substitute |
| --- | --- |
| Sidecar baked/downloaded onto AMI [transcript L339-L341] | Container built from `sidecars/auth/Dockerfile`, started by compose (spec 012) |
| Real identity provider / auth scheme | Static token or local HS256 JWT (synthesis) |
| Dynamic config over the wire locally [transcript L342-L344] | Watched local TOML file + SIGHUP (synthesis) |
| Fleet of 2000 proxies each with a sidecar | One Envoy + one auth sidecar in compose |

No cloud credentials are required on the default path.

## Implementation Plan

Crate layout:

```
sidecars/auth/
├── Cargo.toml
├── Dockerfile
├── config.toml            # default demo config
└── src/
    ├── main.rs            # tonic server bootstrap, config load, signal handling
    ├── config.rs          # TOML load + hot reload (notify + SIGHUP)
    ├── auth.rs            # credential extraction + validation (static / jwt)
    └── service.rs         # impl of Authorization::check (ext_authz)
```

Pinned toolchain (verified against current crates.io / docs.rs):

- Rust: latest stable (MSRV pinned at first impl PR; `.tool-versions` per CLAUDE.md §6).
- `tonic = "0.14"` (gRPC server; 0.14.x is current, released 2025-07-28).
- `tonic-prost = "0.14"` (prost integration; moved out of `tonic` in 0.14).
- `prost = "0.13"`.
- `envoy-types = "0.7"` (pre-generated Envoy protos incl. `ext_authz::v3`; avoids vendoring `envoyproxy/data-plane-api` + `tonic-prost-build`). If a custom build is preferred, generate from `data-plane-api` with `tonic-prost-build` instead.
- `tokio` (rt-multi-thread), `serde`/`toml`, `notify`, `jsonwebtoken`, `tracing`.

Phases:

1. **Skeleton**: `tonic` server on `AUTH_LISTEN_ADDR` implementing `Authorization::check` returning a hard-coded `OK`. Wire compose + Envoy filter. Curl through Envoy returns 200.
2. **Credential validation**: static-token mode; missing/wrong token → `DENIED` 403; exempt paths bypass.
3. **JWT mode**: HS256 validation, subject extraction, inject `x-auth-subject` on `OkHttpResponse`.
4. **Dynamic config**: TOML hot reload via `notify` + SIGHUP; structured `tracing` logs with `x-request-id`.
5. **Hardening of the contract**: timeouts, request-body size guard, graceful shutdown, metrics endpoint stub (defer full metrics to spec 009).

## Testing & Acceptance Criteria

Runnable via `docker compose up` (spec 012):

- `curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/` → **403** (no credential).
- `curl -H 'authorization: Bearer demo-token' ... http://localhost:8080/` → **200** (request reaches backend).
- `curl -H 'authorization: Bearer wrong' ...` → **403**.
- `curl http://localhost:8080/healthz` → **200** (exempt path, no credential).
- JWT mode: a valid HS256 token → **200** and backend echoes `x-auth-subject`; expired/invalid token → **403**.
- Unit tests: `auth.rs` validation matrix; `service.rs` maps validation result → correct `CheckResponse`.
- Integration test: sidecar down → Envoy behavior matches the configured failure mode (see below).

## Operational Concerns

**Fail-open vs fail-closed (critical).** `ext_authz` `failure_mode_allow` controls what Envoy does when the auth sidecar is unreachable or times out. **Recommendation: fail-closed (`failure_mode_allow: false`) for the auth sidecar.** Authentication is a security gate; failing open would let unauthenticated traffic reach backends during a sidecar outage, exactly the "accidental ... public and not very well protected" exposure the platform was built to remove [transcript L258-L262]. This is a deliberate availability-vs-safety trade: an auth-sidecar outage degrades to 403s rather than silent bypass. The transcript explicitly flags the operational hazard of bad/destructive config reaching the proxy [transcript L372-L374]; a tight `timeout` (250 ms) plus fail-closed bounds that blast radius.

Latency budget (synthesis): the `Check` call is in the synchronous request path, so target p99 < 5 ms in-process, with Envoy `timeout` 250 ms as the hard ceiling. Sidecar runs on loopback to avoid network variance.

If the sidecar is down: fail-closed → 403s; surface via Envoy `ext_authz` stats (`error`, `denied`, `failure_mode_allowed`) and sidecar liveness. Bad dynamic config (e.g. wrong JWT secret) is the local analogue of the speaker's "valid, but that destroys the traffic" concern [transcript L372-L374]: mitigate with config validation on reload and rejecting a bad reload while keeping the last-good config in memory.

## Dependencies

- Spec 003 (Envoy proxy fleet): the proxy that hosts the filter and calls this sidecar.
- Spec 004 (AMI build pipeline): the mechanism that, in the source system, downloaded/configured the sidecar onto the image [transcript L339-L341]; locally this is the Docker build.
- Spec 002 (Envoy control plane): supplies the dynamic `ext_authz` filter config to Envoy.
- Spec 012 (local dev environment): compose topology wiring Envoy ↔ auth sidecar ↔ backend.
- Toolchain: Rust stable, `tonic` 0.14, `tonic-prost` 0.14, `prost` 0.13, `envoy-types` 0.7, `tokio`.

## Open Questions

- What is the real "dynamic over the wire locally" mechanism [transcript L342-L344]? File-watch is a synthesis stand-in; was it xDS-like, a local socket, or a control-plane push? Transcript does not say.
- Did the real sidecar terminate auth itself or delegate to an external IdP? Not in transcript — left as synthesis.
- Should authenticated identity propagate to spec 007 (authz) via headers, Envoy dynamic metadata, or both?
- Filter ordering relative to rate limiting (008): authenticate-then-rate-limit vs rate-limit-then-authenticate has cost/security trade-offs not addressed in the transcript.

## References

- Envoy `ext_authz` HTTP filter: https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter (verified)
- Envoy external authz proto (`envoy.service.auth.v3.Authorization`, `CheckRequest`/`CheckResponse`): https://www.envoyproxy.io/docs/envoy/latest/api-v3/service/auth/v3/external_auth.proto
- `tonic` crate: https://crates.io/crates/tonic (0.14.x current, released 2025-07-28; verified via release notes)
- `tonic` repo / 0.14 split into `tonic-prost`: https://github.com/hyperium/tonic (verified)
- `envoy-types` crate (Envoy protos for Rust, incl. `ext_authz`): https://docs.rs/envoy-types/latest/envoy_types/ (0.7.x; verified)
- Envoy `data-plane-api` (proto source if vendoring): https://github.com/envoyproxy/data-plane-api
