# Glossary

## ACM

AWS Certificate Manager, mentioned as part of the proxy fleet's AWS infrastructure [transcript L203-L205].

## AMI

Amazon Machine Image. The proxy fleet's CloudFormation template referenced an AMI built separately by a Packer/SaltStack pipeline [transcript L197-L214].

## ASG

Auto Scaling Group. The speaker names an ASG as the AWS resource creating EC2 proxy instances [transcript L196-L200].

## CloudFormation

AWS infrastructure-as-code service used to provision the long-lived proxy infrastructure [transcript L187-L193].

## Envoy

Open-source proxy chosen to replace enterprise load balancers and allow dynamic runtime configuration [transcript L130-L149].

## ext_authz

Envoy external authorization extension. The transcript refers to external authorization and a local sidecar model used for authentication and authorization concerns [transcript L287-L339].

## FastAPI

Python web framework used in the final form of the broker and by the Sovereign control plane [transcript L99-L111, L153-L159].

## NLB

AWS Network Load Balancer, shown in front of proxy instances in the described edge infrastructure [transcript L203-L208, L297-L323].

## Open Service Broker

API pattern used for self-service resource provisioning, including catalog and provisioning endpoints [transcript L76-L96].

## Packer

HashiCorp image-building tool used to produce the proxy AMI [transcript L210-L216].

## Route 53

AWS DNS service mentioned in the interview discussion and later as part of the proxy infrastructure [transcript L38-L45, L207-L208].

## SaltStack

Configuration-management tool used with Packer to install packages, write files, and run services on AMI build instances [transcript L213-L223].

## Sovereign

The speaker's Envoy management server/control plane. It ran FastAPI, loaded templates and context, and rendered Envoy configuration [transcript L151-L166].

## xDS

Envoy's dynamic configuration APIs. The transcript describes Envoy requesting clusters, routes, and listeners from a management server [transcript L141-L166].
