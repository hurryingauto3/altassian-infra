# 010 — Edge Concerns (Cross-Cutting)

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L294-L344]
- Depends on: 003, 006, 007, 008, 009 (+ CloudFront substitute)
- Local-only: yes

## Summary

This spec is **not a deployable service**. It is the connective *map* that ties the
proxy (003) and the four concern-handling components (006 auth, 007 authz, 008
rate-limit, 009 observability/access-logs) into one picture, anchored on the speaker's
central thesis: handle cross-cutting concerns **at the proxy, once, before requests reach
the backends** rather than re-implementing them on every service [transcript L294-L317].

The deliverable is twofold:

1. The **enforcement-point matrix** — the canonical table of *which concern is handled
   where*: AWS CloudFront (DDoS, out-of-band, no local equivalent), Envoy-native (access
   logs), or a local sidecar over the Envoy side-channel (auth / authz / rate-limit)
   [transcript L318-L344].
2. The **compose wiring** that realizes that matrix locally (request path + sidecar
   attachment), plus the documented local stand-in for CloudFront.

Everything concrete here is well grounded in transcript L294-L344. Items not in the
transcript are marked `(synthesis)`.

## Transcript Evidence

The thesis — centralize concerns at the edge so a "bazillion bazillion" backends don't
each reimplement them:

> with the products that Atlassian runs there's all kinds of stuff that needs to happen
> like authentication for example or authorization or uh ddos protection or rate limiting
> or access logs all this kind of stuff needs to happen and it's just turns out that we
> can deal with them here instead of on a bazillion bazillion back-end services just
> imagine there are a bazillion bazillion of these just zillions upon zillions
>
> [transcript L309-L313]

"Before they reach" — the placement argument and its payoff:

> if we can deal with the problems here before they reach a service let's say let's give
> a square let's call it a back-end service ... if we can deal with certain concerns here
> before it reaches here we save a lot of time we save some money which is and it saves
> the customer time it's great for everyone really
>
> [transcript L300-L304]

DDoS was CloudFront's job:

> So how were some of these things implemented? Well, DDoS protection was really provided
> by uh cloud front
>
> [transcript L318-L319]

Access logs were native to Envoy via network filters:

> access logs what we can do is something like we can use these network filters yes we
> use the network filters for example in the hcm ... so that is done in fact inside the
> proxy natively fantastic
>
> [transcript L323-L331]

The harder concerns used the sidecar model over a local side-channel:

> some of these things however a little bit more complicated these things we need to use
> a sidecar model where Envoy is talking out the side and then these are their own
> services running locally on the on the proxy ... the authentication sidecar was created
> by me written of course in the Lord's language rust authorization was done by another
> team and rate limiting was done by another team
>
> [transcript L332-L339]

## Goals

- Provide a single authoritative **enforcement-point matrix** for every cross-cutting
  concern the speaker names [transcript L309-L344].
- Make the request path explicit: customer → NLB → Envoy (+ sidecars) → backend, with
  the return path, exactly as the speaker draws it [transcript L297-L307].
- Wire the matrix into the local compose stack so a request demonstrably traverses each
  enforcement point.
- Document the CloudFront DDoS boundary as explicitly out-of-band, with a documented (and
  optionally shimmed) local stand-in.

## Non-Goals

- No new runtime service ships from this spec. (Auth/authz/rate-limit/observability are
  specs 006/007/008/009; the proxy is 003.)
- No real DDoS protection locally — DDoS "was really provided by cloud front"
  [transcript L318-L319] and CloudFront cannot run locally.
- No production WAF / bot-management ruleset (synthesis — transcript names CloudFront only,
  not AWS WAF/Shield specifics).
- No invented concerns. The set is exactly: authentication, authorization, DDoS
  protection, rate limiting, access logs [transcript L309-L310].

## Architecture

Cross-cutting map. The proxy is the single chokepoint; each concern is enforced exactly
once at the labeled point, before the backend.

```mermaid
flowchart LR
  cust(["customer"])
  cf{{"AWS CloudFront\nDDoS — out-of-band\n(local: documented / optional nginx shim)"}}
  nlb["NLB (L4)"]
  subgraph host["proxy host (003)"]
    direction TB
    envoy["Envoy proxy\nHCM + network filters"]
    al["access logs\n(Envoy NATIVE)"]
    auth["auth sidecar (006)\next_authz — Rust"]
    authz["authz sidecar (007)\next_authz"]
    rl["rate-limit sidecar (008)\nrate-limit / ext_proc"]
  end
  be(["backend service\n(one of a 'bazillion')"])

  cust -->|request| cf --> nlb --> envoy
  envoy <-->|"side-channel (gRPC, local)"| auth
  envoy <-->|"side-channel (gRPC, local)"| authz
  envoy <-->|"side-channel (gRPC, local)"| rl
  envoy -.->|emit| al
  envoy -->|forward| be
  be -->|response| envoy --> nlb --> cf --> cust
```

Key properties from the transcript:

- The sidecars are "their own services running locally on the proxy" and were "downloaded
  and configured onto the AMI by this provisioning, AMI provisioning flow"
  [transcript L332-L341] — so attachment is local, per host, baked by spec 004.
- All this config is dynamic, produced by templates from validated developer JSON
  [transcript L325-L331] — so the *enablement* of each concern per service is control-plane
  (spec 002) driven, not hardcoded.

## Public Interface

This spec's "interface" is the **enforcement-point matrix** — the contract every other
spec must conform to.

| Concern         | Where handled                         | Mechanism                                  | Owning spec | Local realization                                              |
| --------------- | ------------------------------------- | ------------------------------------------ | ----------- | -------------------------------------------------------------- |
| DDoS protection | **CloudFront** (out-of-band, pre-NLB) | AWS edge / Shield Standard (transcript: CloudFront) | n/a (cloud) | **Documented out-of-band.** Optional `nginx` edge shim for conn-limit demo only — *not* DDoS |
| Access logs     | **Envoy — native**                    | HCM + `envoy.access_loggers.file` network filter | 009 (consumes), 002 (templates) | Identical: Envoy file access logger, tailed by the agent |
| Authentication  | **Sidecar** (local on proxy)          | Envoy `ext_authz` → auth sidecar (Rust)    | 006         | Local container, gRPC side-channel                              |
| Authorization   | **Sidecar** (local on proxy)          | Envoy `ext_authz` → authz sidecar          | 007         | Local container, gRPC side-channel                              |
| Rate limiting   | **Sidecar** (local on proxy)          | Envoy rate-limit / `ext_proc` → RL sidecar | 008         | Local container, gRPC side-channel                              |

Ordering on the request path (synthesis — the transcript lists the concerns but does not
fix an order): DDoS (CloudFront) → access-log start hooks → authentication → authorization
→ rate limiting → upstream → access-log completion. Documented as the recommended filter
chain order; final ordering owned by spec 002 templates.

## Data Model

The concern matrix is the data model of this spec — there is no runtime schema. It is
mirrored as machine-readable wiring for compose/control-plane validation (synthesis):

```yaml
# edge-concerns.yaml  (synthesis — drives compose + control-plane assertions)
concerns:
  ddos:
    point: cloudfront
    local: documented            # optional: nginx-shim
    owner: n/a
  access_logs:
    point: envoy-native
    mechanism: envoy.access_loggers.file
    owner: [009, 002]
  authentication:
    point: sidecar
    mechanism: ext_authz
    owner: 006
  authorization:
    point: sidecar
    mechanism: ext_authz
    owner: 007
  rate_limit:
    point: sidecar
    mechanism: ext_proc          # or envoy.filters.http.ratelimit
    owner: 008
```

## Configuration

- This spec owns no service config. It owns `docs/specs/010-edge-concerns.md` (this
  matrix) and a `edge-concerns.yaml` manifest (synthesis) consumed by compose wiring and
  control-plane template validation.
- Per-service enablement of each concern is expressed as the validated developer JSON →
  template context [transcript L325-L331], owned by spec 002.

## Local Substitutes

| Production (transcript)                                  | Local substitute                                                            |
| -------------------------------------------------------- | --------------------------------------------------------------------------- |
| CloudFront DDoS protection [transcript L318-L319]         | **Out-of-band; no real local equivalent.** Documented as a boundary. Optional `nginx` reverse-proxy shim in front of the NLB demonstrating connection limiting only — explicitly *not* DDoS mitigation |
| NLB (L4) [transcript L297-L321]                           | Compose port mapping / a thin L4 forwarder container (synthesis)            |
| AMI-baked sidecars [transcript L340-L341]                 | Compose containers on the proxy network (specs 006/007/008)                 |
| Native Envoy access logging [transcript L323-L331]        | Identical Envoy file access logger (spec 009 contract)                      |

CloudFront cannot run locally; treating DDoS as out-of-band is faithful to the transcript,
which assigns it to a separate cloud component owned by a colleague [transcript L318-L321].

## Implementation Plan

This spec is **documentation + wiring**, not a service — stated explicitly per the
template guidance. Deliverables:

1. **Phase 1 — the matrix (this file).** Land the enforcement-point matrix as the single
   source of truth other specs cite.
2. **Phase 2 — `edge-concerns.yaml` manifest** (synthesis). Machine-readable mirror of the
   matrix for compose and control-plane assertions.
3. **Phase 3 — compose wiring (spec 012).** Ensure the request path
   client → (optional nginx shim) → L4 forwarder → Envoy → sidecars → backend exists and
   each enforcement point is reachable; cross-reference 006/007/008/009.
4. **Phase 4 — control-plane filter-chain order (coordinate spec 002).** Encode the
   recommended chain order (auth → authz → rate-limit, access logs native) in the HCM
   template; document any deviation here.
5. **Phase 5 — CloudFront boundary doc.** A short "DDoS is out-of-band" section + optional
   `nginx` shim compose profile clearly labeled non-DDoS.

No runtime code is produced by this spec beyond the manifest and compose glue.

## Testing & Acceptance Criteria

- A single request driven through the local stack visibly traverses, in order: L4
  forwarder → Envoy → auth sidecar → authz sidecar → rate-limit sidecar → backend, and
  produces one native Envoy access-log line (verifiable via spec 009's agent).
- Disabling each sidecar (per-service template context) demonstrably removes that
  enforcement point while others remain — proving per-concern, control-plane-driven
  enablement [transcript L325-L331].
- The matrix in this file and `edge-concerns.yaml` are consistent (a CI check, synthesis).
- DDoS row asserts "out-of-band"; the optional nginx shim, if enabled, is documented as
  connection-limiting only and never claimed as DDoS protection.
- Default path needs no cloud credentials.

## Operational Concerns

- Doing five concerns at the proxy makes the proxy/templates a churn hotspot — the speaker
  explicitly calls out validation of developer parameters and the curse-of-knowledge
  complexity here [transcript L276-L282, L325-L331]; this spec must keep the matrix the
  single referenced contract to contain that churn.
- A failing sidecar is a request-path failure (fail-open vs fail-closed per concern is
  owned by 006/007/008; this spec only records *where* the decision lives).
- The CloudFront boundary means local testing cannot exercise real DDoS behavior — must
  be stated in every report to avoid false assurance.

## Dependencies

- **003 — Envoy proxy fleet**: the chokepoint where all non-DDoS concerns are enforced
  [transcript L300-L307].
- **006 — Auth sidecar**: authentication enforcement point [transcript L337-L338].
- **007 — Authz sidecar**: authorization enforcement point [transcript L338-L339].
- **008 — Rate-limit sidecar**: rate-limiting enforcement point [transcript L339].
- **009 — Observability agent**: consumes the native Envoy access logs
  [transcript L323-L331].
- **002 — Envoy control plane** (coordination): owns the templates that enable each
  concern per service [transcript L325-L331].
- **CloudFront** (no local equivalent): DDoS, out-of-band [transcript L318-L319].

## Open Questions

- What is the canonical Envoy filter-chain order? The transcript lists concerns but does
  not order them; current order is synthesis pending spec 002.
- Fail-open vs fail-closed per concern when a sidecar is down — owned by 006/007/008, but
  the matrix should record the chosen policy once decided.
- Should the optional nginx shim exist at all, or is "documented out-of-band" sufficient
  for the DDoS row?
- Is the L4/NLB stand-in worth a real container, or just a compose port mapping?

## References

- Envoy access logging usage:
  https://www.envoyproxy.io/docs/envoy/latest/configuration/observability/access_log/usage
- Envoy `ext_authz` (external authorization) HTTP filter:
  https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter
- Envoy `ext_proc` (external processing) HTTP filter:
  https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_proc_filter
- AWS Shield Standard / CloudFront DDoS mitigation:
  https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html
- AWS best practices — CloudFront for DDoS resiliency:
  https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/cloudfront.html
