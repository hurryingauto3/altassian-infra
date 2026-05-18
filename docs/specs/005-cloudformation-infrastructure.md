# 005 — CloudFormation Infrastructure

Status: Draft

## Transcript Evidence

> they are provisioned by a cloud formation template this is an aws thing that allows you to essentially do infrastructure as code
>
> [transcript L189-L192]

The template included AWS building blocks such as VPC, subnet, internet gateway, security group, key pair, IAM role, ASG, AMI, NLB, ACM, and Route 53 records [transcript L193-L208].

## Scope

Specify the production-shaped infrastructure concepts that the local Compose topology stands in for (synthesis).

## Non-Goals

Do not require AWS credentials or deploy real CloudFormation stacks in the default path.

## Local Substitutes

Map CloudFormation resources to local services: ASG/EC2 to containers, NLB to published ports, ACM/TLS to optional local certificates, and Route 53 to `/etc/hosts` or request Host headers (synthesis).

## Open Questions

- Should future examples use Terraform, CloudFormation, or prose-only diagrams?
- Which AWS concepts should remain deliberately out of implementation scope?
