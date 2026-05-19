# 004 — AMI Build Pipeline

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L208-L234, L340-L341]
- Depends on: 003 (the proxy this image runs), 006/007/008/009 (sidecars baked in)
- Local-only: yes (default path bakes a Docker image; the real pipeline built an AWS AMI)

## Summary

The fleet does not boot bare EC2 — it boots an **immutable AMI** produced by a separate repository that combined HashiCorp Packer with SaltStack states [transcript L210-L214]. Packer used the EC2 provisioner to launch a throwaway instance in a dev account, uploaded the SaltStack configuration, ran it to install/configure everything the proxy needs, then snapshotted the instance into an AMI [transcript L214-L223]. The AMI is **referenced**, not created, by the CloudFormation template (spec 005) [transcript L208-L209, L229-L230]. The SaltStack states covered: install/configure Envoy, an observability/logging agent, security hardening, network tuning, containers, and tracing [transcript L224-L229]; the sidecars (specs 006–008) were "downloaded and configured onto the AMI by this provisioning flow" [transcript L340-L341].

This spec recreates that as a deterministic local image build: a `Dockerfile` (and/or masterless `salt-call --local`) that bakes the same layers, producing an artifact spec 003 runs and spec 005 places.

## Transcript Evidence

> in this case we had a repository that was using hashicorp packer and uh we had um a salt stack uh let's call it configuration and so we would use packer to … use the ec2 provisioner and so we would create an ec2 in like a dev account we'd then upload all of our salt stack configuration
>
> [transcript L213-L216]

> we do a provisioning step and then we take the essentially turn this into an image like shut it down whatever snapshot it and turn it into an image so that essentially would just produce this ami
>
> [transcript L221-L223]

> we had states for for envoy so like let's say install configure … logging agent um security … hardening network tuning um containers uh tracing … observability agent there and that can cover that can cover logging tracing metrics
>
> [transcript L224-L228]

> the authentication and the authentication sidecar … authorization … rate limiting … and so they were able to contribute these sidecars, which, by the way, were set up and were downloaded and configured onto the AMI by this provisioning, AMI provisioning flow
>
> [transcript L337-L341]

## Goals

- Reproduce the build flow: declarative config-management states applied to a base, then frozen into an immutable artifact [transcript L213-L223].
- Bake the transcript's state inventory: Envoy install/configure, observability/logging agent, security hardening, network tuning, container runtime, tracing [transcript L224-L228].
- Bake the sidecars (specs 006/007/008) and the observability agent (009) into the image, since the transcript says they were downloaded/configured by this flow [transcript L340-L341].
- Emit a clear artifact contract consumed by spec 003 (what runs) and spec 005 (what gets placed) [transcript L229-L230].
- Keep builds deterministic and credential-free by default.

## Non-Goals

- Building a real AWS AMI by default (Packer `amazon-ebs` is documented as an optional, credentialed path only).
- Defining proxy runtime config templates — that is the control plane (spec 002); this image only ships the *static bootstrap*.
- Implementing the sidecars — specs 006/007/008/009; this spec only packages them.

## Architecture

```mermaid
flowchart LR
  base[Base OS image] --> salt[SaltStack states: envoy, obs-agent, hardening, net-tuning, containers, tracing]
  side[Sidecars 006/007/008 + obs agent 009] --> salt
  salt --> bake[Packer bake / docker build]
  bake --> art[Immutable artifact: AMI in prod / Docker image locally]
  art -->|referenced by| cfn[CloudFormation / compose spec 005]
  art -->|runs| proxy[Envoy proxy spec 003]
```

Position relative to other specs: this is the **bake** step in the chain spec 004 → spec 005 (places the artifact) → spec 003 (runs it). It packages, but does not author, specs 006–009.

## Public Interface

### Build CLI / Make targets

| Target | Action |
| ------ | ------ |
| `make ami` | Default: `docker build` the image baking all states (no cloud creds) |
| `make ami-salt-check` | `salt-call --local` masterless dry-run of the state tree |
| `make ami-aws` | Optional: `packer build -only=amazon-ebs.*` (requires AWS creds; not default) |
| `make ami-verify` | Run the artifact-contract acceptance checks below |

Packer template `ami/proxy.pkr.hcl` defines two builders: `docker` (default, local) and `amazon-ebs` (opt-in). Both run the same `salt` provisioner so the layers are identical [transcript L213-L223].

### Produced artifact contract

The artifact (local: a tagged Docker image `altassian/proxy-ami:<version>`; prod: an AMI id) MUST guarantee:

| Guarantee | Detail | Transcript |
| --------- | ------ | ---------- |
| Envoy present | `envoy --version` resolves; binary at a fixed path | L224-L226 |
| Static bootstrap | `/etc/envoy/envoy-bootstrap.yaml` present (spec 003 shape) | L233 |
| Sidecars present | auth/authz/rate-limit binaries+units installed | L340-L341 |
| Observability agent | logging/metrics/tracing agent installed & enabled | L226-L228 |
| Hardened | security-hardening state applied | L226 |
| Net-tuned | sysctl/network-tuning state applied | L226-L227 |
| Container runtime | present so sidecars run as containers | L227, L334-L335 |
| Immutable | no runtime mutation; secrets/keys injected at boot via params (spec 005) | L231-L234 |

Consumers: spec 005 references the artifact id/tag; spec 003 expects exactly the bootstrap + sidecar layout above.

## Data Model — SaltStack state inventory

State tree `ami/salt/` (`top.sls` applies all to the proxy role) [transcript L224-L228, L340-L341]:

| State (`.sls`) | Installs / configures | Transcript |
| -------------- | --------------------- | ---------- |
| `envoy/install.sls` | Pin & install the Envoy binary/package | L225-L226 |
| `envoy/configure.sls` | Place `/etc/envoy/envoy-bootstrap.yaml` + service unit | L225-L226, L233 |
| `observability/agent.sls` | Logging + metrics + tracing agent (covers all three) | L226-L228 |
| `security/hardening.sls` | OS/security hardening | L226 |
| `network/tuning.sls` | Kernel/network sysctl tuning | L226-L227 |
| `containers/runtime.sls` | Container runtime for sidecars | L227, L334-L335 |
| `tracing/init.sls` | Tracing config/exporter wiring | L227 |
| `sidecars/auth.sls` | Download+configure auth sidecar (spec 006) | L337-L341 |
| `sidecars/authz.sls` | Download+configure authz sidecar (spec 007) | L338-L341 |
| `sidecars/ratelimit.sls` | Download+configure rate-limit sidecar (spec 008) | L339-L341 |

Note: the transcript lists "logging agent" and "observability agent" and says the observability agent "can cover logging tracing metrics" [transcript L226-L228] — so logging/metrics/tracing collapse into one agent state.

## Configuration

| Name | Type | Default | Purpose |
| ---- | ---- | ------- | ------- |
| `AMI_VERSION` | string | `0.1.0-local` | Artifact tag/version |
| `AMI_BASE_IMAGE` | string | `debian:12-slim` | Base for the docker builder (synthesis) |
| `ENVOY_VERSION` | string | `v1.37.1` | Envoy version baked (matches spec 003) |
| `PACKER_BUILDER` | enum | `docker` | `docker` (default) or `amazon-ebs` (creds) |
| `SALT_VERSION` | string | `3007` (LTS line) | Pinned Salt for masterless apply |
| `AWS_REGION` | string | unset | Only for opt-in `amazon-ebs` builder |

Salt runs **masterless** (`salt-call --local`, no Salt master) so the build needs no infrastructure.

## Local Substitutes

| Production | Local substitute | Transcript |
| ---------- | ---------------- | ---------- |
| Packer `amazon-ebs` → AMI | Packer `docker` builder → tagged image | L213-L223 |
| Throwaway EC2 in dev account | ephemeral build container | L214-L221 |
| Salt config uploaded to instance | state tree COPYed; `salt-call --local` | L215-L220 |
| Snapshot → AMI id | `docker build` → `altassian/proxy-ami:<ver>` | L221-L223 |
| Sidecars downloaded onto AMI | sidecar artifacts COPYed/installed by states | L340-L341 |

## Implementation Plan

Phase 1 — state tree
- `ami/salt/top.sls` + the ten `.sls` files in the inventory table. Each idempotent.

Phase 2 — Packer template
- `ami/proxy.pkr.hcl` — `docker` source (default) + `amazon-ebs` source (opt-in), one shared `provisioner "shell"` running `salt-call --local --file-root=/srv/salt --state-output=changes state.apply`.
- Pin `required_plugins`: `docker` and `amazon` plugins.

Phase 3 — Dockerfile fast path
- `ami/Dockerfile` — `FROM debian:12-slim`, install salt, COPY `ami/salt/`, `RUN salt-call --local state.apply`, set the Envoy entrypoint. This is the artifact spec 003's `proxy/compose.yaml` consumes (replacing the raw `envoyproxy/envoy` image for full-fidelity runs).

Phase 4 — verification
- `ami/verify.sh` asserts every artifact-contract row.

Pinned tooling: Packer `1.15.3` (latest stable, 2026-04); Salt `3007` LTS line; Envoy `v1.37.1`; base `debian:12-slim`; docker compose v2+.

## Testing & Acceptance Criteria

| # | Test | Pass |
| - | ---- | ---- |
| 1 | `make ami-salt-check` | `salt-call --local` test-mode applies with no errors |
| 2 | `make ami` | image `altassian/proxy-ami:<ver>` builds offline |
| 3 | `make ami-verify` | every artifact-contract guarantee holds (`envoy --version`, bootstrap present, sidecars present, obs agent enabled, hardening/net-tuning marker files) |
| 4 | run image standalone | Envoy starts from the baked bootstrap (errors w/o control plane = expected) |
| 5 | spec 003 uses the image | proxy connects to spec 002 and serves dynamic config |
| 6 | rebuild | same inputs → reproducible layer set (immutability) [transcript L221-L223] |
| 7 | `make ami-aws` without creds | fails fast with a clear "credentials required, not the default path" message |

## Operational Concerns

- **Drift / immutability.** The artifact is immutable; secrets and keys are injected at boot as parameters by spec 005, never baked [transcript L231-L234]. Any change requires a rebake + redeploy, not in-place mutation.
- **Build-time vs runtime split.** The image carries only the *static bootstrap*; all behavioural config arrives at runtime via xDS from spec 002 — keeps the bake decoupled from per-service churn the speaker warns about [transcript L375-L384].
- **Sidecar coupling.** Sidecars are baked here but authored elsewhere (006–008); a sidecar version bump means a rebake. The speaker explicitly ties sidecar provisioning to this AMI flow [transcript L340-L341].
- **Supply chain.** "Downloaded … onto the AMI" [transcript L340-L341] implies pinned, checksum-verified artifact fetches (synthesis — not specified in transcript; flagged in Open Questions).

## Dependencies

- Specs: 003 (consumer/runtime), 005 (references the artifact id), 006/007/008 (sidecars baked), 009 (observability agent baked).
- Tools: Packer `1.15.3`, Salt `3007` LTS, Envoy `v1.37.1`, Docker, compose v2+.
- Upstream docs: Packer install/builders, Packer Docker & Amazon plugins, Salt masterless (`salt-call --local`).

## Open Questions

- Should this stay documentation-only until spec 003 implementation exists? (stub Q carried forward.)
- Which contents live in the Envoy image vs separate sidecar images? (stub Q — current answer: all baked into one artifact per transcript L340-L341, but compose may split them.)
- Exact base OS — transcript does not specify; `debian:12-slim` is synthesis.
- Checksum/signature policy for downloaded sidecar artifacts (not in transcript).
- Salt major version pin once implementation lands.

## References

- Packer install — https://developer.hashicorp.com/packer/install
- Packer releases — https://github.com/hashicorp/packer/releases
- Packer documentation (builders/provisioners) — https://developer.hashicorp.com/packer/docs
- Salt masterless / `salt-call --local` — https://docs.saltproject.io/en/latest/topics/tutorials/quickstart.html
