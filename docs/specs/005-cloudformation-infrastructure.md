# 005 — CloudFormation Infrastructure

- Status: Draft
- Owner: (TBD)
- Transcript ref: [transcript L186-L209, L229-L234, L242-L244, L297-L299]
- Depends on: 004 (the AMI it references), 003 (the proxy that runs on the instances)
- Local-only: yes (default: a docker-compose topology / optional LocalStack; the real stack was AWS CloudFormation)

## Summary

The proxy fleet was long-lived infrastructure created from a CloudFormation template — AWS infrastructure-as-code [transcript L189-L192]. The template stitched together standard AWS building blocks: a VPC, a subnet, an internet gateway, a security group, a key pair, an IAM role, and an Auto Scaling Group that creates the EC2 proxy instances from an **AMI it references** (built by spec 004, not created here) [transcript L193-L209]. In front sat a layer-4 NLB, with ACM for certificates and Route 53 records, repeated across ~13 regions for ~2000 proxies [transcript L203-L208]. Template **Parameters** injected secrets and keys at runtime so the immutable image stayed generic [transcript L231-L234].

This spec recreates that topology locally as a docker-compose stack (default, credential-free) with an optional LocalStack path that runs the real CloudFormation template.

## Transcript Evidence

> they are provisioned by um they are provisioned by a cloud formation template this is an aws thing that allows you to essentially do infrastructure as code
>
> [transcript L189-L191]

> we'd probably have like a vpc and then we'd have you know a subnet inside that vpc and maybe we'd have an internet gateway maybe we'd have a good old security group maybe we'd have a key pair maybe an IAM role oh of course we need to have the auto scaling group … the auto scaling group needs an AMI
>
> [transcript L194-L197]

> we might have like an NLB in here, layer four proxy, and we'd have a bit of maybe a bit of ACM … So 2000 proxies, something like 13 regions … we also had a little bit of route 53 records
>
> [transcript L203-L208]

> the ami it's not really provisioned by the the template it's more like it's referenced by the template
>
> [transcript L208-L209]

> there's parameters parameters … and these at uh runtime would pass in secrets and keys and blah blah blah and then these these proxies would grab their resources be configured and then they would be running and accepting traffic
>
> [transcript L231-L234]

## Goals

- Express the production resource graph the speaker enumerated, accurately, with citations [transcript L193-L209].
- Make the AMI a **reference/parameter**, never a created resource — the bake is spec 004 [transcript L208-L209].
- Model runtime **Parameters** that inject secrets/keys into otherwise-immutable instances [transcript L231-L234].
- Provide a credential-free default local topology that stands in for the stack (NLB→proxy→backend) [transcript L297-L299].
- Provide an optional LocalStack path that deploys the real template offline.

## Non-Goals

- Requiring AWS credentials or deploying real cloud resources in the default path.
- Recreating 13 regions / 2000 proxies — topology only, scale is context [transcript L203-L208].
- Building the AMI (spec 004) or defining proxy behaviour (spec 002/003).
- Choosing ALB — the speaker explicitly used a **layer-4 NLB** [transcript L203-L204].

## Architecture

```mermaid
flowchart TB
  subgraph VPC
    igw[InternetGateway] --- subnet[Subnet]
    sg[SecurityGroup]
    iam[IAM Role] --- asg
    kp[KeyPair] --- asg
    asg[AutoScalingGroup] -->|LaunchTemplate refs AMI spec 004| ec2[EC2 proxy instances spec 003]
    subnet --- ec2
    sg --- ec2
  end
  acm[ACM cert] --- nlb[NLB layer-4]
  r53[Route53 records] --> nlb
  nlb --> ec2
  cust[Customer] --> r53
  params[[Stack Parameters: AMI id, secrets, keys]] -. runtime .-> ec2
```

Position in the chain: spec 004 bakes the artifact → **this spec places it** (ASG references the AMI, NLB fronts it) → spec 003 is what runs on the instances → spec 002 configures them at runtime over xDS. This spec owns the cloud topology only.

## Public Interface — Stack Parameters & Outputs

### Parameters (runtime injection — keeps the image immutable) [transcript L231-L234, L208-L209]

| Parameter | Type | Default | Purpose |
| --------- | ---- | ------- | ------- |
| `ProxyAmiId` | String | (required) | AMI built by spec 004 — *referenced*, not created [L208-L209] |
| `EnvironmentName` | String | `local` | Resource name prefix |
| `VpcCidr` | String | `10.0.0.0/16` | VPC range (synthesis) |
| `SubnetCidr` | String | `10.0.1.0/24` | Subnet range (synthesis) |
| `InstanceType` | String | `c5.large` | EC2 size (synthesis; transcript silent) |
| `DesiredCapacity` | Number | `2` | ASG size (prod ~2000; local tiny) [L207] |
| `KeyPairName` | String | (required) | EC2 key pair [L195] |
| `XdsEndpoint` | String | (required) | Control-plane address (spec 002) injected at boot |
| `AcmCertificateArn` | String | `""` | ACM cert for NLB TLS [L204-L205] |
| `HostedZoneName` | String | `""` | Route 53 zone for records [L207-L208] |
| `RuntimeSecrets` | String (NoEcho) | `""` | Secrets/keys injected at runtime [L231-L234] |

### Outputs

| Output | Meaning |
| ------ | ------- |
| `NlbDnsName` | NLB endpoint customers/Route 53 target [L203-L208] |
| `AsgName` | The proxy ASG [L196-L200] |
| `VpcId`, `SubnetId`, `SecurityGroupId` | Network handles |
| `ProxyEndpoint` | Local: published `host:port` standing in for the NLB |

## Data Model — Resource inventory

CloudFormation resources, each tied to the line where the speaker names it [transcript L194-L209]:

| Logical resource | CloudFormation type | Transcript | Notes |
| ---------------- | ------------------- | ---------- | ----- |
| VPC | `AWS::EC2::VPC` | L194 | network root |
| Subnet | `AWS::EC2::Subnet` | L194 | inside the VPC |
| Internet gateway | `AWS::EC2::InternetGateway` (+ `VPCGatewayAttachment`) | L195 | public ingress |
| Security group | `AWS::EC2::SecurityGroup` | L195, L199 | attached to instances/ASG |
| Key pair | `AWS::EC2::KeyPair` | L195, L198 | on instances |
| IAM role | `AWS::IAM::Role` (+ `InstanceProfile`) | L196, L198 | inherited via ASG |
| Launch template | `AWS::EC2::LaunchTemplate` | L197, L209 | **references** `ProxyAmiId` [L208-L209] |
| Auto Scaling Group | `AWS::AutoScaling::AutoScalingGroup` | L196-L200 | creates EC2 proxies |
| NLB (layer 4) | `AWS::ElasticLoadBalancingV2::LoadBalancer` (`Type: network`) | L203-L204 | + Listener + TargetGroup |
| ACM certificate | `AWS::CertificateManager::Certificate` | L204-L205 | NLB TLS |
| Route 53 records | `AWS::Route53::RecordSet` | L207-L208 | point at the NLB |

The AMI is the one thing **not** a resource — it is a parameter referenced by the launch template [transcript L208-L209].

## Configuration

| Name | Type | Default | Purpose |
| ---- | ---- | ------- | ------- |
| `STACK_MODE` | enum | `compose` | `compose` (default) \| `localstack` \| `aws` (creds) |
| `PROXY_IMAGE` | string | `altassian/proxy-ami:0.1.0-local` | Local stand-in for the AMI (spec 004) |
| `DESIRED_CAPACITY` | int | `2` | proxy replica count |
| `NLB_PUBLISHED_PORT` | int | `8443` | host port standing in for the NLB |
| `XDS_ENDPOINT` | string | `controlplane:18000` | injected control-plane address |
| `LOCALSTACK_IMAGE` | string | `localstack/localstack:latest` | only for `localstack` mode |

## Local Substitutes

| Production resource | Local substitute | Transcript |
| ------------------- | ---------------- | ---------- |
| VPC/Subnet/IGW | a docker compose network | L194-L195 |
| Security group | compose port exposure rules | L195 |
| Key pair / IAM role | omitted locally (no SSH/AWS API) | L195-L196 |
| ASG + EC2 + AMI | `proxy` service `--scale`, image from spec 004 | L196-L200, L208-L209 |
| NLB (layer 4) | published TCP port (`NLB_PUBLISHED_PORT`) | L203-L204, L297-L299 |
| ACM cert | optional self-signed cert mounted to the proxy | L204-L205 |
| Route 53 records | `/etc/hosts` entry or explicit `Host:` header | L207-L208 |
| Stack Parameters | compose env vars / `.env` | L231-L234 |
| The whole template | optional LocalStack `cloudformation deploy` of the real template | L189-L192 |

LocalStack note: the community edition reaches EOL in 2026; ELBv2/NLB emulation may require LocalStack Pro. Therefore the **default** path is plain compose; LocalStack is an optional fidelity mode, not required for `docker compose up`.

## Implementation Plan

Phase 1 — default compose topology (credential-free)
- `infra/compose.yaml` — network + `proxy` service (image from spec 004) `--scale`, publishing `NLB_PUBLISHED_PORT`, env-injected `XDS_ENDPOINT`/secrets (the "Parameters").
- `infra/.env.example` — every parameter above.

Phase 2 — the real template (offline-deployable)
- `infra/cloudformation/proxy-fleet.yaml` — all resources in the inventory table; `ProxyAmiId` + secrets as `Parameters`; outputs as above.
- `infra/Makefile`: `make infra-up` (compose), `make infra-localstack` (LocalStack deploy), `make infra-validate` (`cfn-lint`), `make infra-aws` (opt-in, creds).

Phase 3 — LocalStack path
- `infra/localstack.compose.yaml` runs LocalStack; a script `awslocal cloudformation deploy`s the template with local params.

Phase 4 — wiring to 003/004
- Compose `proxy` image defaults to `altassian/proxy-ami` (spec 004); proxy dials spec 002 via injected `XDS_ENDPOINT`.

Pinned tooling: `cfn-lint` for validation; `localstack/localstack` (optional); docker compose v2+; AWS template format version `2010-09-09`.

## Testing & Acceptance Criteria

| # | Test | Pass |
| - | ---- | ---- |
| 1 | `make infra-validate` | `cfn-lint` passes; every inventory resource present; AMI is a `Parameter`, not a `Resource` [L208-L209] |
| 2 | `docker compose up` (default) | no AWS creds needed; proxy reachable at `NLB_PUBLISHED_PORT` |
| 3 | curl the NLB stand-in | request reaches a proxy and then a backend (NLB→proxy→backend) [L297-L299] |
| 4 | `DESIRED_CAPACITY=3` | 3 proxy replicas, all front of the published port |
| 5 | change `RuntimeSecrets` | new value visible to the proxy at boot, image unchanged (immutability) [L231-L234] |
| 6 | `make infra-localstack` (optional) | template deploys in LocalStack; outputs resolve |
| 7 | `make infra-aws` w/o creds | fails fast, clearly states it is the opt-in path |

## Operational Concerns

- **Long-lived infra.** The speaker frames this as "pre provisioned … long-lived infrastructure with CloudFormation" relying on a referenced AMI [transcript L242-L244]; instances are cattle, replaced by rebake (spec 004) + ASG rollover, never mutated — secrets come via Parameters [transcript L231-L234].
- **Multi-region scale.** ~13 regions / ~2000 proxies means the stack is deployed per-region [transcript L203-L208]; locally we model one. Route 53 latency-based answers (the speaker's interview tangent on Route 53 / geolocation) [transcript L43-L45] explain how customers reach the nearest regional NLB — modeled as a single record locally.
- **NLB is layer 4.** TLS/auth/routing happen in the proxy, not the LB [transcript L203-L204, L297-L302]; the local published port preserves that (no L7 in the stand-in).
- **AMI/CFN coupling.** A bad `ProxyAmiId` parameter rolls a broken fleet; pairs with spec 003's "valid-but-destructive config" failure mode [transcript L372-L374] — detection is the same access-log/health signal.
- **Cloud-provider outages.** The speaker calls out AWS outages affecting the platform [transcript L369-L372]; out of local scope but noted.

## Dependencies

- Specs: 004 (artifact referenced by `ProxyAmiId`), 003 (runs on the instances), 002 (runtime config target).
- Tools: docker compose v2+, `cfn-lint`, optional `localstack/localstack`, optional AWS CLI.
- Upstream docs: CloudFormation resource reference, NLB (ELBv2), ACM, Route 53, LocalStack CloudFormation.

## Open Questions

- Terraform vs CloudFormation vs prose-only for the canonical IaC artifact? (stub Q — current answer: ship the real CloudFormation template since the transcript names CloudFormation explicitly [L189-L192], plus the default compose topology.)
- Which AWS concepts stay deliberately out of implementation scope? (stub Q carried forward — IAM/key pair likely doc-only locally.)
- Multi-region: single template + parameterised region, or accept single-region locally?
- Instance type / CIDRs are synthesis — the transcript does not specify them.
- Is LocalStack acceptable given the 2026 community-edition EOL, or keep it strictly optional?

## References

- CloudFormation resource & property reference — https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-template-resource-type-ref.html
- Network Load Balancer (ELBv2) — https://docs.aws.amazon.com/elasticloadbalancing/latest/network/introduction.html
- AWS Certificate Manager — https://docs.aws.amazon.com/acm/latest/userguide/acm-overview.html
- LocalStack CloudFormation — https://docs.localstack.cloud/aws/services/cloudformation/
