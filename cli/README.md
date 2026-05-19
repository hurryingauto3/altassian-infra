# `cli/` — Developer CLI

Spec: [`docs/specs/011-cli-tooling.md`](../docs/specs/011-cli-tooling.md)

Status: **Scaffolded — implementation pending.**

A local dev CLI that wraps broker provisioning (spec 001), control-plane
introspection (spec 002), and traffic generation against the compose stack
(spec 012). Per spec 011: **Python 3.12 + uv + Typer** — same toolchain as
the broker and control plane.

> This spec is synthesis. The transcript does not describe a CLI; it is
> documented as a quality-of-life addition for contributors working against
> the local stack.

## Planned layout

```
cli/
├── pyproject.toml
├── src/altassian_cli/
│   ├── __init__.py
│   ├── main.py             # Typer app
│   ├── broker.py           # provision / status / list
│   ├── controlplane.py     # show / dump-resources
│   └── traffic.py          # generate / replay
├── tests/
└── README.md
```

See the spec for the full command surface, flags, and exit-code contract.
