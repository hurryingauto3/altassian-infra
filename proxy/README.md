# `proxy/` — Envoy Proxy Fleet

Spec: [`docs/specs/003-envoy-proxy-fleet.md`](../docs/specs/003-envoy-proxy-fleet.md)

Status: **Scaffolded — implementation pending.**

The data-plane proxies. We use the official `envoyproxy/envoy` image with a
minimal static bootstrap that points at the control plane (`controlplane/`,
spec 002) via ADS. Everything else — listeners, routes, clusters, filters —
arrives dynamically through xDS.

## Planned layout

```
proxy/
├── envoy-bootstrap.yaml     # static bootstrap: node, admin, ADS cluster only
├── ext-filters/             # filter configs documented for reference
└── README.md
```

## Local substitutes

- ASG-managed EC2 fleet → one (or N) `envoyproxy/envoy` containers in
  `compose.yaml` (spec 012).
- 13-region fanout → a single local instance is sufficient for the dev path;
  multi-instance topology is documented in the spec as an Open Question.

See the spec for the bootstrap shape, xDS resource expectations, and the
"valid-but-destructive config" failure-mode runbook.
