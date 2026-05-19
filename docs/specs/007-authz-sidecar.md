# 007 — Authz Sidecar

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L287-L344]
- Depends on: 003 (Envoy proxy fleet), 004 (AMI build pipeline — sidecar baked/downloaded onto image), 006 (auth sidecar — provides authenticated identity consumed as policy input), 002 (control plane — supplies dynamic filter config), 012 (local dev environment)
- Local-only: yes

## Summary

The authz sidecar decides *what an already-authenticated caller is allowed to do*. The transcript is emphatic that this was **not** built by the speaker: it was contributed by another team. As a result, almost nothing about its internals is in the source. **What this repo owns and can specify precisely is the *contract*** — the same Envoy `ext_authz` external authorization gRPC API used by spec 006 — and a pluggable policy engine behind it. Everything about the policy language, rule storage, and decision semantics is `(synthesis)`; we make those choices for the local recreation and label them as ours, not the speaker's.

## Transcript Evidence

> some of them were contributed by other teams and some of them were created by me and our team the authentication and the authentication sidecar was created by me written of course in the Lord's language rust authorization was done by another team and rate limiting was done by another team
>
> [transcript L335-L339]

> we need to use a sidecar model where Envoy is talking out the side and then these are their own services running locally on the on the proxy so these would be like containers essentially
>
> [transcript L332-L335]

> there's all kinds of stuff that needs to happen like authentication for example or authorization or uh ddos protection or rate limiting or access logs all this kind of stuff needs to happen and it's just turns out that we can deal with them here instead of on a bazillion bazillion back-end services
>
> [transcript L308-L312]

> and they too can actually receive configuration which is dynamic over the wire locally
>
> [transcript L342-L343]

The transcript names authorization as a distinct edge concern and a separately-owned sidecar, and gives **no** detail on its policy model, language, or storage. Per CLAUDE.md the rest of this spec is explicitly synthesis or open questions.

## Goals

- Specify the exact Envoy `ext_authz` contract for an authorization decision, chained *after* authentication (spec 006), faithful to authorization being a distinct sidecar concern [transcript L308-L312, L335-L339].
- Define a **pluggable policy engine** abstraction so the engine can be swapped, since the real one is unknown (synthesis).
- Pick and justify a sensible default policy engine for the local recreation.
- Run locally as a container co-located with Envoy, no cloud credentials.

## Non-Goals

- Do not invent Atlassian's authorization policy semantics, roles, scopes, or tenancy model — the transcript describes none.
- Do not re-implement authentication (spec 006); this sidecar trusts the authenticated subject passed from it.
- Do not claim the speaker chose OPA, Cedar, or any engine — he did not say.
- Do not handle rate limiting (008) or DDoS (CloudFront, [transcript L318-L320]).

## Architecture

Authz is a second `ext_authz` stage in the Envoy HTTP filter chain, placed *after* the auth sidecar (spec 006). The auth sidecar establishes the subject (e.g. via injected `x-auth-subject`); the authz sidecar consumes that plus the request attributes, evaluates a policy, and returns allow/deny.

```mermaid
sequenceDiagram
    participant C as Customer
    participant E as Envoy proxy (spec 003)
    participant AU as Auth sidecar (006, Rust)
    participant AZ as Authz sidecar (this spec)
    participant PE as Policy engine (pluggable)
    participant B as Backend
    C->>E: HTTP request
    E->>AU: Check (authn)
    AU-->>E: OK + x-auth-subject
    E->>AZ: Check (authz) [envoy.service.auth.v3.Authorization]
    AZ->>PE: evaluate(principal, action, resource, context)
    PE-->>AZ: allow / deny
    alt allow
        AZ-->>E: CheckResponse OK
        E->>B: forward
        B-->>E: response
        E-->>C: response
    else deny
        AZ-->>E: CheckResponse DENIED (403)
        E-->>C: 403 Forbidden
    end
```

Two-stage ext_authz (separate authn and authz sidecars) directly mirrors the transcript's split ownership: authentication by the speaker, authorization by another team [transcript L335-L339].

## Public Interface

Identical contract to spec 006 — that reuse is intentional and is the part we actually own:

- Service: `envoy.service.auth.v3.Authorization`
- Method: `rpc Check(CheckRequest) returns (CheckResponse)`
- Allow → `CheckResponse.ok_response` (`OkHttpResponse`), may append `x-authz-decision` / obligation headers.
- Deny → `CheckResponse.denied_response` (`DeniedHttpResponse`), HTTP `403 Forbidden`.

Envoy filter config (delivered dynamically by control plane, spec 002; second ext_authz instance after the auth one from spec 006):

```yaml
http_filters:
  - name: envoy.filters.http.ext_authz          # spec 006 (authn) first
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.ext_authz.v3.ExtAuthz
      grpc_service: { envoy_grpc: { cluster_name: auth_sidecar }, timeout: 0.25s }
      failure_mode_allow: false
  - name: envoy.filters.http.ext_authz           # this spec (authz) second
    stat_prefix: authz
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.ext_authz.v3.ExtAuthz
      transport_api_version: V3
      grpc_service:
        envoy_grpc: { cluster_name: authz_sidecar }
        timeout: 0.25s
      failure_mode_allow: false                  # see Operational Concerns
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
```

(Two distinct `ext_authz` instances with separate `stat_prefix` and clusters; both gRPC mode.)

## Data Model

Policy input document the sidecar builds from `CheckRequest` (synthesis — our model, not the speaker's). PARC-shaped so it maps cleanly to either default engine:

```jsonc
{
  "principal": { "subject": "<x-auth-subject from spec 006>", "method": "<x-auth-method>" },
  "action":    { "http_method": "GET", "operation": "read" },
  "resource":  { "host": "tenant.example.com", "path": "/api/v3/projects/42" },
  "context":   {
    "headers": { "x-request-id": "..." },
    "source_ip": "203.0.113.7",
    "tenant": "tenant.example.com"
  }
}
```

Decision output → mapped to `CheckResponse`:

| Engine result | `status.code` | Response |
| --- | --- | --- |
| allow | `OK` (0) | `ok_response`, append `x-authz-decision: allow` |
| deny | `PERMISSION_DENIED` (7) | `denied_response`, 403, short JSON body |
| error/undecided | (per failure mode) | see Operational Concerns |

## Configuration

All synthesis (transcript only states config arrives dynamically and locally [transcript L342-L343]):

| Var | Default | Meaning |
| --- | --- | --- |
| `AUTHZ_LISTEN_ADDR` | `0.0.0.0:9192` | gRPC bind address |
| `AUTHZ_ENGINE` | `cedar` | `cedar`, `opa`, or `static` |
| `AUTHZ_POLICY_DIR` | `/etc/authz-sidecar/policies` | policy/PolicySet directory (watched) |
| `AUTHZ_SUBJECT_HEADER` | `x-auth-subject` | header carrying authenticated principal from spec 006 |
| `AUTHZ_DEFAULT_DECISION` | `deny` | decision when no policy matches |

Dynamic local config (synthesis): policy directory is watched; reload on change/SIGHUP, standing in for "configuration which is dynamic over the wire locally" [transcript L342-L343].

## Local Substitutes

| Production concept (described / implied) | Local substitute |
| --- | --- |
| Authz sidecar owned by another team [transcript L335-L339] | Our reimplementation behind the same `ext_authz` contract (synthesis) |
| Unknown real policy engine | Pluggable engine, Cedar default (synthesis) |
| Sidecar on AMI [transcript L339-L341] | Container via `sidecars/authz/Dockerfile` + compose (spec 012) |
| Dynamic config over the wire [transcript L342-L343] | Watched policy dir + SIGHUP (synthesis) |

No cloud credentials on the default path.

## Implementation Plan

**Default engine choice & justification (synthesis):** default to **Cedar** (`cedar-policy` crate, AWS, Apache-2.0). Rationale: (1) Cedar's principal/action/resource/context model is a direct, typed fit for the input doc above and for an HTTP edge authz decision; (2) it is an embeddable Rust library — no extra sidecar-of-a-sidecar process, keeping the in-request-path latency low; (3) it pairs naturally with a Rust implementation, consistent with the team's Rust choice for the adjacent auth sidecar [transcript L335-L339]. **OPA** (`opa-envoy-plugin`, which itself implements the Envoy ext_authz gRPC API with policy path `envoy/authz/allow`) is offered as a first-class alternative engine because it is the most common real-world Envoy authz pairing; `static` JSON allow/deny is the trivial fallback for tests. The transcript endorses none of these.

Layout:

```
sidecars/authz/
├── Cargo.toml
├── Dockerfile
├── policies/                 # default Cedar policies (.cedar) + schema
└── src/
    ├── main.rs               # tonic ext_authz server, config, signals
    ├── input.rs              # CheckRequest -> PARC input doc
    ├── engine/
    │   ├── mod.rs            # trait Engine { fn decide(&self, input) -> Decision }
    │   ├── cedar.rs          # default: cedar-policy Authorizer + PolicySet
    │   ├── opa.rs            # optional: delegate/embed OPA decision
    │   └── static_rules.rs   # JSON allow/deny for tests
    └── service.rs            # impl Authorization::check
```

Pinned toolchain (verified): Rust stable; `tonic` 0.14 + `tonic-prost` 0.14 + `prost` 0.13; `envoy-types` 0.7; `cedar-policy` (current, Apache-2.0; `Authorizer` + `PolicySet`, PARC requests — verified on docs.rs); `tokio`, `serde`, `notify`, `tracing`.

Phases:

1. Skeleton ext_authz server (reuse 006 scaffolding), `static` engine always-allow; wire as 2nd filter after 006.
2. `static_rules` engine: path/method allow-deny list; deny → 403.
3. Cedar engine: load `.cedar` PolicySet + schema, build PARC request from input doc, map `Decision::Allow/Deny`.
4. Dynamic policy reload (watch `AUTHZ_POLICY_DIR`, SIGHUP, last-good on bad reload).
5. Optional OPA engine behind the `Engine` trait; document parity.

## Testing & Acceptance Criteria

Via `docker compose up`:

- Authenticated subject lacking permission → request through Envoy returns **403** (denied at authz stage, `stat_prefix: authz`).
- Authenticated subject with a matching Cedar `permit` policy → **200**, backend sees `x-authz-decision: allow`.
- No matching policy with `AUTHZ_DEFAULT_DECISION=deny` → **403**.
- Switching `AUTHZ_ENGINE=static` with an allow-all rule set → **200** (proves pluggability).
- Unauthenticated request never reaches authz: blocked at spec 006 with **403** (chain ordering test).
- Unit: `input.rs` mapping; per-engine `decide()` truth tables.
- Reload test: edit a `.cedar` file → decision changes without restart; syntactically broken policy → reload rejected, previous decisions unaffected.

## Operational Concerns

**Fail-open vs fail-closed (critical).** **Recommendation: fail-closed (`failure_mode_allow: false`).** Authorization is an access-control gate; failing open on a sidecar outage would grant unintended access — the opposite of the platform's purpose of removing accidental public exposure [transcript L258-L262]. The trade-off: an authz-sidecar outage broadly denies (availability hit) rather than broadly permits (security incident); for an access-control component, deny-on-failure is the safer default. (Operators who deliberately accept openness for availability can flip it per-route, but the spec default is closed.)

Latency budget (synthesis): in-request-path; embedding Cedar in-process avoids an extra hop. Target p99 < 5 ms, Envoy `timeout` 250 ms ceiling.

Sidecar down → fail-closed 403s; monitor via the `authz` `stat_prefix` ext_authz stats. Bad policy reload is the direct analogue of the transcript's "valid, but that destroys the traffic" hazard [transcript L372-L374]: validate the PolicySet on load and keep last-good in memory; never hot-swap to a policy set that fails to compile.

## Dependencies

- Spec 006 (auth sidecar): supplies the authenticated principal this sidecar authorizes; must run earlier in the filter chain.
- Spec 003 (Envoy): hosts both ext_authz filters.
- Spec 004 (AMI pipeline): source-system mechanism that placed the sidecar on the image [transcript L339-L341]; locally a Docker build.
- Spec 002 (control plane): delivers the dynamic 2-stage ext_authz filter config.
- Spec 012 (local dev environment): compose wiring.
- Toolchain: Rust stable, `tonic`/`tonic-prost` 0.14, `prost` 0.13, `envoy-types` 0.7, `cedar-policy`.

## Open Questions

- What policy engine/language did the real (other-team) sidecar use? Unknown — Cedar default is our synthesis.
- Did real authorization run as its own ext_authz sidecar, or fold into the auth sidecar, or use `ext_proc`? Transcript says only "another team" [transcript L335-L339].
- How did the real sidecar receive identity from auth — header, Envoy dynamic metadata, shared token? Not stated.
- What "dynamic over the wire locally" delivery [transcript L342-L343] looked like for policy data (bundle pull à la OPA? control-plane push?) — unknown.
- Whether authz should run before or after rate limiting (008) — not addressed in transcript.

## References

- Envoy `ext_authz` HTTP filter: https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter (verified)
- Envoy external authz proto (`envoy.service.auth.v3`): https://www.envoyproxy.io/docs/envoy/latest/api-v3/service/auth/v3/external_auth.proto
- Envoy `ext_proc` (external processing, alternative integration): https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_proc_filter
- Cedar policy language (AWS, Apache-2.0): https://www.cedarpolicy.com/
- `cedar-policy` Rust crate (`Authorizer`, `PolicySet`, PARC): https://docs.rs/cedar-policy/latest/cedar_policy/ (verified)
- Open Policy Agent + Envoy (`opa-envoy-plugin`, ext_authz gRPC, `envoy/authz/allow`): https://www.openpolicyagent.org/docs/latest/envoy-introduction/ (verified)
- `envoy-types` crate: https://docs.rs/envoy-types/latest/envoy_types/ (verified)
