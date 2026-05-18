# Atlassian-Style Edge Platform — Build Spec

Source: 38-min retrospective video by an ex-Atlassian platform engineer ("Mr. Buzzoni") describing 8 years of work on Atlassian's edge/load-balancing platform. Transcript in `transcript.txt`. He explicitly invited viewers to recreate the systems; this repo does that as a runnable local proof-of-concept.

## What we are NOT building
- A real production multi-region 2000-proxy fleet
- Real AWS infra (CloudFormation, ASGs, ACM, Route53)
- A Packer/SaltStack AMI pipeline (we'll use containers instead)
- Compliance/audit features

## What we ARE building (local docker-compose-driven recreation)

### 1. `broker/` — Open Service Broker
- FastAPI app implementing the Open Service Broker API
  - `GET /v2/catalog` — list services and plans
  - `PUT/PATCH/DELETE /v2/service_instances/{id}` — provision/update/deprovision
  - `PUT/DELETE /v2/service_instances/{id}/service_bindings/{id}` — bind/unbind
- State: SQLite (substituting for DynamoDB locally)
- Async provisioning: in-process worker reading from a Redis list (substituting for SQS)
- Service catalog includes a `load-balancing` service with plans (basic, advanced)
- A "provision" task writes desired Envoy config rows into the state DB. The control plane reads these rows.

### 2. `controlplane/` — Sovereign-style Envoy xDS server
- FastAPI app implementing Envoy's xDS REST API (we'll start with ADS over REST: discovery for Clusters/Routes/Listeners/Endpoints)
- Loads Jinja2 templates for `clusters`, `routes`, `listeners`
- Polls "context sources":
  - The broker's SQLite (primary source: instances + bindings)
  - A local JSON file mocking an S3 bucket (secondary context)
- Renders templates with merged context, returns JSON to Envoy xDS requests
- Configurable via env vars; reloads templates on change

### 3. `envoy/` — Envoy proxy config
- Bootstrap config pointing at the control plane for ADS
- One static cluster: `controlplane`
- Everything else (clusters, routes, listeners) is dynamic via xDS
- Includes `ext_authz` filter pointing at the auth sidecar

### 4. `sidecars/auth/` — Rust ext_authz sidecar
- gRPC server implementing Envoy's `envoy.service.auth.v3.Authorization`
- Validates a bearer token (HMAC-signed JWT or simple shared-secret token)
- Returns OK or Denied with status
- Built with `tonic` + `axum` (or just `tonic`)

### 5. `backend/` — Dummy upstream service
- Tiny FastAPI echo service so we can see traffic flow through Envoy

### 6. `cli/` — Driver CLI
- `obsplat provision --plan basic --domain foo.local` → calls broker
- `obsplat list` → shows instances + their rendered Envoy config
- `obsplat curl <domain>` → fires a request through Envoy to backend

### 7. `docker-compose.yml`
- Brings up: broker, controlplane, envoy (real Envoy image), backend, auth-sidecar, redis
- Volumes share template + context dirs

## Architecture
```
                    ┌──────────────────────────────────┐
client ──> envoy ──>│ backend (echo)                   │
            │       └──────────────────────────────────┘
            │
            │ ext_authz gRPC
            ▼
        auth-sidecar (Rust)

        envoy <── ADS xDS ── controlplane (FastAPI + Jinja)
                                  │ polls
                                  ▼
                              broker (FastAPI + SQLite + Redis worker)
                                  ▲
                                  │ /v2/service_instances/...
                              cli / curl
```

## Phasing
- **Phase 1 (MVP):** broker + controlplane + envoy + backend, no auth. Provision a route; see traffic flow.
- **Phase 2:** Rust ext_authz sidecar wired in.
- **Phase 3:** rate-limit sidecar (stretch, can use Envoy's native local rate limit instead).
- **Phase 4:** Polish — CLI, docs, a couple of pytest tests.

## Tech choices (tracked to the transcript)
| Component         | Transcript said             | We use                        |
| ----------------- | --------------------------- | ----------------------------- |
| Broker framework  | FastAPI (final form)        | FastAPI                       |
| Broker DB         | DynamoDB                    | SQLite (local)                |
| Broker queue      | SQS                         | Redis list                    |
| Control plane     | "Sovereign" (FastAPI)       | FastAPI + Jinja2              |
| Proxy             | Envoy                       | Envoy (official Docker image) |
| Provisioning      | CloudFormation + Packer/SaltStack | docker-compose          |
| Auth sidecar      | Rust                        | Rust (tonic)                  |
| Authz, rate-limit | Other teams' sidecars       | Envoy native (skip sidecars)  |
