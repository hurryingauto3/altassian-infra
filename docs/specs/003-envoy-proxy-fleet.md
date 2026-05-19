# 003 — Envoy Proxy Fleet

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L130-L149, L186-L249, L265-L295, L324-L344]
- Depends on: 002 (xDS control plane), 004 (the AMI it boots from), 005 (the infra that places it), 006/007/008 (host-local sidecars), 009 (observability agent)
- Local-only: yes (default `docker compose up` path; the real fleet ran on AWS EC2)

## Summary

The proxy fleet is the data plane: a large set of long-lived Envoy processes that terminate customer traffic, apply edge concerns (auth, authz, rate limiting, access logs, DDoS), and route to backend services. Each proxy is dynamically configured at runtime from the Sovereign control plane (spec 002) over Envoy's xDS APIs, so the fleet itself is "dumb" and immutable — behaviour changes are pushed as config, not redeploys [transcript L141-L149]. In production the fleet was ~2000 proxies across ~13 AWS regions, EC2 instances managed by Auto Scaling Groups, booted from a Packer/SaltStack AMI (spec 004), behind layer-4 NLBs (spec 005) [transcript L203-L208].

This spec recreates the fleet locally as one (or a few) `envoyproxy/envoy` containers that boot from a static bootstrap, dial the local control plane over ADS, pull listeners/routes/clusters dynamically, and run alongside host-local sidecar containers.

## Transcript Evidence

> Envoy has an API that allows you to configure it dynamically. Being able to reload the configuration at runtime means that you can deploy a whole bunch of proxies and have them sit there running all the time. And then when someone needs different configuration for their particular service, then they can push out a change … And those changes should flow to the proxy somehow.
>
> [transcript L141-L149]

> So 2000 proxies, something like 13 regions, blah blah blah um and we also had a little bit of route 53 records for stuff.
>
> [transcript L207-L208]

> a big one that we obviously used was a http connection manager where you could configure routing and how to handle proxies and web sockets and all this stuff and then if we go a little bit before that there's also things like external processing and external authorization
>
> [transcript L285-L288]

> some of these things however a little bit more complicated these things we need to use a sidecar model where Envoy is talking out the side and then these are their own services running locally on the on the proxy so these would be like containers
>
> [transcript L332-L335]

On access logs being native Envoy network filters rendered by the control plane templates:

> access logs what we can do is something like we can use these network filters yes we use the network filters for example in the hcm we have where are the access logs … that is done in fact inside the proxy natively
>
> [transcript L323-L331]

## Goals

- Boot Envoy from a minimal static bootstrap that contains only `node`, `admin`, and an ADS/xDS connection back to the control plane (spec 002) [transcript L141-L149, L163-L166].
- Receive listeners, routes, virtual hosts, and clusters dynamically (LDS/RDS/CDS/EDS) so a config push changes proxy behaviour with no restart [transcript L161-L166, L265-L276].
- Run an HTTP Connection Manager (HCM) listener with routing, header add/remove, redirects, direct responses, and access logging configured as filters [transcript L268-L276, L285-L286, L323-L331].
- Wire `ext_authz` and `ext_proc` HTTP filters to host-local sidecars over loopback gRPC [transcript L287-L288, L332-L344].
- Co-locate sidecars on the same host/network namespace as the proxy ("talking out the side") [transcript L332-L335].
- Expose an admin endpoint for health, config dump, and stats [synthesis — standard Envoy operational surface].

## Non-Goals

- Recreating a real 2000-proxy / 13-region fleet; that scale is transcript context, not a local requirement [transcript L203-L208].
- Owning the config templates — rendering is the control plane's job (spec 002) [transcript L159-L166].
- Implementing the sidecars themselves — specs 006 (auth), 007 (authz), 008 (rate limit), 009 (observability).
- AMI/EC2/ASG provisioning — specs 004 and 005.

## Architecture

The proxy sits between the NLB (spec 005, locally a published port) and backend services, with sidecars on the same host and the control plane feeding it config:

```mermaid
flowchart LR
  cust[Customer traffic] --> nlb[NLB / published port spec 005]
  nlb --> envoy[Envoy proxy spec 003]
  envoy -->|HCM route action| be[Backend services]
  envoy <-->|ext_authz gRPC loopback| auth[Auth sidecar spec 006]
  envoy <-->|ext_authz gRPC loopback| authz[Authz sidecar spec 007]
  envoy <-->|ext_proc / rate-limit| rl[Rate-limit sidecar spec 008]
  envoy -->|access logs| obs[Observability agent spec 009]
  cp[Sovereign control plane spec 002] -->|ADS: LDS/RDS/CDS/EDS| envoy
  broker[Broker spec 001] -->|state| cp
```

Position relative to other specs: spec 001 produces state → spec 002 renders that state into Envoy resources → **this spec consumes those resources at runtime** → specs 006/007/008/009 are processes the rendered config points at → specs 004/005 are how the process gets onto a host in production.

## Public Interface

### Bootstrap (the only static config the proxy ships with)

`proxy/envoy-bootstrap.yaml` (rendered by spec 004 onto the AMI in production; mounted into the container locally):

```yaml
node:
  id: ${ENVOY_NODE_ID}          # e.g. proxy-local-1
  cluster: ${ENVOY_NODE_CLUSTER} # e.g. edge-fleet-local
admin:
  address:
    socket_address: { address: 0.0.0.0, port_value: 9901 }
dynamic_resources:
  ads_config:
    api_type: GRPC
    transport_api_version: V3
    grpc_services:
      - envoy_grpc: { cluster_name: xds_cluster }
  cds_config: { ads: {}, resource_api_version: V3 }
  lds_config: { ads: {}, resource_api_version: V3 }
static_resources:
  clusters:
    - name: xds_cluster                     # the control plane, spec 002
      type: STRICT_DNS
      typed_extension_protocol_options:
        envoy.extensions.upstreams.http.v3.HttpProtocolOptions:
          "@type": type.googleapis.com/envoy.extensions.upstreams.http.v3.HttpProtocolOptions
          explicit_http_config: { http2_protocol_options: {} }
      load_assignment:
        cluster_name: xds_cluster
        endpoints:
          - lb_endpoints:
              - endpoint: { address: { socket_address: { address: ${XDS_HOST}, port_value: ${XDS_PORT} } } }
```

### Ports

| Port | Purpose | Default | Notes |
| ---- | ------- | ------- | ----- |
| Listener (data) | Customer HTTP/HTTPS, served by an LDS-delivered HCM listener | `10000` | Behind NLB/published port; not in bootstrap, comes via LDS |
| Admin | `/ready`, `/clusters`, `/config_dump`, `/stats`, `/stats/prometheus` | `9901` | Loopback-only in production; exposed locally for tests |
| ext_authz / ext_proc loopback | gRPC to sidecars | `10003+` | `127.0.0.1`, sidecars co-located [transcript L332-L335] |

### xDS client contract (with spec 002)

The proxy is a pure xDS client. It opens one ADS gRPC stream to `xds_cluster` and expects spec 002 to serve **v3** resources, ordered CDS → EDS → LDS → RDS, with consistent `version_info`/`nonce` handshakes. The control plane is the producer; this spec is the consumer. If spec 002 is unreachable the proxy keeps serving its last-known-good config (xDS is eventually-consistent by design).

## Data Model

Envoy resource shapes this spec consumes (rendered by spec 002 templates) [transcript L161-L166, L265-L276, L283-L288]:

| xDS type | Resource | Key fields consumed | Transcript |
| -------- | -------- | ------------------- | ---------- |
| LDS | `Listener` | `address`, `filter_chains[].filters` (HCM), TLS context | L161, L283-L286 |
| — | `HttpConnectionManager` | `route_config` or `rds`, `http_filters[]`, `access_log[]` | L285-L286, L323-L331 |
| RDS | `RouteConfiguration` | `virtual_hosts[].domains`, `routes[].match`, `route`/`redirect`/`direct_response`, header add/remove | L268-L276 |
| CDS | `Cluster` | `name` (one cluster per service/dev), `type`, `load_assignment`, health checks | L274-L276 |
| EDS | `ClusterLoadAssignment` | `endpoints[].lb_endpoints[].endpoint.address` | synthesis (standard EDS) |
| HTTP filter | `ext_authz` | `grpc_service.envoy_grpc.cluster_name` → loopback sidecar | L287-L288, L337-L339 |
| HTTP filter | `ext_proc` | external processing server cluster | L287-L288 |
| Access log | `FileAccessLog` / gRPC ALS | format, path/sink → observability agent | L323-L331 |

Validation note: the speaker stresses that "any route consents to any cluster," so the **control plane** must validate parameters before they become resources [transcript L274-L280]. This spec assumes resources arriving over xDS are already valid; a bad-but-valid config is an operational concern (below).

## Configuration

| Name | Type | Default | Purpose |
| ---- | ---- | ------- | ------- |
| `ENVOY_NODE_ID` | string | `proxy-local-1` | xDS node identity |
| `ENVOY_NODE_CLUSTER` | string | `edge-fleet-local` | xDS node cluster |
| `XDS_HOST` | string | `controlplane` | Control-plane host (compose service name) |
| `XDS_PORT` | int | `18000` | Control-plane ADS gRPC port (must match spec 002) |
| `ENVOY_ADMIN_PORT` | int | `9901` | Admin listener |
| `ENVOY_LOG_LEVEL` | enum | `info` | `--log-level` |
| `ENVOY_CONCURRENCY` | int | `2` | Worker threads (small locally; large on EC2) |
| `/etc/envoy/envoy-bootstrap.yaml` | file | mounted | Static bootstrap (production: baked by spec 004) |

## Local Substitutes

| Production | Local substitute | Transcript |
| ---------- | ---------------- | ---------- |
| EC2 instances in ASGs, ~2000 across ~13 regions | 1–N `envoyproxy/envoy` containers | L203-L208 |
| AMI baked by Packer/SaltStack | bootstrap + sidecars mounted/linked by compose (spec 004) | L210-L223 |
| Layer-4 NLB front | published Docker port (spec 005) | L203-L204, L297-L299 |
| ACM TLS termination | optional locally generated self-signed cert | L204-L205 |
| Sidecars downloaded onto AMI | sibling compose services on a shared network | L340-L341 |

## Implementation Plan

Phase 1 — static bring-up
- `proxy/envoy-bootstrap.yaml` — bootstrap above.
- `proxy/compose.yaml` — `envoyproxy/envoy:v1.37.1` (pinned; latest stable line as of 2026-05), mount bootstrap, expose `10000` + `9901`.
- Acceptance: `curl localhost:9901/ready` → `LIVE`.

Phase 2 — dynamic config from spec 002
- Point `xds_cluster` at the control-plane compose service.
- Acceptance: `curl localhost:9901/config_dump` shows an LDS-delivered HCM listener and CDS clusters that did not exist in the bootstrap.

Phase 3 — sidecar wiring
- `proxy/sidecars.compose.yaml` — auth (006), authz (007), rate-limit (008), observability (009) as sibling services; control-plane templates render `ext_authz`/`ext_proc` filters pointing at loopback clusters.
- Acceptance: a request that the auth sidecar denies returns 403 at the proxy.

Phase 4 — fleet shape
- Compose `--scale envoy=3`; all replicas converge to the same xDS version. Document scaling to 13 regions as topology only (no real multi-region).

Pinned tooling: Envoy image `envoyproxy/envoy:v1.37.1`; xDS transport/resource API **v3**; compose v2+.

## Testing & Acceptance Criteria

| # | Test | Pass |
| - | ---- | ---- |
| 1 | `docker compose up envoy` | container healthy, admin `/ready` = `LIVE` |
| 2 | Control plane up, proxy connects | `/config_dump` contains dynamic LDS+CDS; `/stats` shows `control_plane.connected_state 1` |
| 3 | Push a route change via spec 001→002 | proxy serves new route with **no restart** [transcript L141-L149] |
| 4 | Request through HCM to a backend | 200; access log line emitted (native filter) [transcript L323-L331] |
| 5 | Auth sidecar denies | proxy returns 403 (ext_authz) [transcript L287-L288] |
| 6 | Control plane killed | proxy keeps serving last-known-good config |
| 7 | `--scale envoy=3` | all replicas reach identical xDS `version_info` |

## Operational Concerns

- **Bad-but-valid config.** The speaker explicitly calls this out: "What happens if a proxy receives bad configuration? What if it receives configuration that's valid, but that destroys the traffic that's flowing through?" [transcript L372-L374]. Mitigations (synthesis, anchored to transcript): control-plane-side validation before resources are emitted [transcript L276-L280]; rely on Envoy rejecting structurally invalid xDS while keeping last-good; surface `update_rejected` / `update_success` stats and access-log volume drops as the detection signal [transcript L367-L374].
- **Control-plane unavailability.** xDS is eventually consistent; proxy serves last-known-good. Aligns with the speaker's general resilience framing for upstream-dependency outages [transcript L369-L372].
- **Scale.** ~2000 proxies / ~13 regions in production [transcript L203-L208]; locally we only prove convergence, not scale.
- **Multi-tenancy blast radius.** One proxy hosts ~1000 services' clusters; any route can target any cluster [transcript L274-L276] — a templating bug is fleet-wide, reinforcing control-plane validation.

## Dependencies

- Specs: 002 (xDS producer), 004 (AMI bake), 005 (placement), 006/007/008 (sidecars), 009 (observability), 010 (edge concerns).
- Tools: `envoyproxy/envoy:v1.37.1`, docker compose v2+, xDS API v3.
- Upstream docs: Envoy dynamic configuration / xDS, HTTP Connection Manager, `ext_authz`, `ext_proc`.

## Open Questions

- Pin to exact `v1.37.1` or track `v1.37-latest`? (stub Q carried forward).
- Include TLS/ACM in the first demo or defer to spec 005 acceptance? (stub Q carried forward).
- Delta xDS (incremental) vs State-of-the-World — does spec 002 implement delta?
- Do we model the NLB→proxy PROXY protocol for real client IPs, or accept loss of source IP locally?

## References

- Envoy dynamic configuration / xDS — https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/dynamic_configuration
- Envoy ext_authz HTTP filter — https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter
- Envoy Docker image / tags — https://hub.docker.com/r/envoyproxy/envoy/tags
- Envoy releases — https://github.com/envoyproxy/envoy/releases
