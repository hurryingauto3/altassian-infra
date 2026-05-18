# Contributing

Thanks for your interest. This project is **spec-first**: nothing is implemented until a spec is in `Accepted` status, and no claim lands in a spec without a transcript citation. Read `CLAUDE.md` and `docs/specs/README.md` before you start.

## The contribution model

```
Idea ──▶  Issue (spec-gap or implementation)
          │
          ▼
       Branch: spec/NNN-slug   ─or─   impl/NNN-slug
          │
          ▼
       Pull request (template checklist)
          │
          ▼
       Review → merge
```

There are three kinds of contribution:

1. **Spec edits** — refining, expanding, or correcting one of the numbered specs in `docs/specs/`. Branch prefix `spec/`.
2. **Implementation** — writing the actual code for an Accepted spec. Branch prefix `impl/`. **Do not start implementation work on a Draft spec.**
3. **Docs / repo hygiene** — README, glossary, lint config, etc. Branch prefix `docs/`.

## The citation rule (non-negotiable)

Every concrete claim a spec makes about the system the speaker built must cite a line range from `transcript.txt`:

```markdown
The broker is a FastAPI application [transcript L103-L122].
```

Citation format:

- Range: `[transcript L103-L122]`
- Single line: `[transcript L99]`
- Multiple ranges: `[transcript L130-L140, L220-L230]`

If a claim has no transcript backing, it is either an `## Open question` or labelled `(synthesis)` inline:

```markdown
A retry on the SQS consumer is sensible (synthesis — not in transcript).
```

## Filing an issue

We provide three templates under `.github/ISSUE_TEMPLATE/`:

- **spec-gap** — "The transcript says X, the spec doesn't mention it."
- **implementation** — "I want to implement spec NNN. Here's my scope."
- **bug** — once code exists, this becomes meaningful.

Pick the one that fits; the template prompts you for the right context.

## Working on a spec

1. Find an item in `docs/specs/README.md` whose spec status is `Draft` or has an `## Open question` you can answer.
2. Open a `spec-gap` issue if your change is non-obvious — otherwise jump straight to a branch.
3. Branch: `git switch -c spec/NNN-short-slug` where `NNN` matches the spec number.
4. Edit the spec. Cite the transcript for every claim. Quote the speaker verbatim where their wording matters.
5. Update `CHANGELOG.md` under `[Unreleased]`.
6. If you're flipping a spec to `Accepted`, update both `docs/specs/README.md` and `CLAUDE.md` §2 to match.
7. Open a PR using the template.

## Working on implementation

1. Pick an `Accepted` spec.
2. Open an `implementation` issue describing your scope (subset of the spec, or all of it).
3. Branch: `git switch -c impl/NNN-short-slug`.
4. Code must follow the local-substitutes rule (no real cloud credentials in the default dev path).
5. Update both `CLAUDE.md` §2 and `docs/specs/README.md` impl-status column once your code lands.
6. Open a PR.

## Pull request expectations

The PR template includes a checklist. Every PR must:

- [ ] Link the spec it touches (or, for `docs/`, explain why)
- [ ] Keep transcript citations accurate for source-platform claims
- [ ] Update `CHANGELOG.md` under `[Unreleased]`
- [ ] Update `CLAUDE.md` §2 if status changed
- [ ] Include a `Signed-off-by:` trailer (DCO — see below)
- [ ] For implementation: include a `make demo` (or equivalent) that exercises the new code locally with no cloud deps

## DCO sign-off

We use the [Developer Certificate of Origin](https://developercertificate.org/). Add a sign-off line to each commit:

```
git commit -s -m "spec(002): clarify xDS transport options"
```

This appends `Signed-off-by: Your Name <email@example.com>`. By signing off, you assert the DCO. The text is short — read it before you sign.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/). Allowed types:

| Type        | Use for                                                |
| ----------- | ------------------------------------------------------ |
| `spec:`     | Changes inside `docs/specs/`                           |
| `docs:`     | Other documentation (`README.md`, `docs/*.md`, …)      |
| `feat:`     | New implementation code                                |
| `fix:`      | Bugfix in implementation code                          |
| `refactor:` | Implementation refactor without behaviour change        |
| `test:`     | Tests only                                             |
| `chore:`    | Tooling, CI, deps                                      |

Scope is the spec number when applicable:

```
spec(002): tighten xDS endpoint description
feat(001): add /v2/catalog endpoint
chore: bump uv to 0.5.x
```

## Code of Conduct

This project follows the [Contributor Covenant 2.1](CODE_OF_CONDUCT.md). By participating you agree to abide by it. Reports go to the email in that file.

## Licensing of contributions

By submitting a contribution you agree it is licensed under the Apache License 2.0 (see `LICENSE`). The DCO sign-off is your assertion that you have the right to make the contribution under that license.

## Questions

Open a [Discussion](../../discussions) or a `spec-gap` issue. For anything sensitive, see `SECURITY.md`.
