# `observability/` — Observability Agent

Spec: [`docs/specs/009-observability-agent.md`](../docs/specs/009-observability-agent.md)

Status: **Scaffolded — implementation pending.**

> let's just say observability agent there and that can cover logging tracing
> metrics
>
> [transcript L226-L228]

A single agent baked into the proxy image (via `ami/`, spec 004) that ships
logs, metrics, and traces. The spec picks **OpenTelemetry Collector
(Contrib)** as the default; Vector is documented as the alternative.

## Planned layout

```
observability/
├── otel-collector.yaml     # receivers (Envoy stats, file logs, OTLP), processors, exporters
├── access-log-format.json  # the structured access-log schema Envoy emits
└── README.md
```

## Local substitutes

- Datadog / Splunk / Honeycomb → local file sink, or `otel/opentelemetry-collector`
  with stdout exporters for the dev path. Upstream backends are opt-in.

See the spec for the metric/log/trace schema and the per-host installation
contract with `ami/`.
