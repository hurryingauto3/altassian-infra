# `broker/` — Open Service Broker

Spec: [`docs/specs/001-open-service-broker.md`](../docs/specs/001-open-service-broker.md)

Status: **Implemented.**

A FastAPI app + worker implementing the [Open Service Broker API v2.16][osb-spec]
for a single `load-balancing` service offering. The worker consumes provisioning
tasks from a Redis list (SQS stand-in) and writes desired-state rows into SQLite
(DynamoDB stand-in); the Sovereign control plane (`controlplane/`, spec 002) will
poll those rows as an xDS context source.

[osb-spec]: https://github.com/cloudfoundry/servicebroker/blob/v2.16/spec.md

## Run it

```bash
# From the repo root.
docker compose up -d redis broker-api broker-worker

# Wait for readiness.
curl -fsS -u broker:broker -H 'X-Broker-API-Version: 2.16' \
    http://localhost:8000/v2/catalog | head

# End-to-end demo: provision instance "i1" and poll to succeeded.
./broker/scripts/provision.sh i1
```

## Develop locally

```bash
cd broker
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
PYTHONPATH=. .venv/bin/pytest -v
```

29 tests cover every acceptance criterion in spec 001 §Testing.

## Layout

```
broker/
├── pyproject.toml           # uv-compatible project + dev extras
├── catalog.yaml             # OSB catalog (one service, one plan)
├── Dockerfile               # single image; ROLE=api|worker selects entrypoint
├── app/
│   ├── main.py              # FastAPI factory + lifespan + healthz/readyz
│   ├── config.py            # env-driven Settings
│   ├── deps.py              # X-Broker-API-Version + HTTP Basic auth deps
│   ├── models.py            # pydantic request/response + LbParameters schema
│   ├── db.py                # stdlib sqlite3, four tables + WAL
│   ├── queue.py             # redis RPUSH/BLPOP envelope
│   └── api/
│       ├── catalog.py       # GET /v2/catalog
│       ├── instances.py     # PUT/PATCH/DELETE/GET + last_operation
│       └── bindings.py      # PUT/DELETE service_bindings
├── worker/
│   ├── main.py              # BLPOP loop, SIGTERM-aware
│   └── handlers.py          # writes lb_desired_state, marks operations done
├── tests/                   # 7 test modules, 29 tests (fakeredis + tmp sqlite)
└── scripts/provision.sh     # POSIX e2e demo (curl + poll loop)
```

## Decisions

The four open questions spec 001 left for implementation are committed to here.
Future PRs can revisit them.

1. **OSB version: 2.16.** Header `X-Broker-API-Version` is required; any `2.x` minor
   passes the check (`1.x`/`3.x` → `412`).
2. **Bindings: synchronous stub.** `PUT .../service_bindings/{id}` returns `201`
   with `credentials = { "uri": "http://<first-domain>/", "instance_id": "<id>" }`.
   Semantically a no-op for the LB offering, but satisfies OSB clients that bind.
3. **Parameters schema:** `domains[]` (≥1), `upstream.{host,port}`,
   `routes[].{match_prefix,cluster}` (each ≥1). Validated with
   `pydantic.BaseModel(extra="forbid")` so dev-facing typos return `400`.
4. **Plans:** one (`standard`). `catalog.yaml` is structured to add a `tls` plan
   without code changes.

## Local substitutes (per spec 001 §Local Substitutes)

| Production | Local stand-in |
| ---------- | -------------- |
| DynamoDB   | SQLite (stdlib `sqlite3`, WAL) |
| SQS        | Redis list (`RPUSH` / `BLPOP`) |
| DNS / CloudFront / cloud API calls | Worker writes `lb_desired_state` only |

## Configuration

See spec 001 §Configuration for the canonical table. All env vars start with
`BROKER_*` or `WORKER_*` and have sensible defaults baked into `app/config.py`.

## Operational notes

- `GET /readyz` returns `503` if either SQLite or Redis is unreachable.
- Mutating routes return `503` if Redis enqueue fails — the operation row is
  rolled back so a retry isn't blocked by a half-committed instance.
- The worker is idempotent on `operation_id`: if it dequeues a message whose
  operation is already `succeeded`/`failed`, it skips without re-applying.
- The worker simulates `WORKER_SIMULATE_LATENCY_MS` of provisioning latency so
  the polling path (`last_operation`) is observable.
