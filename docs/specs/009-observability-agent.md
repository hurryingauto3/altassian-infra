# 009 — Observability Agent

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L224-L228, L323-L331, L361-L374]
- Depends on: 003, 004
- Local-only: yes

## Summary

The proxy AMI baked in a single **observability agent** that the speaker says covered
"logging tracing metrics" as one of the SaltStack states applied during the AMI build
[transcript L224-L228]. Separately, **access logs were emitted natively by Envoy** via
network filters configured through the dynamic templating pipeline [transcript L323-L331].

This spec recreates that split locally:

1. A host-level **observability agent** — recreated as an **OpenTelemetry Collector**
   (Vector is the documented alternative) — that runs alongside each Envoy proxy
   container, scrapes Envoy's admin `/stats/prometheus` endpoint, tails Envoy's file
   access log, receives OTLP traces, and forwards everything to a local sink. This is
   the local stand-in for the AMI-baked agent.
2. Envoy's **native access logging** configured into the HTTP Connection Manager (HCM)
   by the control plane (spec 002), written to a file the agent tails.

The agent is *not* a vendor backend. Where the agent ships data is a local debug sink
(stdout / file / optional Prometheus + Tempo / Loki) — see Local Substitutes. Choice of
hosted vendor is explicitly out of scope (synthesis — the transcript names no vendor).

## Transcript Evidence

The AMI states enumerated by the speaker, ending on a single observability agent:

> let's just say we had um we had states for for envoy so like let's say install configure
> uh let's say just install and configure envoy uh logging agent um security uh let's say
> slash hardening network tuning um containers uh tracing oh let's just say let's just say
> uh observability agent there and that can cover that can cover logging tracing metrics
>
> [transcript L224-L228]

Access logs were handled inside Envoy itself, natively, via network filters driven by the
dynamic templates:

> access logs well access logs what we can do is something like we can use these network
> filters yes we use the network filters for example in the hcm we have where are the
> access logs access log ... so that is done in fact inside the proxy natively fantastic
>
> [transcript L323-L331]

The speaker frames logs and metrics as core operational/onboarding knowledge — what a log
message means, which metric to check, what a metric alludes to:

> whether that's knowing what kind of what particular log messages mean what sort of
> metrics to check when something is going wrong and what those metrics could allude to
> how to resolve those
>
> [transcript L366-L368]

## Goals

- Recreate the AMI-baked "observability agent that can cover logging tracing metrics"
  [transcript L224-L228] as a single local sidecar process per proxy host.
- Scrape Envoy admin `/stats/prometheus` for metrics.
- Tail Envoy's native file access log [transcript L323-L331] and parse it to structured logs.
- Receive OTLP traces/metrics/logs (OTLP gRPC/HTTP) from the broker, worker, control
  plane, and sidecars (synthesis — the transcript does not enumerate per-service
  instrumentation, only that the agent covered all three signals).
- Ship to a local, credential-free debug sink by default.
- Be installed by the AMI/Dockerfile build (spec 004) as one declarative step, mirroring
  the single SaltStack "observability agent" state [transcript L224-L228].

## Non-Goals

- No hosted observability vendor (Datadog, Splunk, etc.). The transcript names none.
- No alerting / paging / dashboards-as-code. Operational knowledge is documented (spec 010
  / lessons), not automated here.
- No distributed-tracing sampling strategy beyond a fixed local sampler (synthesis).
- No log retention/rotation policy beyond container-local rotation (synthesis).
- Not a separate deployable network service — it is a per-host agent, like the AMI state.

## Architecture

The agent runs on the proxy host (locally: a container in the same compose network /
optionally same pod-like unit as Envoy). It pulls from Envoy's admin endpoint, tails the
access-log file on a shared volume, and accepts OTLP push from other services.

```mermaid
flowchart LR
  subgraph proxyhost["proxy host (AMI / compose unit)"]
    envoy["Envoy proxy (003)\nadmin :9901\naccess log file"]
    agent["observability agent\n(OTel Collector)"]
    subgraph sc["sidecars (006/007/008)"]
      auth["auth"]
      authz["authz"]
      rl["rate-limit"]
    end
  end

  broker["broker / worker (001)"]
  cp["control plane (002)"]
  sink["local debug sink\nstdout / Prometheus / Tempo / Loki"]

  envoy -- "GET /stats/prometheus (scrape)" --> agent
  envoy -- "native access log file (tail)" --> agent
  sc -- "OTLP" --> agent
  broker -- "OTLP" --> agent
  cp -- "OTLP" --> agent
  agent -- "export (metrics/logs/traces)" --> sink
```

The access-log path is deliberately *Envoy-native* (configured by the control plane into
the HCM), not agent-side, matching the transcript's "done in fact inside the proxy
natively" [transcript L323-L331]. The agent only tails/forwards it.

## Public Interface

What the agent consumes and where it ships:

| Signal  | Source (scraped/received)                                  | Mechanism                                  | Local destination                 |
| ------- | ---------------------------------------------------------- | ------------------------------------------ | --------------------------------- |
| Metrics | Envoy admin `/stats/prometheus` (admin port, default 9901) | `prometheus` receiver (scrape)             | `debug` exporter + optional Prom  |
| Logs    | Envoy native file access log (shared volume)               | `filelog` receiver (tail)                  | `debug` exporter + optional Loki  |
| Traces  | Broker / worker / control plane / sidecars                 | `otlp` receiver (gRPC 4317 / HTTP 4318)    | `debug` exporter + optional Tempo |
| Metrics | Broker / control plane app metrics (synthesis)             | `otlp` receiver                            | `debug` exporter + optional Prom  |

Envoy endpoints relied on (configured by spec 002 / fleet spec 003):

- Admin `/stats/prometheus` — Prometheus exposition; `?usedonly` supported to drop
  never-updated series. (Envoy admin interface docs — see References.)
- Native access log sink `envoy.access_loggers.file` writing a structured JSON line per
  request to a known path on a shared volume (Envoy access logging docs — see References).

Agent process interface:

- No inbound API beyond the OTLP listeners (4317 gRPC, 4318 HTTP) and an internal
  health/zpages port.
- Exit codes: `0` clean shutdown; non-zero on config-parse failure or receiver bind
  failure (standard OTel Collector behavior).

## Data Model

OTLP is the canonical wire/semantic model for all three signals.

- **Metrics**: Envoy stats mapped through the Prometheus exposition format → OTLP metric
  data points. Counter/gauge/histogram names preserved as Envoy emits them
  (`cluster.*`, `http.*`, `listener.*`, `server.*`).
- **Traces**: OTLP spans with W3C `traceparent` propagation. A correlation/request ID
  flows broker → control plane → Envoy → backend (synthesis — the transcript does not
  specify a propagation header; see Open Questions).
- **Logs / access logs**: Envoy native access log emitted as a JSON object per request.
  Minimal documented field set (synthesis, modeled on Envoy command operators):

  ```json
  {
    "start_time": "%START_TIME%",
    "method": "%REQ(:METHOD)%",
    "path": "%REQ(X-ENVOY-ORIGINAL-PATH?:PATH)%",
    "protocol": "%PROTOCOL%",
    "response_code": "%RESPONSE_CODE%",
    "response_flags": "%RESPONSE_FLAGS%",
    "bytes_received": "%BYTES_RECEIVED%",
    "bytes_sent": "%BYTES_SENT%",
    "duration": "%DURATION%",
    "upstream_host": "%UPSTREAM_HOST%",
    "request_id": "%REQ(X-REQUEST-ID)%",
    "authority": "%REQ(:AUTHORITY)%"
  }
  ```

## Configuration

- `observability/otel-collector.yaml` — receivers (`prometheus`, `filelog`, `otlp`),
  processors (`batch`, `resourcedetection`, `memory_limiter`), exporters (`debug`, and
  optional `prometheus`/`otlphttp`).
- Environment contract (synthesis):
  - `OBS_ENVOY_ADMIN` — Envoy admin scrape target (default `envoy:9901`).
  - `OBS_ACCESS_LOG_PATH` — tailed file (default `/var/log/envoy/access.log`).
  - `OBS_EXPORT_MODE` — `debug` (default) | `backends` (enables Prom/Tempo/Loki).
  - `OBS_OTLP_GRPC` / `OBS_OTLP_HTTP` — listener addresses (defaults `:4317` / `:4318`).
- Envoy-side access-log configuration is owned by spec 002 templates, not this spec; this
  spec only fixes the file path and JSON schema contract above.

## Local Substitutes

| Production (transcript)                              | Local substitute                                      |
| ---------------------------------------------------- | ----------------------------------------------------- |
| Single AMI-baked "observability agent" [L224-L228]   | OpenTelemetry Collector container (pinned, see below) |
| Unnamed hosted backend for logs/metrics/traces       | `debug` exporter (stdout); optional Prometheus + Tempo + Loki via compose profile |
| SaltStack state installing the agent on the AMI [L224-L228] | A Dockerfile/build step in spec 004 that copies the binary + config |
| Native Envoy access logging [L323-L331]              | Identical — Envoy `envoy.access_loggers.file` to a shared volume (unchanged) |

Alternative agent: **Vector** (`vector.dev`) — single static binary, `prometheus_scrape`
source + `file` source + `opentelemetry` source, `console` sink. Documented as a drop-in
alternative; the default is the OTel Collector for OTLP-native fidelity.

## Implementation Plan

Phased, file-level. Deliverable is the agent config + the build wiring.

1. **Phase 1 — agent config.** Add `observability/otel-collector.yaml` with `prometheus`
   (scrape `${OBS_ENVOY_ADMIN}/stats/prometheus`), `filelog` (tail
   `${OBS_ACCESS_LOG_PATH}`), and `otlp` receivers; `batch` + `memory_limiter`
   processors; `debug` exporter.
2. **Phase 2 — compose wiring (spec 012).** Add an `otel-collector` service sharing a
   `/var/log/envoy` volume with the Envoy service; expose 4317/4318 on the internal
   network only.
3. **Phase 3 — AMI/Dockerfile install (spec 004).** Add a single build step that installs
   the pinned collector binary + drops `otel-collector.yaml`, mirroring the one SaltStack
   "observability agent" state [transcript L224-L228].
4. **Phase 4 — Envoy access-log contract (coordinate with spec 002).** Ensure the HCM
   template emits the JSON schema above to `${OBS_ACCESS_LOG_PATH}`.
5. **Phase 5 — optional backends profile.** Add `OBS_EXPORT_MODE=backends` wiring
   Prometheus + Tempo + Loki containers behind a compose profile.

**Pinned toolchain:** OpenTelemetry Collector **Contrib v0.152.0** (release line current
as of May 2026; pin exactly in spec 004's `## Dependencies`). Alternative: Vector latest
stable, pinned at implementation time.

## Testing & Acceptance Criteria

- `docker compose up` brings up the agent; `docker compose logs otel-collector` shows the
  Envoy `/stats/prometheus` scrape succeeding (non-empty metric batch via `debug`).
- Driving one request through Envoy produces exactly one parsed access-log line in the
  agent's `debug` output containing `response_code`, `duration`, `request_id`.
- An OTLP span pushed by the broker appears in the agent's `debug` trace output.
- Default path requires **no** cloud credentials and **no** external network egress.
- `backends` profile: Prometheus shows Envoy `server.uptime`; Tempo shows the broker span.

## Operational Concerns

- Agent crash must not take down Envoy (separate process/container; failure is degraded
  observability only) — supports the speaker's maintenance/on-call framing
  [transcript L361-L374].
- Access-log volume growth: rotation handled by Envoy file logger / container logrotate
  (synthesis).
- Scrape interval vs. Envoy stats cardinality: use `?usedonly` to bound series.
- Backpressure: `memory_limiter` processor caps agent memory; drop-on-overflow rather
  than block Envoy.

## Dependencies

- **003 — Envoy proxy fleet**: exposes admin `/stats/prometheus` and writes the native
  access log this agent consumes [transcript L323-L331].
- **004 — AMI build pipeline**: installs the agent as one build step, mirroring the single
  SaltStack "observability agent" state [transcript L224-L228].
- **002 — Envoy control plane** (coordination only): owns the HCM access-log template.
- **012 — Local dev environment**: provides the compose stack the agent runs in.
- External: OpenTelemetry Collector Contrib (pinned), optionally Vector.

## Open Questions

- Which header carries the cross-service correlation ID (broker → control plane → Envoy →
  backend)? The transcript does not specify; `x-request-id` / W3C `traceparent` is the
  synthesis default.
- Should the AMI agent and the local OTel Collector be the *same* binary, or is the AMI
  permitted a different agent (the transcript only says "observability agent")?
- Are app-level (broker/control-plane) metrics in scope, or only Envoy stats? The
  transcript only asserts the agent "can cover logging tracing metrics" at the proxy
  [transcript L224-L228].

## References

- OpenTelemetry Collector: https://opentelemetry.io/docs/collector/
- OpenTelemetry Collector releases (version pin source):
  https://github.com/open-telemetry/opentelemetry-collector-releases/releases
- Envoy access logging (usage):
  https://www.envoyproxy.io/docs/envoy/latest/configuration/observability/access_log/usage
- Envoy access logging (architecture overview):
  https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/observability/access_logging
- Envoy administration interface (`/stats/prometheus`):
  https://www.envoyproxy.io/docs/envoy/latest/operations/admin
- Vector (alternative agent): https://vector.dev/docs/
