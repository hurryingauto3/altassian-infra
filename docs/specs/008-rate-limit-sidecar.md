# 008 — Rate-Limit Sidecar

Status: Draft

## Transcript Evidence

> rate limiting was done by another team
>
> [transcript L337-L340]

Rate limiting is listed with authentication and authorization as an edge concern that could be handled before requests reached backend services [transcript L309-L318].

## Scope

Define a local rate-limiting concern at the proxy layer (synthesis).

## Non-Goals

Do not claim the transcript describes rate-limit algorithms, storage, quotas, or ownership beyond the sidecar reference.

## Local Substitutes

Prefer Envoy's native local rate-limit filter for the first implementation unless a sidecar is specifically useful (synthesis).

## Open Questions

- Is native Envoy local rate limiting sufficient for this recreation?
- If a sidecar is built, what protocol should Envoy use to consult it?
