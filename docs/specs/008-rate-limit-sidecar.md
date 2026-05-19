# 008 — Rate-Limit Sidecar

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L287-L344]
- Depends on: 003 (Envoy proxy fleet), 004 (AMI build pipeline — sidecar baked/downloaded onto image), 002 (control plane — supplies dynamic filter/descriptor config), 012 (local dev environment)
- Local-only: yes

## Summary

Rate limiting is named as an edge concern handled at the proxy and, like authorization, contributed by *another team* — not the speaker. The transcript gives **no** algorithm, storage, quota, or descriptor detail. As with spec 007, what this repo owns and specifies precisely is the **Envoy contract**. We define two faithful paths: (1) Envoy's **native `local_ratelimit` HTTP filter** (token bucket, in-proxy, no sidecar) as the default, and (2) an optional standalone **global rate limit service (RLS)** implementing `envoy.service.ratelimit.v3.RateLimitService` — which is the actual "sidecar" form the transcript's wording implies. Everything about limits, descriptors, and storage is `(synthesis)`.

## Transcript Evidence

> authorization was done by another team and rate limiting was done by another team and so they were able to to contribute these sidecars
>
> [transcript L337-L340]

> there's all kinds of stuff that needs to happen like authentication for example or authorization or uh ddos protection or rate limiting or access logs all this kind of stuff needs to happen and it's just turns out that we can deal with them here instead of on a bazillion bazillion back-end services
>
> [transcript L308-L312]

> we need to use a sidecar model where Envoy is talking out the side and then these are their own services running locally on the on the proxy so these would be like containers essentially
>
> [transcript L332-L335]

> and they too can actually receive configuration which is dynamic over the wire locally
>
> [transcript L342-L343]

Note the contrast the speaker draws: some concerns (access logs) are done "inside the proxy natively" [transcript L323-L331], others need the sidecar model [transcript L332-L335]. Rate limiting is named but not placed on either side — both the native filter and the RLS sidecar are defensible recreations and both are specified here. All internals below are synthesis or open questions per CLAUDE.md.

## Goals

- Specify the exact Envoy rate-limiting contract(s): native `local_ratelimit` filter and the global `RateLimitService` gRPC API, faithful to rate limiting as an edge concern handled at the proxy [transcript L308-L312].
- Default to the native local filter (simplest faithful recreation, no extra process); offer a standalone RLS sidecar as the "another team contributed a sidecar" path [transcript L337-L340].
- Accept dynamic local config for limits/descriptors [transcript L342-L343] (synthesis stand-in).
- Return `429` after N requests with **no cloud credentials** on the default path.

## Non-Goals

- Do not claim the transcript describes rate-limit algorithms, descriptors, quotas, storage, or ownership beyond "another team ... a sidecar" [transcript L337-L340].
- Do not implement DDoS protection — the transcript assigns that to CloudFront, not this sidecar [transcript L318-L320].
- Do not implement authentication (006) or authorization (007).
- No production capacity/SLA claims.

## Architecture

Two specified paths, default first.

**Path A — native `local_ratelimit` (default).** Envoy enforces a token bucket entirely in-proxy; no sidecar process. Faithful to the transcript's "done natively inside the proxy" pattern for some concerns [transcript L323-L331].

```mermaid
sequenceDiagram
    participant C as Customer
    participant E as Envoy proxy (spec 003) + local_ratelimit
    participant B as Backend
    C->>E: HTTP request
    alt token available
        E->>B: forward
        B-->>E: response
        E-->>C: 200
    else bucket empty
        E-->>C: 429 Too Many Requests (x-envoy-ratelimited)
    end
```

**Path B — global RLS sidecar (optional).** Envoy's global rate limit filter calls a local rate-limit service over gRPC; this is the literal "sidecar contributed by another team" shape [transcript L332-L340].

```mermaid
sequenceDiagram
    participant C as Customer
    participant E as Envoy proxy (spec 003) + ratelimit filter
    participant R as RLS sidecar (this spec, optional)
    participant B as Backend
    C->>E: HTTP request
    E->>R: ShouldRateLimit(RateLimitRequest{domain, descriptors})
    alt under limit
        R-->>E: RateLimitResponse OK
        E->>B: forward
        B-->>E: response
        E-->>C: 200
    else over limit
        R-->>E: RateLimitResponse OVER_LIMIT
        E-->>C: 429 Too Many Requests
    end
```

## Public Interface

**Path A — `local_ratelimit` filter** (delivered dynamically by control plane, spec 002):

```yaml
http_filters:
  - name: envoy.filters.http.local_ratelimit
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.local_ratelimit.v3.LocalRateLimit
      stat_prefix: edge_local_rl
      token_bucket:
        max_tokens: 100
        tokens_per_fill: 100
        fill_interval: 1s
      filter_enabled:  { default_value: { numerator: 100, denominator: HUNDRED } }
      filter_enforced: { default_value: { numerator: 100, denominator: HUNDRED } }
      response_headers_to_add:
        - append_action: OVERWRITE_IF_EXISTS_OR_ADD
          header: { key: x-local-rate-limited, value: "true" }
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
```

Over-limit → `429`, `x-envoy-ratelimited` header. Per-descriptor buckets via the filter's `descriptors` list matched against route rate-limit actions.

**Path B — global rate limit service:**

- Filter type URL: `type.googleapis.com/envoy.extensions.filters.http.ratelimit.v3.RateLimit` (with `domain`, `rate_limit_service.grpc_service` → RLS cluster).
- Service: `envoy.service.ratelimit.v3.RateLimitService`
- Method: `rpc ShouldRateLimit(RateLimitRequest) returns (RateLimitResponse)`
- `RateLimitRequest{ domain, descriptors[] }`; `RateLimitResponse{ overall_code: OK|OVER_LIMIT, statuses[] }`.
- Over-limit → `429` (configurable via `rate_limited_status`), `x-envoy-ratelimited`.

## Data Model

Descriptor / bucket model (synthesis — transcript specifies none):

- A **descriptor** is a vector of key-value entries produced by route/virtual-host rate-limit *actions* (e.g. `remote_address`, `generic_key`, `source_cluster`, request-header value).
- Each descriptor maps to a **token bucket** (`max_tokens`, `tokens_per_fill`, `fill_interval`).
- Path A: descriptor → bucket match lives in the filter config; unmatched → default bucket.
- Path B: `RateLimitRequest.descriptors` evaluated by the RLS against per-`(domain, descriptor)` buckets; response carries per-descriptor `code` and `current_limit`/`limit_remaining`.

Example descriptor (synthesis): `[{"key":"tenant","value":"acme"},{"key":"remote_address","value":"203.0.113.7"}]` → bucket `100 req / 1 s`.

## Configuration

Path A is pure Envoy config (no sidecar env). Path B sidecar (all synthesis; transcript only says config is dynamic and local [transcript L342-L343]):

| Var | Default | Meaning |
| --- | --- | --- |
| `RLS_LISTEN_ADDR` | `0.0.0.0:8081` | gRPC bind |
| `RLS_DOMAIN` | `edge` | rate limit domain Envoy sends |
| `RLS_CONFIG_FILE` | `/etc/rls/limits.yaml` | descriptor→bucket map (watched) |
| `RLS_BACKEND` | `memory` | `memory` or `redis` (local Redis substitute) |
| `RLS_REDIS_URL` | `redis://localhost:6379` | when `RLS_BACKEND=redis` |

Dynamic local config (synthesis): limits/descriptors hot-reloaded from watched file / SIGHUP for Path B; Path A reloaded via the control plane pushing new Envoy config — standing in for "configuration which is dynamic over the wire locally" [transcript L342-L343].

## Local Substitutes

| Production concept (named / implied) | Local substitute |
| --- | --- |
| Rate-limit sidecar by another team [transcript L337-L340] | Path A native filter (default) or Path B local RLS container (synthesis) |
| Distributed counter store (global limits) | In-memory map default; local Redis container optional (synthesis) |
| Sidecar on AMI [transcript L339-L341] | `sidecars/ratelimit/Dockerfile` + compose (spec 012) for Path B |
| Dynamic config over the wire [transcript L342-L343] | Control-plane Envoy config push (A) / watched file (B) (synthesis) |

No cloud credentials on the default path.

## Implementation Plan

**Default & justification:** Path A (`local_ratelimit`) is the default — zero extra process, deterministic, exercises the contract end-to-end, and matches the transcript's "natively inside the proxy" pattern for some concerns [transcript L323-L331]. Path B (standalone RLS) is the optional, more literal "sidecar contributed by another team" form [transcript L337-L340] and is what spec 010 (edge concerns) may promote if multi-proxy global limits are needed.

Path B layout:

```
sidecars/ratelimit/
├── Dockerfile
├── limits.yaml               # default descriptor -> bucket map
└── src/                      # language choice: Go (reference RLS ecosystem) OR Rust (reuse tonic stack)
    ├── main.<ext>            # gRPC server: envoy.service.ratelimit.v3.RateLimitService
    ├── bucket.<ext>          # token bucket; memory + optional redis backend
    └── config.<ext>          # limits.yaml load + hot reload
```

Language choice for Path B (synthesis): **Rust with `tonic` 0.14 + `tonic-prost` 0.14 + `prost` 0.13 + `envoy-types` 0.7**, to reuse the exact gRPC stack pinned in spec 006 and keep one toolchain across `sidecars/`. (The well-known reference RLS — `envoyproxy/ratelimit` — is Go-backed by Redis; cited as prior art, not a dependency.)

Phases:

1. **Path A**: add `local_ratelimit` filter via control plane; default bucket. Verify `429` after N.
2. **Path A descriptors**: route rate-limit actions + per-descriptor buckets (e.g. per remote address).
3. **Path B skeleton**: `RateLimitService::ShouldRateLimit`, in-memory token buckets, `limits.yaml`.
4. **Path B**: descriptor matching, per-`(domain,descriptor)` buckets, hot reload, optional Redis backend (local container).
5. Document A↔B parity and when to choose each (defer global multi-proxy story to spec 010).

## Testing & Acceptance Criteria

Via `docker compose up`:

- Path A default bucket `max_tokens: 5, fill_interval: 60s`: 5 rapid `curl`s → **200**; 6th within the window → **429** with `x-envoy-ratelimited`.
- Bucket refills after `fill_interval` → next request **200**.
- Per-descriptor: requests from distinct simulated remote addresses get independent buckets (one client throttled, another not).
- Path B enabled: same 5-then-429 behavior; `ShouldRateLimit` returns `OVER_LIMIT` on the 6th; killing the RLS exercises the configured `failure_mode` (below).
- `filter_enforced` numerator 0 → requests counted but never rejected (shadow mode), proving the enabled/enforced split.
- Unit: token-bucket math (capacity, refill, concurrency); `limits.yaml` parse + reload.

## Operational Concerns

**Fail behavior.** Unlike auth/authz, the safety bias here inverts. The global rate limit filter has `failure_mode_deny` (default behavior: when the RLS is unreachable, **fail open** — allow the request). **Recommendation: fail-open for Path B** (`failure_mode_deny: false`): rate limiting protects backends from overload, not from unauthorized access; an RLS outage should not turn into a self-inflicted outage by denying all traffic. Path A cannot "fail" independently (it is in-proxy); its risk is a misconfigured bucket. This is the direct analogue of the transcript's "valid, but that destroys the traffic" hazard [transcript L372-L374]: an over-tight bucket pushed via dynamic config can 429 legitimate traffic fleet-wide — mitigate with `filter_enforced` shadow rollout (count before enforce) and config validation on the control-plane side (spec 002).

Latency budget (synthesis): Path A is in-proxy (microseconds). Path B adds a synchronous gRPC hop on loopback; target p99 < 3 ms, Envoy `timeout` ceiling 100 ms, fail-open on timeout.

Sidecar down (Path B): fail-open → traffic flows unthrottled; surface via the filter's `ratelimit.*` stats and RLS liveness so the protection gap is visible.

## Dependencies

- Spec 003 (Envoy): hosts the `local_ratelimit` filter and/or the global ratelimit filter.
- Spec 002 (control plane): pushes dynamic filter/descriptor/bucket config (the "dynamic over the wire" mechanism, [transcript L342-L343]).
- Spec 004 (AMI pipeline): source-system path that placed the sidecar on the image [transcript L339-L341]; locally a Docker build (Path B only).
- Spec 012 (local dev environment): compose; provides the local Redis substitute if `RLS_BACKEND=redis`.
- Spec 010 (edge concerns): owns the cross-cutting "global vs local" decision if multi-proxy limits are pursued.
- Toolchain (Path B): Rust stable, `tonic`/`tonic-prost` 0.14, `prost` 0.13, `envoy-types` 0.7; optional `redis`.

## Open Questions

- Was the real rate-limit sidecar a global RLS, a local filter, or something custom? Transcript only says "another team ... a sidecar" [transcript L337-L340].
- What descriptors / quota dimensions did the real system limit on (tenant, IP, route, API key)? Unknown — all synthesis.
- Was rate limiting global across the ~2000 proxies (shared store) or per-proxy local? Not stated; affects A-vs-B and storage.
- Where did rate limiting sit relative to auth (006) / authz (007) in the filter chain? Not addressed.
- What was the real "dynamic over the wire locally" delivery [transcript L342-L343] for limits — control-plane push, local agent, xDS RLS config? Unknown.

## References

- Envoy global rate limit filter: https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/rate_limit_filter (verified)
- Envoy `local_ratelimit` filter (token bucket: `max_tokens`/`tokens_per_fill`/`fill_interval`): https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/local_rate_limit_filter (verified)
- Envoy rate limit service proto (`envoy.service.ratelimit.v3.RateLimitService`, `ShouldRateLimit`): https://www.envoyproxy.io/docs/envoy/latest/api-v3/service/ratelimit/v3/rls.proto
- Reference rate limit service implementation (prior art, Go + Redis): https://github.com/envoyproxy/ratelimit
- `tonic` crate (Path B gRPC server): https://crates.io/crates/tonic (0.14.x current; verified)
- `envoy-types` crate (Envoy protos for Rust): https://docs.rs/envoy-types/latest/envoy_types/ (verified)
