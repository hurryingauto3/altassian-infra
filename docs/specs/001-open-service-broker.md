# 001 — Open Service Broker

- Status: Implemented (see `broker/`)
- Owner: (TBD)
- Transcript ref: [transcript L49-L127]
- Depends on: none (consumed by 002, 011, 012)
- Local-only: yes

## Summary

The Open Service Broker (OSB) is the entry point of the platform: a web app with an
HTTP API that lets internal developers self-service the provisioning of edge
load-balancing resources, in the spirit of an Open Service Broker API implementation
[transcript L76-L88]. The web tier accepts a request, drops a task onto a queue, and a
separate worker performs the provisioning asynchronously while the client polls for
completion [transcript L112-L122]. In the local recreation it is a FastAPI service
backed by SQLite and a Redis list, exposing the OSB API v2.x surface and writing
desired load-balancing state that the control plane (spec 002) consumes.

## Transcript Evidence

> they wanted me to build an open service broker this is a a web app with an api which
> facilitates the provisioning of resources or a platform essentially
>
> [transcript L79-L80]

> the catalog endpoint and the catalog lists all of the services and plans that are
> available on the osb and uh just metadata about them
>
> [transcript L87-L88]

> So I chose to build this in Python using Lask. Oh no, in fact, what I built it with
> first is with a library called connection. This is a Python library, which takes an
> open API document and then creates the API handlers ... i eventually migrated that to
> just pure flask and then eventually migrated that to uh fast api which i believe is
> what it still is at the moment
>
> [transcript L99-L106]

> Let's just say we've got fast API here and then we've got a worker and then we have a
> database, which was DynamoDB. ... The client would say, hey, please provision something
> for me. And the web worker wouldn't do it itself. It would actually send that over SQS.
> It would drop the task details into SQS. And the worker would then handle that.
>
> [transcript L111-L115]

> So what does a provisioning task actually look like. It's something like creating DNS
> records somewhere, maybe creating a CloudFront distribution, maybe creating some API
> calls. ... So the client's polling continuously to say, is it ready? Is it ready? When
> it is completed, the worker writes it to the database, the web server checks the status
> and then responds saying, yes, it's finished. Or it will say that something went wrong
> and there was an error.
>
> [transcript L115-L121]

> In the Atlassian case, it was all through configuration files that were committed to
> version control. And then those would be uploaded during, uploaded from a build server
> to deploy a service.
>
> [transcript L91-L93]

## Goals

- Serve the Open Service Broker API v2.x surface for a single `load-balancing` service
  offering with at least one plan [transcript L86-L94].
- Accept provision / update / deprovision requests, enqueue an async task, and return
  `202 Accepted` so the client can poll [transcript L112-L122].
- Implement `GET .../last_operation` returning `state` of `in progress`, `succeeded`, or
  `failed` so a client can poll to completion [transcript L119-L121].
- Persist service instances, bindings, and operations durably (SQLite locally).
- A worker process consumes queued tasks and writes the resulting desired
  load-balancing record into the database in a shape spec 002 can poll
  [transcript L115-L122] (record shape: synthesis).
- Bring-up requires zero cloud credentials.

## Non-Goals

- No real DNS, CloudFront, ACM, or cloud load-balancer creation in the default path —
  those are named only as examples of the production worker's job [transcript L116-L118].
- Not a general multi-service broker marketplace; one offering (`load-balancing`) is
  enough for the recreation (synthesis).
- No OSB platform/marketplace side (Cloud Foundry / Kubernetes Service Catalog) is built
  here; only the broker side of the contract.
- Not asserting OSB feature completeness (e.g. `originating identity`, service-instance
  fetching, plan schemas) beyond what the demo needs (synthesis).

## Architecture

The broker is the left edge of the platform. It owns desired state; the worker
materialises it; spec 002 reads it to render Envoy config.

```mermaid
flowchart LR
  cli["Developer / CLI (spec 011)"] -->|"OSB API v2"| api["Broker API (FastAPI)"]
  api -->|enqueue task| q[("Redis list\n(SQS substitute)")]
  api <-->|read/write| db[("SQLite\n(DynamoDB substitute)")]
  q --> worker["Provisioning worker"]
  worker -->|write desired LB record| db
  db -->|polled as context| cp["Envoy control plane (spec 002)"]
  cp -->|xDS| proxy["Envoy proxy fleet (spec 003)"]
```

## Public Interface

OSB API v2.x. Every request carries `X-Broker-API-Version: 2.16` (rejected with `412`
if missing/incompatible). All bodies are JSON. `:instance_id` and `:binding_id` are
client-chosen GUIDs.

| Method | Path | Purpose | Success |
| ------ | ---- | ------- | ------- |
| GET | `/v2/catalog` | List service offerings and plans + metadata [transcript L87-L88] | `200` `{ "services": [...] }` |
| PUT | `/v2/service_instances/:instance_id?accepts_incomplete=true` | Provision an instance | `202 { "operation": "<id>" }` |
| PATCH | `/v2/service_instances/:instance_id?accepts_incomplete=true` | Update instance/plan/params [transcript L93-L94] | `202 { "operation": "<id>" }` |
| DELETE | `/v2/service_instances/:instance_id?service_id=&plan_id=&accepts_incomplete=true` | Deprovision [transcript L93-L94] | `202 { "operation": "<id>" }` |
| GET | `/v2/service_instances/:instance_id/last_operation?operation=<id>` | Poll async state [transcript L119-L121] | `200 { "state": "in progress\|succeeded\|failed", "description": "..." }` |
| GET | `/v2/service_instances/:instance_id` | Fetch instance (optional) | `200 { ... }` |
| PUT | `/v2/service_instances/:instance_id/service_bindings/:binding_id` | Bind | `201`/`200`/`202` |
| DELETE | `/v2/service_instances/:instance_id/service_bindings/:binding_id?service_id=&plan_id=` | Unbind | `200`/`202` |

Synchronous-only operations may return `200`/`201`; the recreation defaults all
provision/update/deprovision to async `202` to exercise the worker + polling path
[transcript L112-L122]. Async requests without `accepts_incomplete=true` return `422`
with `{ "error": "AsyncRequired" }`.

Provision request body (load-balancing offering):

```json
{
  "service_id": "lb-service",
  "plan_id": "standard",
  "organization_guid": "org-1",
  "space_guid": "space-1",
  "parameters": {
    "domains": ["app.example.test"],
    "upstream": { "host": "backend", "port": 8080 },
    "routes": [{ "match_prefix": "/", "cluster": "app-cluster" }]
  }
}
```

The `parameters` shape is the simple developer-facing JSON that gets validated and fed
to the control-plane templates as context [transcript L326-L331] (field names:
synthesis).

## Data Model

SQLite (DynamoDB substitute). Suggested tables:

`service_instances`
- `instance_id` TEXT PK
- `service_id` TEXT
- `plan_id` TEXT
- `organization_guid` TEXT
- `space_guid` TEXT
- `parameters` TEXT (JSON)
- `state` TEXT (`provisioning|active|updating|deprovisioning|deleted|failed`)
- `created_at` / `updated_at` TEXT (ISO-8601)

`service_bindings`
- `binding_id` TEXT PK
- `instance_id` TEXT FK
- `parameters` TEXT (JSON)
- `credentials` TEXT (JSON, synthetic)
- `created_at` TEXT

`operations`
- `operation_id` TEXT PK
- `instance_id` TEXT FK
- `kind` TEXT (`provision|update|deprovision`)
- `state` TEXT (`in progress|succeeded|failed`)
- `description` TEXT
- `created_at` / `finished_at` TEXT

`lb_desired_state` — the worker's output, consumed by spec 002 as context (synthesis)
- `instance_id` TEXT PK
- `domains` TEXT (JSON array)
- `clusters` TEXT (JSON)
- `routes` TEXT (JSON)
- `revision` INTEGER (monotonic; bumped each successful write)
- `updated_at` TEXT

Queue message (Redis list `RPUSH`/`BLPOP`, SQS substitute):

```json
{ "operation_id": "op-...", "instance_id": "...", "kind": "provision",
  "service_id": "lb-service", "plan_id": "standard", "parameters": { } }
```

## Configuration

| Var | Type | Default | Meaning |
| --- | ---- | ------- | ------- |
| `BROKER_DB_URL` | str | `sqlite:////data/broker.db` | SQLite path/DSN |
| `BROKER_QUEUE_URL` | str | `redis://redis:6379/0` | Redis (SQS substitute) |
| `BROKER_QUEUE_KEY` | str | `osb:tasks` | Redis list key |
| `BROKER_API_VERSION` | str | `2.16` | Expected `X-Broker-API-Version` |
| `BROKER_AUTH_USER` / `BROKER_AUTH_PASS` | str | `broker` / `broker` | Basic auth (OSB requires auth) |
| `BROKER_CATALOG_FILE` | path | `/app/catalog.yaml` | Static catalog definition |
| `WORKER_POLL_TIMEOUT` | int | `5` | `BLPOP` timeout seconds |
| `WORKER_SIMULATE_LATENCY_MS` | int | `1500` | Fake provisioning delay so polling is observable |

`catalog.yaml` holds the static `GET /v2/catalog` payload (services, plans, metadata),
mirroring the version-controlled config-file workflow [transcript L91-L93].

## Local Substitutes

| Production | Local stand-in | Rationale |
| ---------- | -------------- | --------- |
| DynamoDB [transcript L112] | SQLite | No cloud creds; durable; relational enough for instances/operations |
| SQS [transcript L114-L115] | Redis list (`RPUSH`/`BLPOP`) | FIFO-ish queue with blocking pop; trivial in compose |
| DNS / CloudFront / cloud API calls [transcript L116-L118] | Worker writes `lb_desired_state` only | The real side effects are out of scope; desired state is what 002 needs |
| Connexion → Flask → FastAPI history [transcript L99-L106] | Start directly at FastAPI | Speaker confirms FastAPI is the end state |

## Implementation Plan

Python 3.12, managed with `uv`. Pin (lower bounds; resolve latest compatible at impl):
`fastapi>=0.136`, `uvicorn[standard]>=0.34`, `pydantic>=2.11`, `redis>=5.2`,
`SQLAlchemy>=2.0` (or stdlib `sqlite3`), `pytest>=8.3`, `httpx>=0.28`.

```
broker/
  pyproject.toml            # uv project, pinned deps
  catalog.yaml              # static catalog
  app/
    main.py                 # FastAPI app + lifespan
    api/
      catalog.py            # GET /v2/catalog
      instances.py          # PUT/PATCH/DELETE/GET service_instances + last_operation
      bindings.py           # PUT/DELETE service_bindings
    deps.py                 # X-Broker-API-Version check, basic auth
    models.py               # pydantic request/response models
    db.py                   # SQLite schema + accessors
    queue.py                # Redis enqueue/dequeue helpers
  worker/
    main.py                 # BLPOP loop -> handle task -> write lb_desired_state
    handlers.py             # provision/update/deprovision logic + simulated latency
  tests/
    test_catalog.py test_provision_flow.py test_version_header.py
  Dockerfile                # api target + worker target (same image, diff CMD)
```

Order: (1) models + db + catalog, (2) version/auth deps, (3) provision/last_operation,
(4) queue + worker writing `lb_desired_state`, (5) update/deprovision, (6) bindings,
(7) Dockerfile + tests.

## Testing & Acceptance Criteria

- `GET /v2/catalog` without `X-Broker-API-Version` → `412`; with it → `200` containing
  one service and ≥1 plan.
- `PUT /v2/service_instances/i1?accepts_incomplete=true` (valid body) → `202` with
  `operation`.
- Same `PUT` without `accepts_incomplete=true` → `422 AsyncRequired`.
- Polling `last_operation` transitions `in progress` → `succeeded` within
  `WORKER_SIMULATE_LATENCY_MS` + margin; a `lb_desired_state` row exists afterward with
  `revision >= 1`.
- Invalid `parameters` (missing `domains`) → `400` and **no** task enqueued.
- `DELETE` instance → `202`, polls to `succeeded`, instance `state=deleted`.
- End-to-end (reviewer-runnable): `docker compose up broker worker redis`, then
  `scripts/provision.sh i1` provisions and polls to `succeeded`, exiting `0`.

## Operational Concerns

- The speaker explicitly raises queue failure as a runbook question:
  > What if SQS stops working and you can't do any provisioning tasks? What impact does
  > that have on the services that need to provision resources?
  >
  > [transcript L370-L371]
  Local behaviour: if Redis is down, the API returns `503` on mutating routes (do not
  accept work it cannot enqueue); reads and `last_operation` still serve from SQLite.
- Database outage [transcript L369-L370]: API returns `503`; worker retries with
  backoff and does not drop the message (re-`RPUSH` on failure / visibility-style retry).
- Worker crash: messages are not lost (left in list until handled); use a processing
  marker so a redelivered task is idempotent on `operation_id`.
- Observability: structured logs per operation; `/healthz` (process up) and `/readyz`
  (DB + Redis reachable) for compose healthchecks; expose a simple in-progress/queued
  gauge.
- Scaling: API is stateless and horizontally scalable; multiple workers can `BLPOP` the
  same list. State authority is SQLite (single-writer locally).

## Dependencies

- Specs: consumed by 002 (control-plane context), 011 (CLI), 012 (compose wiring).
- External: Open Service Broker API v2.16; Redis 7.x image; Python 3.12 / `uv`;
  libraries pinned above.

## Open Questions

Resolved by the initial implementation (see `broker/README.md` §Decisions):

- ~~OSB version~~ → **2.16** advertised; the version-header dependency accepts any
  `2.x` minor.
- ~~Bindings~~ → synchronous PUT returns `201` with a stub `credentials` object
  `{ "uri": "http://<first-domain>/", "instance_id": "<id>" }`; DELETE returns `200`.
- ~~Parameter field names~~ → `domains`, `upstream.{host,port}`,
  `routes[].{match_prefix,cluster}` (validated by `LbParameters` with `extra=forbid`).
  The worker's `lb_desired_state` projects these into `{domains, clusters[], routes[]}`.
  Spec 002 will coordinate on the consumed shape.
- ~~Multiple plans~~ → one plan (`standard`) ships; `catalog.yaml` is structured so a
  `tls` plan can be appended without code changes.

Still open:

- xDS `version_info` derivation from `lb_desired_state.revision` — coordinate with spec 002.

## References

- Open Service Broker API spec v2.16: https://github.com/openservicebrokerapi/servicebroker/blob/v2.16/spec.md
- OSB API project site: https://www.openservicebrokerapi.org/
- FastAPI: https://fastapi.tiangolo.com/release-notes/
- FastAPI on PyPI: https://pypi.org/project/fastapi/
- uv: https://docs.astral.sh/uv/
