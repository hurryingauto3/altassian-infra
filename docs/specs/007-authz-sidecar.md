# 007 — Authz Sidecar

Status: Draft

## Transcript Evidence

> authorization was done by another team
>
> [transcript L337-L340]

Authorization is named as a sidecar concern contributed by another team, separate from the authentication sidecar [transcript L332-L345].

## Scope

Specify how a local authorization sidecar could be chained after authentication in the proxy request path (synthesis).

## Non-Goals

Do not invent Atlassian authorization policy semantics.

## Local Substitutes

Use toy allow/deny rules from local JSON if implemented (synthesis).

## Open Questions

- Should authz remain a stretch spec because the transcript gives fewer implementation details?
- Should it be combined with the auth sidecar for the local demo?
