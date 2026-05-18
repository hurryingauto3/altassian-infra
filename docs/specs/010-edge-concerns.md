# 010 — Edge Concerns

Status: Draft

## Transcript Evidence

> if we can deal with certain concerns here before it reaches here we save a lot of time we save some money
>
> [transcript L300-L304]

The transcript groups authentication, authorization, DDoS protection, rate limiting, and access logs as edge concerns better handled centrally than by every backend team [transcript L309-L318].

## Scope

Capture cross-cutting behavior that belongs at the proxy/control-plane layer, including validation, access logs, auth, authz, rate limiting, and DDoS placeholders (synthesis).

## Non-Goals

Do not implement real DDoS protection locally. The transcript says that concern was provided by CloudFront [transcript L318-L323].

## Local Substitutes

Represent DDoS protection as documentation and route-level metadata in local configs (synthesis). Access logging can be native Envoy configuration [transcript L323-L331].

## Open Questions

- Which edge concerns should block MVP completion?
- Which concerns should remain documented only?
