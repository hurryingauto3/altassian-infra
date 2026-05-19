# 002 — Envoy Control Plane (Sovereign)

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L150-L185, L263-L295]
- Depends on: 001 (broker DB as context source); consumed by 003 (proxy fleet)
- Local-only: yes

## Summary

The control plane is the Envoy management server the speaker open-sourced as
**Sovereign**: a FastAPI app that loads templates and context, polls dynamic data
sources (the broker database and an S3-like bucket), renders Envoy resources
(clusters, routes, listeners), and serves them to the proxy fleet over xDS
[transcript L153-L185]. A large share of the work was validating templated resources so
that simple developer parameters reliably produce *valid* Envoy config
[transcript L276-L280]. The recreation builds a local subset: REST xDS for CDS/RDS/LDS
(plus optional EDS), Jinja templates, and pluggable context sources backed by SQLite
and local JSON.

## Transcript Evidence

> this is actually a i open sourced this this software and i called it sovereign you can
> actually go find that on bitbucket it's it's a public repo
>
> [transcript L155-L157]

> sovereign runs a fast api app and some of the things that it takes in as configuration
> are templates and context and so the app polls these ... the templates might be
> particular resource types. And in Envoy, you've got stuff like clusters, routes,
> listeners.
>
> [transcript L158-L162]

> when this management server loads up, it'll read in these templates in the context and
> make these available as APIs for the proxies. ... It is going to request these things
> and sovereign is going to respond by taking the context putting it into the templates
> and rendering out different content as the context changes
>
> [transcript L163-L166]

> now where does the context come from well this is part of this management server that
> is dynamic ... the context actually comes from this database, but we are requesting it
> from the broker. So we're requesting data from the broker and other sources. ... Let's
> just say we have a little S3 bucket with some data and maybe that data is changing over
> time.
>
> [transcript L166-L172]

> The management server is then polling that data from various places and generating new
> configuration. That configuration hits the proxy and then it starts doing different
> stuff.
>
> [transcript L179-L182]

> well this data here needs to be validating that and abstracting that ... there was
> definitely a concentration of a lot of the development work around this logic here
> making sure it was validated ... such that when those parameters were run through the
> logic in these resources that it would produce valid resources
>
> [transcript L276-L280]

## Goals

- Run a FastAPI app that loads named templates per Envoy resource type
  [transcript L158-L162].
- Poll context from ≥2 sources: the broker SQLite DB (spec 001's `lb_desired_state`)
  and a local JSON file standing in for an S3 bucket [transcript L167-L172].
- Render Envoy `cluster`, `route`, and `listener` resources by feeding context into
  templates [transcript L163-L166].
- Serve REST xDS so a real Envoy can pull config dynamically (CDS/RDS/LDS, optional
  EDS) and reload at runtime [transcript L141-L149, L163-L166].
- Identify requesting proxies by xDS node `cluster`/metadata so different proxies can
  receive different config (Sovereign's documented behaviour; partial synthesis).
- Validate rendered resources before serving; reject/skip a bad render rather than push
  invalid config [transcript L276-L280].
- Re-render on context change (poll loop) so config "changes over time"
  [transcript L166, L179-L182].

## Non-Goals

- Not a full Sovereign clone; only enough xDS to drive the local Envoy demo
  [transcript L153-L185] (scoping: synthesis).
- No gRPC ADS/SDS in the first cut (REST xDS only); ADS/SDS are gRPC-only and deferred.
- No real S3, no Bitbucket/GitHub-hosted template fetching — local files only.
- Does not own provisioning side effects (that is spec 001's worker).
- Not authn/authz for xDS itself (the proxy fleet network is trusted locally).

## Architecture

The control plane sits between the broker's state and the proxy fleet. It is a pure
function of (templates × polled context) → Envoy xDS resources.

```mermaid
flowchart LR
  db[("Broker SQLite\nlb_desired_state (spec 001)")] -->|poll| ctx["Context loader"]
  s3[("Local JSON\n(S3 substitute)")] -->|poll| ctx
  tpl["Jinja templates\n(cluster/route/listener)"] --> render["Renderer + validator"]
  ctx --> render
  render --> cache[("Versioned resource cache")]
  cache -->|REST xDS| envoy["Envoy proxy fleet (spec 003)"]
  envoy -->|"DiscoveryRequest (node.cluster)"| cache
```

Within the 12-spec model: upstream of 002 is the broker (001); downstream is the proxy
fleet (003) which 002 configures; 012 wires both into compose.

## Public Interface

REST xDS (HTTP `POST`, JSON). Envoy is configured with these as REST `api_config_source`
clusters. Each request body is an Envoy `DiscoveryRequest`; each response a
`DiscoveryResponse` with a `version_info`, a `nonce`, and `resources[]` carrying the
right `@type`.

| Service | REST path | Resource `@type` |
| ------- | --------- | ---------------- |
| CDS | `POST /v3/discovery:clusters` | `type.googleapis.com/envoy.config.cluster.v3.Cluster` |
| RDS | `POST /v3/discovery:routes` | `type.googleapis.com/envoy.config.route.v3.RouteConfiguration` |
| LDS | `POST /v3/discovery:listeners` | `type.googleapis.com/envoy.config.listener.v3.Listener` |
| EDS | `POST /v3/discovery:endpoints` *(optional)* | `type.googleapis.com/envoy.config.endpoint.v3.ClusterLoadAssignment` |

`DiscoveryRequest` (relevant fields consumed):

```json
{
  "version_info": "42",
  "node": { "id": "envoy-1", "cluster": "edge-proxy",
            "metadata": { "region": "local" } },
  "resource_names": [],
  "type_url": "type.googleapis.com/envoy.config.cluster.v3.Cluster",
  "response_nonce": "n-1"
}
```

Response semantics:
- Return `200` with a `DiscoveryResponse` when config for `node.cluster` exists and its
  version differs from the request's `version_info`.
- Return `304 Not Modified` (empty body) when nothing changed (REST xDS behaviour).
- `version_info` is a monotonic snapshot id derived from context revision (e.g. broker
  `lb_desired_state.revision` + S3 file mtime hash).
- `node.cluster` (and optionally `node.metadata`) selects which template set / context
  scope is applied — how proxies are matched (Sovereign-documented; synthesis on exact
  matching keys).

Operational endpoints (synthesis): `GET /healthz`, `GET /readyz` (DB + template load
ok), `GET /admin/resources?node_cluster=<c>` (rendered JSON for debugging), `POST
/admin/refresh` (force re-poll).

## Data Model

In-memory, rebuilt each poll cycle.

`ContextSnapshot`
- `revision` int — max(broker revision, s3 hash) → drives `version_info`
- `instances` list — rows from `lb_desired_state` (domains, clusters, routes)
- `extra` dict — parsed S3-substitute JSON
- `loaded_at` ISO-8601

`RenderedSnapshot` (per `node.cluster`)
- `node_cluster` str
- `version_info` str
- `clusters` list[dict] — Envoy Cluster JSON
- `routes` list[dict] — RouteConfiguration JSON
- `listeners` list[dict] — Listener JSON
- `valid` bool, `errors` list[str]

Templates on disk: `templates/<node_cluster>/{clusters,routes,listeners}.yaml.j2`
(rendered then parsed to JSON). A `default` template set is the fallback.

S3-substitute file (`context/s3.json`), example:

```json
{ "global_headers": { "x-edge": "altassian" }, "deny_cidrs": [] }
```

## Configuration

| Var | Type | Default | Meaning |
| --- | ---- | ------- | ------- |
| `CP_BROKER_DB_URL` | str | `sqlite:////data/broker.db` | Broker DB to poll (read-only) |
| `CP_S3_FILE` | path | `/context/s3.json` | S3-substitute context file |
| `CP_TEMPLATES_DIR` | path | `/app/templates` | Jinja template root |
| `CP_POLL_INTERVAL_S` | int | `5` | Context poll period [transcript L179-L182] |
| `CP_XDS_PORT` | int | `8080` | REST xDS listen port |
| `CP_DEFAULT_NODE_CLUSTER` | str | `edge-proxy` | Fallback template set |
| `CP_STRICT_VALIDATION` | bool | `true` | Reject serving an invalid render [transcript L276-L280] |

## Local Substitutes

| Production | Local stand-in | Rationale |
| ---------- | -------------- | --------- |
| DynamoDB read via broker [transcript L167-L169] | Read SQLite `lb_desired_state` | Same desired-state contract, no cloud |
| S3 bucket context [transcript L170-L172] | Local JSON file polled by mtime/hash | Reproduces "dynamic, changing over time" without AWS |
| Bitbucket/GitHub-hosted Sovereign templates | Templates baked into the image / mounted dir | No network fetch in default path |
| gRPC ADS to fleet | REST xDS | REST is simplest; real `envoyproxy/envoy` supports REST xDS |
| Sovereign plugin polling framework | Two hardcoded pollers (DB, file) | Minimal; extension points are an open question |

## Implementation Plan

Python 3.12 + `uv`. Pin (lower bounds): `fastapi>=0.136`,
`uvicorn[standard]>=0.34`, `pydantic>=2.11`, `Jinja2>=3.1`, `PyYAML>=6.0`,
`SQLAlchemy>=2.0` (read-only) or stdlib `sqlite3`, `pytest>=8.3`, `httpx>=0.28`.
Optional validation: `protobuf>=5` with Envoy `data-plane-api` descriptors, OR a
JSON-schema check derived from Envoy v3 protos (validation depth = open question).

```
controlplane/
  pyproject.toml
  app/
    main.py            # FastAPI app, lifespan starts poll loop
    xds.py             # /v3/discovery:{clusters,routes,listeners,endpoints}
    context.py         # broker DB poller + S3-file poller -> ContextSnapshot
    render.py          # Jinja render per node_cluster -> RenderedSnapshot
    validate.py        # structural/type validation of rendered resources
    cache.py           # versioned snapshot store + nonce handling
    config.py          # env settings (pydantic-settings)
  templates/
    default/{clusters,routes,listeners}.yaml.j2
  context/s3.json      # S3 substitute seed
  tests/
    test_render.py test_xds_cds.py test_version_and_304.py test_validation_reject.py
  Dockerfile
```

Order: (1) config + context pollers against spec 001 schema, (2) Jinja render to JSON,
(3) validation gate, (4) versioned cache + nonce, (5) REST xDS endpoints with 304
semantics, (6) node.cluster selection, (7) Dockerfile + tests + an Envoy bootstrap
sample for spec 003.

## Testing & Acceptance Criteria

- Given a `lb_desired_state` row (domains+cluster), `POST /v3/discovery:clusters`
  returns a `DiscoveryResponse` with a Cluster of the expected name and `version_info`.
- Repeating the same request with matching `version_info` returns `304`.
- Bumping the broker `revision` (or editing `s3.json`) causes `version_info` to change
  within `CP_POLL_INTERVAL_S` and the next request to return new resources.
- A deliberately broken template (invalid Envoy field) with `CP_STRICT_VALIDATION=true`
  → endpoint serves the **last good** snapshot (or `304`) and logs the validation error;
  it never serves the invalid resource [transcript L276-L280].
- Unknown `node.cluster` falls back to `default` template set.
- End-to-end (reviewer-runnable): bring up `redis broker worker controlplane envoy`
  (spec 012); provision via spec 001; confirm Envoy admin `/config_dump` shows the
  cluster/route/listener rendered from the provisioned parameters and that
  `curl` through Envoy reaches the demo backend.

## Operational Concerns

- Bad config is a runbook question the speaker raises directly:
  > What happens if a proxy receives bad configuration? What if it receives
  > configuration that's valid, but that destroys the traffic that's flowing through?
  > How do you pick up on those?
  >
  > [transcript L372-L374]
  Mitigation: validate before serving and keep last-known-good; never advance
  `version_info` to an invalid snapshot.
- Broker DB unavailable: keep serving the last good snapshot; mark `/readyz`
  degraded; log; do not blank out config (avoids mass traffic loss).
- Poll thundering / many proxies: REST xDS uses `304` to avoid re-sending unchanged
  config; render once per snapshot, fan out from cache.
- Observability: per-poll log (revision, render time, validation result); counters for
  served/304/error responses; expose current `version_info` per node_cluster.
- Scaling: stateless except in-memory cache; replicas converge because render is a pure
  function of shared context — version_info must be deterministic across replicas.

## Dependencies

- Specs: 001 (`lb_desired_state` contract), consumed by 003 (Envoy), 012 (compose).
- External: Envoy xDS v3 protocol (REST), `envoyproxy/envoy` image (spec 003),
  Python 3.12 / `uv`, libraries pinned above. Design reference: `cetanu/sovereign`.

## Open Questions

- REST xDS vs gRPC ADS vs static-bootstrap+file-watch for the first demo — this spec
  picks **REST xDS**; confirm with maintainers.
- Exact `node` field used to scope config (`cluster` vs `metadata`) and template
  selection rules — Sovereign uses node cluster/metadata/locality; precise mapping is
  synthesis.
- Validation depth: structural JSON checks vs full Envoy proto validation
  [transcript L276-L280] — which library / how strict.
- Whether to expose Sovereign-style Python plugin extension points now or later.
- Exact `parameters` → template context field names (coordinate with spec 001).

## References

- Envoy xDS REST/gRPC protocol: https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol
- Envoy xDS API endpoints: https://www.envoyproxy.io/docs/envoy/latest/configuration/overview/xds_api
- Envoy dynamic configuration overview: https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/dynamic_configuration
- Common discovery API components (proto): https://www.envoyproxy.io/docs/envoy/latest/api-v3/service/discovery/v3/discovery.proto
- Sovereign (the speaker's project): https://github.com/cetanu/sovereign
- Sovereign terminology: https://developer.atlassian.com/platform/sovereign/terminology/
