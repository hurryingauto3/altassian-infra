# altassian-infra

> An open-source recreation of the Atlassian-style edge / centralized load-balancing platform described in a 38-minute retrospective video by a former Atlassian platform engineer.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Status: spec-only](https://img.shields.io/badge/status-spec--only-orange)](docs/specs/README.md)
[![Specs: 12](https://img.shields.io/badge/specs-12-informational)](docs/specs/README.md)

## What is this?

The source material is a single video by an ex-Atlassian engineer ("Mr. Buzzoni") who spent eight years building what is essentially Atlassian's edge platform — a self-service load balancer, an Envoy control plane (he open-sourced his real one as [`cetanu/sovereign`](https://github.com/cetanu/sovereign)), an Envoy fleet across ~13 regions, a Packer/SaltStack AMI pipeline, and a set of sidecars (auth in Rust, plus authz and rate-limit from other teams). The video ends with him inviting viewers to recreate it.

This repository is that recreation, **spec-first**. Every system the speaker describes lives in its own numbered spec under [`docs/specs/`](docs/specs/), with verbatim transcript citations so nothing drifts away from what he actually said.

## Status

🟧 **Spec phase.** No implementation code yet. The [spec index](docs/specs/README.md) tracks which components are Drafted vs Accepted vs Implemented. As of the initial commit, all 12 specs are Drafted.

## Source of truth

- [`transcript.txt`](transcript.txt) — produced with `whisper.cpp` (`ggml-large-v3` + Silero VAD, no carried context) from the source video. **Every spec cites line ranges from this file.**
- [`docs/transcript.md`](docs/transcript.md) — the same content, chapterised for human reading.

## Quickstart (reading)

```bash
# Read the architecture overview
$ less docs/architecture.md

# Skim every spec's status
$ less docs/specs/README.md

# Pick a spec
$ less docs/specs/001-open-service-broker.md
```

## Quickstart (contributing)

```bash
# 1. Find a Draft spec in the index
# 2. Open a branch: spec/NNN-slug  (for spec edits) or impl/NNN-slug  (for implementation)
# 3. Cite transcript line ranges for every claim:  [transcript L130-L185]
# 4. Open a PR with the template's checklist completed
```

Full guidelines in [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Repository layout

```
.
├── CLAUDE.md                 Claude Code init file — read this if you're an agent
├── README.md                 You are here
├── LICENSE                   Apache-2.0
├── CONTRIBUTING.md           Spec-first contribution workflow
├── CODE_OF_CONDUCT.md        Contributor Covenant 2.1
├── SECURITY.md               Reporting policy + threat-model boundary
├── CHANGELOG.md              Keep a Changelog
├── SPEC.md                   Historical sketch — superseded by docs/specs/
├── transcript.txt            Source-of-truth transcript
├── transcript.{srt,vtt}      Timestamped variants
├── docs/
│   ├── architecture.md       Top-level system diagram and narrative
│   ├── glossary.md           Acronyms the speaker uses (OSB, xDS, ASG, …)
│   ├── lessons.md            Non-technical takeaways from the retrospective
│   ├── transcript.md         Chapterised version of transcript.txt
│   └── specs/
│       ├── README.md         Spec index + status table
│       └── 001-…-012-*.md    Numbered component specs
└── .github/                  Issue templates, PR template
```

(Local artefacts not checked in: `*.mp4`, `audio.wav`, and `models/` — see `.gitignore`.)

## Why "altassian-infra"?

It is a deliberate misspelling. The repository **is not** affiliated with, endorsed by, or sponsored by Atlassian Pty Ltd. The name marks distance from the trademark while staying easy to recognise. See [`SECURITY.md`](SECURITY.md) for the trademark / non-affiliation statement.

## Acknowledgements

- **Mr. Buzzoni**, the speaker in the source video, for an unusually candid technical retrospective and an explicit invitation to recreate the systems.
- [`cetanu/sovereign`](https://github.com/cetanu/sovereign) — the real open-source Envoy control plane the speaker built at Atlassian. Spec 002 draws heavily on its public surface.
- The Envoy, FastAPI, and Open Service Broker API communities for the upstream specs and libraries this recreation rests on.

## License

[Apache License 2.0](LICENSE). See the file for the full text.
