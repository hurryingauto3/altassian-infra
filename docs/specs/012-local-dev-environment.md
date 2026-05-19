# 012 — Local Dev Environment

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L443-L448] (the only direct line; the rest is synthesis)
- Depends on: 001, 002, 003, 006 (wires them); references 011
- Local-only: yes

## Summary

**This spec is almost entirely synthesis.** The transcript contains no design for a
local dev environment — the only anchor is the speaker's invitation to recreate the
systems from scratch [transcript L443-L448]. This spec defines the canonical
`docker compose up` experience that stitches the broker (001), control plane (002),
Envoy proxy (003), and auth sidecar (006) into one runnable demo that needs **zero
cloud credentials**, satisfying the repo's hard rule that the default dev path uses
local substitutes only.

## Transcript Evidence

> Maybe if people are interested, I could actually go through and build some of these
> things from scratch on stream or just a video uploaded
>
> [transcript L443-L448]

The platform shape this environment recreates is the request path the speaker
describes — client provisions via the broker, the worker writes state, the management
server polls it and renders config, the proxy serves traffic:

> The management server is then polling that data from various places and generating new
> configuration. That configuration hits the proxy and then it starts doing different
> stuff.
>
> [transcript L179-L182]

Everything below (compose topology, service names, healthchecks, fixtures, Makefile) is
**(synthesis)** unless a citation is given.

## Goals

- A single `docker compose up` (and a `make demo` wrapper) brings up the full local
  platform with no AWS/cloud credentials anywhere (synthesis; required by repo rules).
- Deterministic startup ordering via healthchecks and
  `depends_on: condition: service_healthy` (synthesis).
- Ships seed fixtures so a fresh clone demonstrates the end-to-end path without manual
  setup (synthesis).
- A reviewer-runnable script proves: provision → state written → config rendered →
  traffic routed through Envoy → reaches backend → auth sidecar enforced (synthesis;
  models [transcript L174-L182, L332-L344]).
- Tear-down (`docker compose down -v`) is clean and idempotent (synthesis).

## Non-Goals

- No AWS, real DNS, real ACM/TLS certs, or production credentials in the default path
  (repo rule; mirrors [transcript L116-L118, L203-L208]).
- Not a production deployment, Kubernetes manifest set, or Terraform — compose only
  (synthesis).
- Does not implement specs 001/002/003/006 — it only orchestrates them; their internals
  live in their own specs.
- Does not pull templates/images from Bitbucket/GitHub at runtime (spec 002 bakes them).

## Architecture

One Docker network. The compose file is the executable form of the architecture diagram
in `docs/architecture.md`.

```mermaid
flowchart LR
  subgraph compose["docker compose (one network, no cloud creds)"]
    redis[("redis\nSQS substitute")]
    minio[("minio\nS3 substitute")]
    vol[("named volume\nbroker.db — SQLite/DynamoDB substitute")]
    broker["broker (001 API)"]
    worker["worker (001)"]
    cp["controlplane (002)"]
    envoy["envoy (003) — envoyproxy/envoy"]
    auth["auth-sidecar (006)"]
    backend["demo backend"]
  end
  broker --- redis
  broker --- vol
  worker --- redis
  worker --- vol
  cp --- vol
  cp --- minio
  envoy -->|REST xDS| cp
  envoy -->|ext_authz| auth
  envoy --> backend
  client["host curl / CLI (011)"] --> broker
  client --> envoy
```

Startup order (enforced by healthchecks): `redis`, `minio` → `broker` → `worker`,
`controlplane` → `auth-sidecar`, `backend` → `envoy`.

## Public Interface

Not a service; its interface is the compose project + Makefile + scripts.

- `docker compose up` / `docker compose up -d` — full stack.
- `make demo` — `up -d`, wait for health, run the e2e provision+route check, print
  result (canonical first-run; see Open Questions).
- `make down` — `docker compose down -v`.
- `make logs` / `make ps`.
- Host ports (defaults, overridable via `.env`):
  - broker API → `:8081`
  - control-plane xDS/admin → `:8080`
  - Envoy listener → `:10000`; Envoy admin → `:9901`
  - MinIO console → `:9001`, S3 API → `:9000`
- `scripts/e2e.sh` — provisions an instance via 001, polls `last_operation` to
  `succeeded`, then `curl`s the Envoy listener and asserts it reaches the backend
  through the auth sidecar.

## Data Model

No own data model. Owns fixtures/seed data only:

- `fixtures/catalog.yaml` — seed OSB catalog for the broker (spec 001).
- `fixtures/provision-request.json` — sample provision body (domains, upstream, routes).
- `fixtures/s3-context/s3.json` — seeds MinIO bucket / control-plane S3 substitute
  (spec 002 context).
- `controlplane/templates/default/*.j2` — provided by spec 002, mounted read-only.
- `envoy/bootstrap.yaml` — static Envoy bootstrap pointing CDS/RDS/LDS at the control
  plane and `ext_authz` at the auth sidecar (spec 003 owns specifics).
- Named volume `broker-data` holds `broker.db` (SQLite, the DynamoDB substitute).

## Configuration

Root `.env` (compose `env_file`), all with safe local defaults:

| Var | Default | Meaning |
| --- | ------- | ------- |
| `COMPOSE_PROJECT_NAME` | `altassian-infra` | Project namespace |
| `BROKER_PORT` | `8081` | Host port → broker API |
| `CP_PORT` | `8080` | Host port → control plane |
| `ENVOY_LISTEN_PORT` | `10000` | Host port → Envoy data plane |
| `ENVOY_ADMIN_PORT` | `9901` | Host port → Envoy admin |
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | `minioadmin` / `minioadmin` | MinIO creds (local only) |
| `S3_BUCKET` | `cp-context` | Bucket seeded for control-plane context |
| `BROKER_AUTH_USER` / `BROKER_AUTH_PASS` | `broker` / `broker` | OSB basic auth |
| `IMAGE_ENVOY` | `envoyproxy/envoy:v1.34-latest` | Pinned Envoy image (confirm tag at impl) |
| `IMAGE_REDIS` | `redis:7-alpine` | Redis (SQS substitute) |
| `IMAGE_MINIO` | `minio/minio:latest` | MinIO (S3 substitute) — pin digest at impl |

No variable may default to a real cloud endpoint or credential.

## Local Substitutes

| Production (transcript) | Local stand-in | Rationale |
| ----------------------- | -------------- | --------- |
| DynamoDB [transcript L112] | SQLite on a named volume | Durable across restarts; no cloud |
| SQS [transcript L114-L115] | `redis:7-alpine` list | Blocking queue, trivial in compose |
| S3 context bucket [transcript L170-L172] | `minio/minio` (S3 API) + seed JSON | Real S3 API locally; control plane code unchanged |
| EC2/AMI proxy fleet [transcript L189-L233] | `envoyproxy/envoy` container | Real Envoy binary; no AMI/CloudFormation needed |
| ACM / real TLS [transcript L203-L205] | Plain HTTP (or self-signed, opt-in) | No cert authority/credentials in default path |
| Rust auth sidecar on AMI [transcript L337-L341] | `auth-sidecar` container (spec 006) | Same ext_authz contract, containerised |
| Multi-region 2000 proxies [transcript L207-L208] | One Envoy + one control plane | Demonstrates the mechanism, not the scale |

## Implementation Plan

Tooling: `docker compose` v2+, GNU Make. Files at repo root + a `deploy/` dir:

```
docker-compose.yml          # the topology below
.env.example                # copied to .env on first run
Makefile                    # demo / up / down / logs / ps targets
deploy/
  envoy/bootstrap.yaml      # spec 003 supplies; mounted into envoy
  fixtures/catalog.yaml
  fixtures/provision-request.json
  fixtures/s3-context/s3.json
  minio-init/entrypoint.sh  # mc: create bucket, upload s3.json
scripts/
  e2e.sh                    # end-to-end assertion
  wait-healthy.sh           # poll `docker compose ps` health
```

Compose services & healthchecks (synthesis):

1. `redis` — `redis:7-alpine`; health `redis-cli ping` == PONG.
2. `minio` — `minio/minio server /data --console-address ":9001"`; health
   `mc ready local` (curl is absent from the image).
3. `minio-init` — one-shot: `mc alias`, `mc mb`, upload `s3.json`; exits 0;
   `depends_on: minio: service_healthy`.
4. `broker` — image from spec 001; `depends_on: redis: service_healthy`;
   health `GET /readyz` 200; mounts `broker-data` volume + `catalog.yaml`.
5. `worker` — same image, worker CMD; `depends_on: redis + broker healthy`.
6. `controlplane` — spec 002 image; `depends_on: broker: service_healthy`,
   `minio-init: service_completed_successfully`; health `GET /readyz`; mounts
   `broker-data` (read-only) + templates.
7. `auth-sidecar` — spec 006 image; health on its gRPC/HTTP ext_authz port.
8. `backend` — tiny static HTTP echo (e.g. `hashicorp/http-echo` or a 10-line app).
9. `envoy` — `envoyproxy/envoy` pinned; mounts `bootstrap.yaml`;
   `depends_on: controlplane + auth-sidecar + backend service_healthy`; health via
   admin `GET :9901/ready`.

Each healthcheck uses `interval`, `timeout`, `retries`, and a `start_period` grace
window. `make demo` runs `up -d`, `scripts/wait-healthy.sh`, then `scripts/e2e.sh`.

Order of work: (1) `.env.example` + skeleton compose with redis/minio/backend,
(2) wire broker+worker once spec 001 has an image, (3) add control plane + Envoy
bootstrap (spec 002/003), (4) add auth sidecar (spec 006), (5) Makefile + e2e script,
(6) document in README via the orchestrator.

## Testing & Acceptance Criteria

- `docker compose up -d` from a clean clone with no AWS env vars set → all services
  reach `healthy`/`completed` within a bounded time (e.g. 120s).
- `grep -ri 'AKIA\|amazonaws.com' docker-compose.yml .env.example` → no real cloud
  endpoints/keys (repo-rule guard).
- `scripts/e2e.sh` passes: provision `provision-request.json` via broker → poll
  `last_operation` to `succeeded` → `curl http://localhost:${ENVOY_LISTEN_PORT}/`
  returns the backend response; an unauthenticated request is rejected by the auth
  sidecar (spec 006) — script exits `0`.
- Editing `fixtures/s3-context/s3.json` and re-uploading (or `POST
  /admin/refresh` on the control plane) changes Envoy config within the poll interval
  (demonstrates dynamic context [transcript L166, L179-L182]).
- `docker compose down -v` removes containers and the `broker-data` volume; a second
  `up` starts clean.
- CI smoke job runs `make demo` headless and asserts exit `0`.

## Operational Concerns

- Mirrors the speaker's runbook questions in a local setting [transcript L369-L374]:
  - Redis (SQS substitute) down → broker mutating routes return `503`; demo documents
    this as the "SQS down" scenario [transcript L370-L371].
  - Bad/invalid rendered config → control plane keeps last-good and the e2e still
    routes; documents the "bad configuration" scenario [transcript L372-L374].
- Resource footprint: keep total image set lean (alpine/distroless where possible) so
  the stack runs on a laptop / CI runner.
- Reproducibility: pin every image (tag + ideally digest) so `make demo` is stable
  over time.
- Observability: `make logs` aggregates; each service exposes `/healthz`+`/readyz`;
  Envoy admin `:9901` available for `/config_dump` inspection during debugging.
- Failure isolation: healthcheck + `depends_on` ensures a broken dependency fails fast
  with a clear unhealthy service rather than cascading silent errors.

## Dependencies

- Specs: 001 (broker+worker images), 002 (control plane + templates + bootstrap
  needs), 003 (Envoy image + bootstrap.yaml), 006 (auth sidecar), 011 (CLI optionally
  used by `e2e.sh`).
- External tools: `docker compose` v2+, GNU Make; images `envoyproxy/envoy`,
  `redis:7-alpine`, `minio/minio` (+ `mc`), a tiny echo backend — all pinned at impl.

## Open Questions

- Canonical first-run command: `make demo` vs bare `docker compose up`? (Recommend
  `make demo` because it also runs the e2e assertion; needs maintainer decision.)
- How much fixture data ships by default — one instance vs a richer multi-route demo?
- Exact pinned image tags/digests (resolve at first implementation PR; see
  `.tool-versions` note in CLAUDE.md §6).
- Should TLS (self-signed) be an opt-in profile to exercise spec 003's listener TLS?
- Include specs 007/008/009 sidecars later as compose `profiles`?
- S3 substitute: MinIO (real S3 API) vs a plain mounted JSON file — this spec picks
  MinIO; spec 002 must support both (file fallback) for the lightest path.

## References

- Control startup/shutdown order in Compose: https://docs.docker.com/compose/how-tos/startup-order/
- Compose file `services` reference (healthcheck, depends_on): https://docs.docker.com/reference/compose-file/services/
- Using the Envoy Docker image: https://www.envoyproxy.io/docs/envoy/latest/start/docker
- Envoy Docker Compose sandbox setup: https://www.envoyproxy.io/docs/envoy/latest/start/sandboxes/setup
- MinIO container quickstart: https://min.io/docs/minio/container/index.html
- MinIO healthcheck probe: https://min.io/docs/minio/container/operations/monitoring/healthcheck-probe.html
- Redis official image: https://hub.docker.com/_/redis
