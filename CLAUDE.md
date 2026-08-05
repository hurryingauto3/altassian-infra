# CLAUDE.md

This file orients Claude Code (or any LLM-driven contributor) to the repository. Read it first.

## 1. What this is

`altassian-infra` is a **spec-first open-source recreation** of an Atlassian-style edge / load-balancing platform, derived from a 38-minute retrospective video by a former Atlassian engineer ("Mr. Buzzoni"). The source materials live in this repo: `transcript.txt` is the cleaned transcript, and the source `*.mp4` and `audio.wav` are local-only (`.gitignore`d).

The speaker built five distinct systems over ~8 years at Atlassian. This repo decomposes them into numbered specs in `docs/specs/` and will eventually grow a runnable docker-compose recreation alongside.

## 2. Status — at a glance

| Spec | Component                          | Spec status | Impl status |
| ---- | ---------------------------------- | ----------- | ----------- |
| 001  | Open Service Broker                | Implemented | Done        |
| 002  | Envoy control plane (Sovereign)    | Draft       | Not started |
| 003  | Envoy proxy fleet                  | Draft       | Not started |
| 004  | AMI build pipeline                 | Draft       | Not started |
| 005  | CloudFormation infrastructure      | Draft       | Not started |
| 006  | Auth sidecar (Rust, ext_authz)     | Draft       | Not started |
| 007  | Authz sidecar                      | Draft       | Not started |
| 008  | Rate-limit sidecar                 | Draft       | Not started |
| 009  | Observability agent                | Draft       | Not started |
| 010  | Edge concerns (cross-cutting)      | Draft       | Not started |
| 011  | CLI tooling                        | Draft       | Not started |
| 012  | Local dev environment              | Draft       | Not started |

Mirror of `docs/specs/README.md`. When you change a status, update **both** files.

## 3. Repository layout

```
.
├── CLAUDE.md                 ← you are here
├── README.md                 Human entry point
├── LICENSE                   Apache-2.0
├── CONTRIBUTING.md           How to propose specs, implement, review
├── CODE_OF_CONDUCT.md        Contributor Covenant 2.1
├── SECURITY.md               Reporting policy + non-affiliation statement
├── CHANGELOG.md              Keep a Changelog
├── SPEC.md                   Historical sketch (kept for context)
├── transcript.txt            ★ Source of truth for every spec claim
├── transcript.srt / .vtt     Timestamped variants
├── docs/
│   ├── transcript.md         Chapterised reading copy
│   ├── architecture.md       Top-level diagram + narrative
│   ├── glossary.md           OSB, xDS, ADS, ASG, AMI, NLB, ACM, ext_authz, ext_proc
│   ├── lessons.md            Non-technical takeaways (maintenance, churn, mentoring)
│   └── specs/
│       ├── README.md         Spec index + status table
│       └── 001-…-012-*.md    Twelve numbered component specs
└── .github/                  Issue templates, PR template
```

## 4. How specs are written — the rules

Every spec at `docs/specs/NNN-*.md` follows the template at the bottom of `docs/specs/README.md`. Three rules are inviolable:

1. **Citation rule.** Every concrete claim about what the speaker said or built must be backed by an inline citation in the form `[transcript L130-L185]`.
2. **No invented requirements.** If a detail is not in the transcript, mark it explicitly — either as an `## Open question` or label it `(synthesis)` next to the claim. Don't quietly extrapolate.
3. **Quote, don't paraphrase, when capturing the speaker's words.** Use a `> ` block-quote with the line range immediately after.

## 5. How implementation will work (future)

When implementation begins, each spec graduates to its own subdirectory at the repo root (e.g. `broker/`, `controlplane/`, `sidecars/auth/`). One PR = one spec implementation. The PR description must link the spec and check off the PR template boxes.

Local-substitutes are explicit in each spec (e.g. SQLite for DynamoDB, Redis-list for SQS, a Dockerfile for the AMI). The default `docker compose up` path must never require real cloud credentials.

## 6. Tooling expectations

When a spec is implemented, pin the toolchain in the spec's `## Dependencies` section. Defaults across the repo:

- Python 3.12, managed with `uv`
- Rust stable (current MSRV: latest stable at time of implementation), `cargo`
- Node 22 (only used if docs or frontend tooling is added later, not runtime)
- `docker compose` v2+
- `pre-commit` for local hooks (added once implementation lands)

A repo-wide `.tool-versions` file (mise / asdf compatible) will appear with the first implementation PR.

## 7. Conventions

- **Commits**: [Conventional Commits](https://www.conventionalcommits.org/) — `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `spec:` (custom — for spec-only changes).
- **Branches**: `spec/NNN-slug` for spec changes; `impl/NNN-slug` for implementation; `docs/slug` for everything else.
- **Versioning**: [Semantic Versioning 2.0](https://semver.org). Pre-1.0 while in spec/impl-buildup phase.
- **Changelog**: [Keep a Changelog](https://keepachangelog.com). Every PR updates `CHANGELOG.md` under `[Unreleased]`.
- **Citation form**: `[transcript L130-L185]`. Single line: `[transcript L130]`. Multiple ranges: `[transcript L130-L140, L220-L230]`.

## 8. What NOT to do

- Don't invent endpoints, data fields, or behaviour the transcript doesn't mention without marking them `(synthesis)`.
- Don't promise production quality anywhere. This is a learning recreation. The threat-model statement lives in `SECURITY.md`.
- Don't add a real cloud dependency to the default dev path. Local substitutes only.
- Don't paraphrase the speaker. Block-quote, with line numbers.
- Don't remove transcript citations from specs. If a claim cannot be cited, mark it as synthesis or an open question.
- Don't push to `main` directly. PRs only.

## 9. Quick orientation commands

```bash
# Show every transcript citation anywhere in the repo
rg --no-heading 'L[0-9]+(-L[0-9]+)?' docs/

# Spec index
cat docs/specs/README.md

# Verify the cited ranges in a single spec actually resolve
grep -oE 'L[0-9]+-L[0-9]+' docs/specs/001-open-service-broker.md \
  | while read r; do s=${r#L}; s=${s%-*}; e=${r##*-L}; \
      sed -n "${s},${e}p" transcript.txt | head -1; done
```

## 10. Acknowledgements

- **Mr. Buzzoni** — the speaker in the source video. The retrospective was unusually candid and the explicit "go ahead and recreate it" invitation made this repo possible.
- **[cetanu/sovereign](https://github.com/cetanu/sovereign)** — the real Envoy control plane the speaker open-sourced while at Atlassian. Spec 002 stays close to its public design.

## Trademark / non-affiliation

Atlassian, Jira, Confluence, Bitbucket, and Statuspage are trademarks of Atlassian Pty Ltd. This repository is **not** affiliated with, endorsed by, or sponsored by Atlassian. The repo name `altassian-infra` is a deliberate misspelling for that reason. See `SECURITY.md`.
