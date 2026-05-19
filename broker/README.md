# `broker/` — Open Service Broker

Spec: [`docs/specs/001-open-service-broker.md`](../docs/specs/001-open-service-broker.md)

Status: **Scaffolded — implementation pending.**

A FastAPI app + worker that implements the Open Service Broker API for a
`load-balancing` service. The worker consumes provisioning tasks from a queue
(Redis list, locally) and writes desired state into SQLite, which the control
plane (`controlplane/`, spec 002) polls as an xDS context source.

## Planned layout (from spec 001 §Implementation Plan)

```
broker/
├── pyproject.toml
├── catalog.yaml
├── app/
│   ├── main.py
│   ├── api/{catalog,instances,bindings}.py
│   ├── deps.py
│   ├── models.py
│   ├── db.py
│   └── queue.py
├── worker/
│   ├── main.py
│   └── handlers.py
├── tests/
└── Dockerfile
```

## Local substitutes

- DynamoDB → SQLite
- SQS → Redis list (BLPOP/RPUSH)
- DNS / CloudFront / cloud side-effects → the worker writes `lb_desired_state` only

See the spec for the full API surface, data model, and acceptance criteria.
