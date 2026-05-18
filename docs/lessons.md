# Lessons

The transcript is not only a system sketch. It also includes operational and team lessons that should shape the implementation specs.

## Maintenance Is The Hard Part

The speaker says building is easier than changing a system safely over time. Churn, coupling, onboarding, and repeated maintenance become major forces as people and requirements change [transcript L361-L395].

Implication for this repo: specs should name operational boundaries, expected failure modes, and local-debug hooks before implementation begins (synthesis).

## Onboarding And Debugging Matter

The speaker calls out the need to train people on how systems work, how to contribute, how to debug them, what log messages mean, and which metrics to inspect [transcript L361-L374].

Implication for this repo: every implementation should include a local demo path and enough observability to show requests, rendered configuration, and provisioning state (synthesis).

## Edge Platforms Centralize Responsibility

The platform reduced duplicated work across backend services by handling concerns at the proxy layer: authentication, authorization, DDoS protection, rate limiting, and access logs [transcript L293-L318].

Implication for this repo: cross-cutting features should be specified as shared edge behavior rather than repeated backend behavior (synthesis).

## Mentoring Is Different From Explaining

The speaker distinguishes explaining complex systems from mentoring someone through ambiguous work, and describes the difficulty of choosing how much help to give [transcript L402-L439].

Implication for this repo: contribution docs should make the next useful action obvious for newcomers without requiring maintainers to narrate every step (synthesis).
