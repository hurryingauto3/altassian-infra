# 004 — AMI Build Pipeline

Status: Draft

## Transcript Evidence

> we had a repository that was using hashicorp packer and uh we had um a salt stack uh let's call it configuration
>
> [transcript L210-L214]

The AMI pipeline used Packer with an EC2 provisioner, uploaded SaltStack configuration, provisioned an instance, then turned it into an image [transcript L213-L223].

## Scope

Document and optionally emulate the image-build flow with container images for local development (synthesis).

The image contents should map to the transcript's categories: Envoy install/configuration, logging, security/hardening, network tuning, containers, tracing, and observability [transcript L224-L229].

## Non-Goals

Do not build real AWS AMIs by default.

## Local Substitutes

Use Dockerfiles or Compose build stages to represent the image boundary (synthesis).

## Open Questions

- Should this spec remain documentation-only until proxy implementation exists?
- Which image contents should move into the Envoy container versus sidecar containers?
