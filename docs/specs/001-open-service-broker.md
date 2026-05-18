# 001 — Open Service Broker

Status: Draft

## Transcript Evidence

> they wanted me to build an open service broker this is a a web app with an api which facilitates the provisioning of resources or a platform essentially
>
> [transcript L76-L83]

The broker exposed Open Service Broker-style operations including catalog, provisioning, update, and delete endpoints [transcript L86-L98]. The speaker describes the final form as FastAPI, a worker, DynamoDB, and SQS [transcript L99-L122].

## Scope

Recreate a local Open Service Broker API for a `load-balancing` service. It should support catalog lookup, service instance provisioning, updates, deletion, and service bindings (synthesis).

Provisioning is asynchronous: the web API accepts work, queues a task, and exposes status until the worker records the result [transcript L112-L122].

## Non-Goals

Do not create real DNS, CloudFront, or cloud load-balancing resources by default. Those are examples of production provisioning tasks, not local requirements [transcript L116-L118].

## Local Substitutes

Use SQLite instead of DynamoDB and a Redis list instead of SQS (synthesis). The worker should write desired load-balancing records that the control plane can consume.

## Open Questions

- Which OSB API version should the first implementation target?
- Which fields should be considered the minimal load-balancing service shape?
