# `ami/` — AMI Build Pipeline (locally: Docker image build)

Spec: [`docs/specs/004-ami-build-pipeline.md`](../docs/specs/004-ami-build-pipeline.md)

Status: **Scaffolded — implementation pending.**

HashiCorp Packer driving masterless SaltStack states to produce an immutable
proxy image. Default builder is `docker` (produces a container image that
`compose.yaml` consumes); an opt-in `amazon-ebs` builder is documented for
real AMI builds.

## Planned layout

```
ami/
├── packer/
│   ├── proxy.pkr.hcl        # docker + amazon-ebs builders
│   └── variables.pkr.hcl
├── salt/
│   ├── top.sls
│   └── states/
│       ├── envoy/           # install + configure Envoy
│       ├── observability/   # OTel Collector / Vector
│       ├── sidecars/        # auth/authz/ratelimit pulled in
│       ├── hardening/
│       ├── network-tuning/
│       └── tracing/
└── README.md
```

## Local substitutes

- EC2 build host → Docker builder.
- The produced AMI → an OCI image consumed by `proxy/`.

See the spec for the full SaltStack state inventory and artifact contract.
