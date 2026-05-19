# `controlplane/` — Envoy Control Plane (Sovereign-style)

Spec: [`docs/specs/002-envoy-control-plane.md`](../docs/specs/002-envoy-control-plane.md)

Status: **Scaffolded — implementation pending.**

A FastAPI app that serves Envoy v3 xDS (CDS / RDS / LDS / EDS) to the proxy
fleet. Renders Jinja templates of Envoy resources from context polled out of
the broker's SQLite (`broker/`, spec 001) and an S3-compatible object store
(MinIO locally). Modelled on the speaker's real open-source project
[`cetanu/sovereign`](https://github.com/cetanu/sovereign).

## Planned layout

```
controlplane/
├── pyproject.toml
├── templates/        # Jinja templates for CDS/RDS/LDS/EDS resources
├── app/
│   ├── main.py       # FastAPI + xDS endpoints
│   ├── xds/          # discovery request handling + version_info bookkeeping
│   ├── context/      # context sources: broker DB poller, S3/MinIO poller
│   └── render.py     # template -> validated Envoy resource JSON
├── tests/
└── Dockerfile
```

## Local substitutes

- Broker DynamoDB → SQLite (shared volume with `broker/`)
- S3 bucket → MinIO container, or a plain JSON file fallback

See the spec for the full xDS endpoint table, context contract, and
acceptance criteria.
