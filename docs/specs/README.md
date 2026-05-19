# Spec Index

This directory contains the numbered specs for the local recreation. Every concrete claim about the source platform must cite `transcript.txt`.

| Spec | Component | Spec status | Impl status |
| ---- | --------- | ----------- | ----------- |
| [001](001-open-service-broker.md) | Open Service Broker | Draft | Not started |
| [002](002-envoy-control-plane.md) | Envoy control plane (Sovereign) | Draft | Not started |
| [003](003-envoy-proxy-fleet.md) | Envoy proxy fleet | Draft | Not started |
| [004](004-ami-build-pipeline.md) | AMI build pipeline | Draft | Not started |
| [005](005-cloudformation-infrastructure.md) | CloudFormation infrastructure | Draft | Not started |
| [006](006-auth-sidecar.md) | Auth sidecar (Rust, ext_authz) | Draft | Not started |
| [007](007-authz-sidecar.md) | Authz sidecar | Draft | Not started |
| [008](008-rate-limit-sidecar.md) | Rate-limit sidecar | Draft | Not started |
| [009](009-observability-agent.md) | Observability agent | Draft | Not started |
| [010](010-edge-concerns.md) | Edge concerns (cross-cutting) | Draft | Not started |
| [011](011-cli-tooling.md) | CLI tooling | Draft | Not started |
| [012](012-local-dev-environment.md) | Local dev environment | Draft | Not started |

All twelve specs are now full implementation-ready specifications (188–302 lines
each) — a contributor can begin coding a component from its spec alone.

## Shared contracts (cross-spec)

These couplings are deliberately documented in one place so the specs stay
consistent. Each is still an `## Open Questions` item in the owning specs until a
maintainer ratifies the field names.

- **`lb_desired_state`** — spec 001's worker writes a desired-state record
  (`instance_id`, `domains`, `clusters`, `routes`, monotonic `revision`); spec
  002 polls it as a context source and derives its xDS `version_info` from
  `revision`. Field names are `(synthesis)` and coordinated between 001 and 002.
- **xDS transport** — spec 002 serves, and spec 003 consumes, Envoy v3 xDS
  (REST for the first cut, ADS-capable). The control-plane port must match
  between 002 and 003 (tracked as an open question in both).
- **Sidecar filter contracts** — specs 006/007 implement
  `envoy.service.auth.v3.Authorization`; spec 008 uses the native
  `local_ratelimit` filter and/or `envoy.service.ratelimit.v3.RateLimitService`.
  Spec 003 wires these filters; spec 004 bakes the sidecars onto the image.

## Spec Template

Every component spec uses exactly these sections, in this order:

```markdown
# NNN — Component Name

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript Lx-Ly]   (or "n/a — synthesis")
- Depends on: <spec numbers, or "none">
- Local-only: <yes/no>

## Summary
## Transcript Evidence      (≥2 verbatim `>` blockquotes, each with a citation)
## Goals
## Non-Goals
## Architecture             (prose + a mermaid diagram; placed relative to other specs)
## Public Interface         (HTTP routes / gRPC services / CLI surface — concrete)
## Data Model               (tables / records / message shapes with field types)
## Configuration            (env vars + files: names, types, defaults)
## Local Substitutes        (each cloud dependency → its local stand-in + rationale)
## Implementation Plan      (phased, file-level; pinned language + library versions)
## Testing & Acceptance Criteria   (runnable local pass/fail; ≥1 end-to-end scenario)
## Operational Concerns     (failure modes, scaling, observability, runbook items)
## Dependencies             (other specs by number; pinned external libs/tools)
## Open Questions
## References               (authoritative upstream docs/RFCs — links verified)
```

Rules (from `CLAUDE.md`): every concrete claim about the source platform carries
an inline `[transcript Lx-Ly]` citation that resolves to real lines; anything not
in the transcript is marked `(synthesis)` inline or raised under
`## Open Questions`; the speaker's words are quoted verbatim, never paraphrased.
