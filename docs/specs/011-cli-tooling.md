# 011 — CLI Tooling

- Status: Draft
- Owner: (TBD)
- Transcript ref: n/a — synthesis
- Depends on: 001, 002, 012
- Local-only: yes

## Summary

A developer CLI (`altctl`) that wraps the local recreation: provisioning against the
broker (spec 001), introspecting the Envoy control plane (spec 002), and generating
traffic against the local stack (spec 012).

**This spec is almost entirely synthesis.** The transcript describes *no* CLI. At
Atlassian the developer interface was configuration files committed to version control
and uploaded by a build server, **not** a CLI [transcript L91-L93]. This spec exists only
to give the local recreation an ergonomic, scriptable front door equivalent to that
config-file-driven workflow — every requirement below is `(synthesis)` unless it cites the
transcript for context.

## Transcript Evidence

There is **no transcript basis for a CLI.** The synthesis rationale is the developer
interaction the speaker *does* describe — a client submitting a provisioning request and
polling for completion:

> The client would say, hey, please provision something for me. And the web worker
> wouldn't do it itself. ... So the client's polling continuously to say, is it ready? Is
> it ready? When it is completed, the worker writes it to the database, the web server
> checks the status and then responds
>
> [transcript L113-L120]

And the actual Atlassian developer interface, which this CLI is a *local ergonomic
substitute* for (not a recreation of):

> In the Atlassian case, it was all through configuration files that were committed to
> version control. And then those would be uploaded during, uploaded from a build server
> to deploy a service.
>
> [transcript L91-L93]

The CLI therefore models the *client role* in the broker poll loop [transcript L113-L120]
and substitutes for the *config-file-to-build-server* path [transcript L91-L93]. No CLI,
commands, or flags are claimed from the transcript.

## Goals (all synthesis)

- One binary/entrypoint to provision a load-balancing service against the local broker,
  poll status, and tear down — modeling the client poll loop [transcript L113-L120].
- Introspect the control plane: list rendered Envoy resources (clusters/routes/listeners)
  and the active context.
- Generate traffic against the local Envoy so the edge concerns (spec 010) can be
  observed end-to-end.
- Scriptable: deterministic exit codes, `--json` output, env-var configuration — usable
  in CI and demos.
- Zero cloud credentials; talks only to the local compose stack (spec 012).

## Non-Goals

- Not a recreation of Atlassian's internal deployment tooling or the config-file/
  build-server workflow [transcript L91-L93] — only a local ergonomic equivalent.
- No auth to a remote control plane / no production endpoints.
- No TUI/interactive prompts in the default path (scriptable first).
- No packaging/publishing to a registry in v1 (run via `uv run`).

## Architecture

Each command maps to exactly one local service.

```mermaid
flowchart LR
  user(["developer / CI"])
  cli["altctl (Python 3.12 + Typer)"]
  broker["Open Service Broker (001)\nHTTP API"]
  cp["Envoy control plane (002)\nxDS / introspection"]
  envoy["Envoy proxy (003) via local stack (012)"]

  user --> cli
  cli -->|"svc provision / status / deprovision"| broker
  cli -->|"cp resources / cp context"| cp
  cli -->|"traffic send"| envoy
```

The CLI holds no state; it is a thin, typed HTTP client + a small traffic generator. All
durable state lives in the broker (spec 001).

## Public Interface (full surface — all synthesis)

Top-level: `altctl [--endpoint-broker URL] [--endpoint-cp URL] [--json] [-v] <group> <cmd>`

| Command                          | Calls            | Description                                                       |
| -------------------------------- | ---------------- | ----------------------------------------------------------------- |
| `altctl svc catalog`             | broker (001)     | List services/plans from the OSB catalog endpoint                 |
| `altctl svc provision <name>`    | broker (001)     | Submit a provisioning request; `--wait` polls until done [L113-L120] |
| `altctl svc status <id>`         | broker (001)     | Poll a provisioning task's state                                  |
| `altctl svc deprovision <id>`    | broker (001)     | Tear down a provisioned service                                   |
| `altctl svc list`                | broker (001)     | List provisioned services / local state                           |
| `altctl cp resources`            | control plane (002) | Dump rendered Envoy clusters/routes/listeners                  |
| `altctl cp context`              | control plane (002) | Show the active template context                                |
| `altctl cp diff`                 | control plane (002) | Diff rendered config before/after a provision (synthesis)        |
| `altctl traffic send <url>`      | Envoy (012)      | Fire N requests (`--count`, `--concurrency`, `--rps`)             |
| `altctl traffic check`           | Envoy (012)      | One probe request; assert status/headers for acceptance tests    |
| `altctl doctor`                  | all              | Health-check broker, control plane, Envoy reachability           |

Common flags: `--wait`, `--timeout SECONDS`, `--poll-interval SECONDS`, `--json`,
`--quiet`, `--verbose`.

**Exit codes (synthesis, stable contract):**

| Code | Meaning                                          |
| ---- | ------------------------------------------------ |
| 0    | Success                                          |
| 1    | Generic runtime error                            |
| 2    | Usage / invalid arguments (Typer/Click default)  |
| 3    | Target service unreachable (broker/cp/Envoy)     |
| 4    | Provisioning failed (broker returned error state) [L120-L121] |
| 5    | Timeout while waiting/polling                     |
| 6    | Traffic assertion failed (`traffic check`)        |

**Environment-variable contract (synthesis):**

| Variable             | Default                  | Purpose                          |
| -------------------- | ------------------------ | -------------------------------- |
| `ALTCTL_BROKER_URL`  | `http://localhost:8080`  | Broker base URL                  |
| `ALTCTL_CP_URL`      | `http://localhost:8081`  | Control-plane base URL           |
| `ALTCTL_ENVOY_URL`   | `http://localhost:10000` | Local Envoy listener for traffic |
| `ALTCTL_TIMEOUT`     | `60`                     | Default poll/op timeout (s)      |
| `ALTCTL_OUTPUT`      | `text`                   | `text` \| `json`                 |
| `ALTCTL_CONFIG`      | `~/.config/altctl.toml`  | Optional config file path        |

Flags override env vars; env vars override the config file.

## Data Model (synthesis)

Optional config file `~/.config/altctl.toml`:

```toml
[endpoints]
broker = "http://localhost:8080"
control_plane = "http://localhost:8081"
envoy  = "http://localhost:10000"

[defaults]
timeout = 60
poll_interval = 2
output = "text"        # text | json
```

`svc provision` request body and `svc status` response shapes are owned by spec 001 (OSB);
the CLI serializes/deserializes them and adds no fields of its own.

## Configuration

- Resolution order: CLI flag → env var → config file → built-in default.
- No secrets required (local stack only). If spec 001 later adds local auth, a
  `ALTCTL_TOKEN` env var is the reserved name (synthesis).

## Local Substitutes

| Production (transcript)                                            | Local substitute                                       |
| ------------------------------------------------------------------ | ------------------------------------------------------ |
| Config files committed to VCS, uploaded by a build server [L91-L93] | `altctl svc provision` against the local broker        |
| Client polling the broker for completion [L113-L120]               | `altctl svc provision --wait` / `altctl svc status`    |
| Real customer traffic through the edge [L297-L307]                  | `altctl traffic send` against local Envoy              |

## Implementation Plan

**Language choice: Python 3.12 + `uv` + Typer.** Justification:

- CLAUDE.md §6 fixes the repo default to **Python 3.12 managed with `uv`**; the broker
  (spec 001) and control plane (spec 002) are FastAPI/Python [transcript L99-L111,
  L153-L159], so the CLI shares HTTP-client/model code and the same toolchain — no second
  language runtime.
- Typer is the idiomatic typed-CLI framework for this stack (type-hint driven, Click
  under the hood, auto `--help`, stable exit-code semantics via Click). Go + Cobra would
  add a separate toolchain and duplicate the broker's request/response models for no
  benefit in a local-only dev CLI.

Phased, file-level:

1. **Phase 1 — skeleton.** `cli/pyproject.toml` (uv project, deps: `typer`, `httpx`),
   `cli/altctl/__init__.py`, `cli/altctl/main.py` (Typer app + global options),
   `cli/altctl/config.py` (flag→env→file resolution), `cli/altctl/exit_codes.py`.
2. **Phase 2 — broker group.** `cli/altctl/commands/svc.py`: `catalog`, `provision`
   (`--wait` poll loop modeling [transcript L113-L120]), `status`, `deprovision`, `list`;
   `cli/altctl/clients/broker.py` (httpx client).
3. **Phase 3 — control-plane group.** `cli/altctl/commands/cp.py`: `resources`,
   `context`, `diff`; `cli/altctl/clients/controlplane.py`.
4. **Phase 4 — traffic group.** `cli/altctl/commands/traffic.py`: `send`
   (count/concurrency/rps via `httpx` + asyncio), `check` (assertion → exit code 6).
5. **Phase 5 — `doctor` + `--json`.** Health checks; uniform JSON renderer honoring
   `ALTCTL_OUTPUT`.
6. **Phase 6 — tests + compose integration (spec 012).** Run `altctl doctor` in the
   compose smoke test.

Pin `typer` and `httpx` exactly in this spec's `## Dependencies` at implementation time
(Typer requires Python ≥3.10; repo default is 3.12).

`cli/` layout:

```
cli/
  pyproject.toml
  altctl/
    main.py            # Typer app, global flags
    config.py          # resolution: flag > env > file > default
    exit_codes.py
    clients/
      broker.py
      controlplane.py
    commands/
      svc.py
      cp.py
      traffic.py
```

## Testing & Acceptance Criteria

- `uv run altctl doctor` against `docker compose up` reports broker, control plane, and
  Envoy reachable; exit 0.
- `uv run altctl svc provision demo --wait` provisions and polls to completion (exit 0);
  a forced broker error yields exit 4 [transcript L120-L121].
- `altctl cp resources --json` returns valid JSON of Envoy clusters/routes/listeners.
- `altctl traffic check $ALTCTL_ENVOY_URL --expect-status 200` exits 0; mismatch exits 6.
- Unreachable target exits 3; exceeded `--timeout` exits 5.
- All commands run with zero cloud credentials.

## Operational Concerns

- The CLI is a dev convenience; it must never become a hidden second source of truth —
  broker (001) owns state. Echoes the speaker's churn/coupling caution
  [transcript L380-L392]; keep command modules thin and client code shared with 001/002.
- Poll loops must respect `--timeout` to avoid hanging CI.
- `--json` output is a stable contract once published (treat changes as breaking).

## Dependencies

- **001 — Open Service Broker**: `svc *` commands target its HTTP API; request/response
  shapes owned there [transcript L113-L122].
- **002 — Envoy control plane**: `cp *` commands introspect rendered resources/context
  [transcript L153-L166].
- **012 — Local dev environment**: provides the compose stack the CLI talks to; `doctor`
  is part of its smoke test.
- External: Typer, httpx (pinned at implementation), `uv`, Python 3.12 (CLAUDE.md §6).

## Open Questions

- Does the broker (spec 001) expose a stable status/poll contract the CLI can depend on,
  or must the CLI define it (and risk drift)?
- Does the control plane (spec 002) offer an introspection endpoint for rendered
  resources, or must the CLI read xDS directly?
- Is a config file warranted for v1, or are env vars + flags sufficient?
- Should `traffic send` be a real load tool or a thin loop only? (Default: thin loop;
  heavy load testing out of scope.)

## References

- Typer (chosen framework): https://typer.tiangolo.com/
- Typer release notes (version pin source): https://typer.tiangolo.com/release-notes/
- Typer on PyPI: https://pypi.org/project/typer/
- uv (Python toolchain, CLAUDE.md §6 default): https://docs.astral.sh/uv/
- httpx (HTTP client): https://www.python-httpx.org/
- Cobra (Go alternative, considered and rejected): https://cobra.dev/
