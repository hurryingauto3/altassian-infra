# `infra/` — CloudFormation Infrastructure (locally: compose topology)

Spec: [`docs/specs/005-cloudformation-infrastructure.md`](../docs/specs/005-cloudformation-infrastructure.md)

Status: **Scaffolded — implementation pending.**

The real platform uses a CloudFormation stack (VPC, subnets, IGW, SG, IAM,
key pair, ASG referencing the AMI from `ami/`, layer-4 NLB, ACM, Route 53)
with runtime `Parameters` for secrets. Locally, the same topology is
expressed in `compose.yaml` (spec 012); the CFN template lives here for
parity and as the eventual real-cloud path.

## Planned layout

```
infra/
├── cloudformation/
│   ├── stack.yaml           # the real stack — opt-in only, not the default path
│   └── parameters.example.json
├── localstack/              # optional LocalStack mode (community-edition; flagged in spec)
└── README.md
```

## Local substitutes

- The whole CFN stack → service topology in the root `compose.yaml`
  (spec 012). Real deploy is out-of-scope for the default `docker compose up`
  path.

See the spec for the resource inventory, the AMI-as-Parameter contract, and
the optional LocalStack mode.
