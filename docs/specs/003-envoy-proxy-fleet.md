# 003 — Envoy Proxy Fleet

Status: Draft

## Transcript Evidence

> Being able to reload the configuration at runtime means that you can deploy a whole bunch of proxies and have them sit there running all the time.
>
> [transcript L141-L145]

The platform used Envoy Proxy as a cloud-native replacement for enterprise load balancers [transcript L130-L140]. Envoy received configuration changes from the management server and changed behavior over time [transcript L173-L184].

## Scope

Represent the proxy fleet with one or more local Envoy containers wired to the local control plane and backend services (synthesis).

The proxy should route traffic based on dynamic configuration produced from broker state [transcript L238-L244].

## Non-Goals

Do not recreate a real 2000-proxy, 13-region fleet. That scale is transcript context, not a local requirement [transcript L203-L208].

## Local Substitutes

Use Docker Compose services in place of EC2 instances and ASGs (synthesis).

## Open Questions

- Which Envoy image version should be pinned?
- Should the first proxy demo include TLS, or defer it until the CloudFormation/ACM spec is accepted?
