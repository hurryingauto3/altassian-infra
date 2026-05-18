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

## Spec Template

Each component spec should use this shape:

```markdown
# NNN — Component Name

Status: Draft

## Transcript Evidence

> Short direct quote.
>
> [transcript L1-L2]

## Scope

What this repo will recreate.

## Non-Goals

What this repo will avoid.

## Local Substitutes

Cloud or production systems replaced with local equivalents.

## Open Questions

Questions that need transcript review, maintainer decision, or implementation discovery.
```
