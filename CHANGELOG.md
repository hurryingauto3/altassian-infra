# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial repository scaffolding: `LICENSE` (Apache-2.0), `README.md`, `CLAUDE.md`,
  `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.editorconfig`, `.gitignore`.
- `.github/` issue + PR templates.
- `docs/transcript.md`, `docs/architecture.md`, `docs/glossary.md`, `docs/lessons.md`.
- `docs/specs/` with the spec index and twelve component specs (001–012), each
  citing transcript line ranges from `transcript.txt`.
- Source-of-truth `transcript.txt` produced from the source video via
  `whisper.cpp` (`ggml-large-v3` model) with VAD enabled to suppress hallucination
  loops common on long-form audio.

[Unreleased]: CHANGELOG.md
