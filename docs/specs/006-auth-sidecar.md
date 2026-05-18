# 006 — Auth Sidecar

Status: Draft

## Transcript Evidence

> the authentication and the authentication sidecar was created by me written of course in the Lord's language rust
>
> [transcript L335-L339]

The speaker describes Envoy using a sidecar model for concerns that could not be handled natively in proxy configuration [transcript L332-L345]. Authentication was one such sidecar and was written in Rust [transcript L335-L339].

## Scope

Recreate a local Rust authentication sidecar that Envoy can call for request authorization (synthesis).

## Non-Goals

Do not model Atlassian's real authentication scheme or customer identity systems.

## Local Substitutes

Use a simple shared-secret token or local JWT validation for the demo (synthesis).

## Open Questions

- Should the first implementation use Envoy `ext_authz` gRPC or HTTP mode?
- What is the minimum useful request context to validate?
