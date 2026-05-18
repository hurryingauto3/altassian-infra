# 011 — CLI Tooling

Status: Draft

## Transcript Evidence

> The client would say, hey, please provision something for me.
>
> [transcript L112-L115]

The transcript describes clients submitting provisioning requests, polling status, and eventually receiving success or error responses [transcript L112-L122].

## Scope

Create a local CLI that can provision a load-balancing service, list state, and exercise traffic through Envoy (synthesis).

## Non-Goals

Do not recreate Atlassian's internal deployment tooling or configuration-file workflow beyond a local ergonomic equivalent [transcript L91-L93].

## Local Substitutes

Use a small Python CLI or shell-friendly HTTP examples against the local broker (synthesis).

## Open Questions

- Should the CLI live in Python with the broker dependencies, or as a standalone binary?
- Should the first CLI be a wrapper around HTTP calls only?
