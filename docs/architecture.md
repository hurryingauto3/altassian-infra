# Architecture

This repository decomposes the transcript into a spec-first model of an Atlassian-style edge platform. The default implementation path is local and educational; real cloud resources are deliberately out of scope until a future spec explicitly says otherwise.

```text
developer config / CLI
        |
        v
Open Service Broker  ----->  async worker  ----->  state database
        |                                            |
        v                                            v
provisioning status                         control-plane context
                                                     |
                                                     v
                                           Envoy xDS control plane
                                                     |
                                                     v
customer traffic ---> NLB / proxy fleet ---> Envoy proxies ---> backend services
                              |
                              +--> local sidecars: auth, authz, rate limit
```

## Source Systems

The speaker describes an Open Service Broker application used to provision self-service load balancing [transcript L76-L96]. Its later implementation shape was FastAPI, a worker, DynamoDB, and SQS [transcript L99-L122].

The control plane is described as a FastAPI service called Sovereign that reads templates and context, then renders Envoy resources such as clusters, routes, and listeners [transcript L153-L166]. Context came from the broker database and other sources such as S3 [transcript L167-L180].

The proxy fleet was long-lived infrastructure created through CloudFormation and AMIs, including ASGs, NLBs, ACM, Route 53, and about 2000 proxies across about 13 regions [transcript L187-L208].

## Local Recreation Boundary

The local recreation substitutes SQLite for DynamoDB, Redis lists for SQS, JSON files for S3 context, and Docker containers for EC2/AMI infrastructure (synthesis). These substitutions keep the default development loop runnable without cloud credentials.
