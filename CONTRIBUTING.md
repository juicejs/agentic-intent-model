# Contributing

This repository contains the **AIM language specification**, packages, examples, tooling and the public MCP interface specification. The hosted service and website are maintained separately.

## What lives here

- `specification.md` — the authoritative AIM Core specification
- `packages/` — official extensions (`systems`, `software`), starter domain packages (`legal`, `aerospace`, `work`, `healthcare`), and `index.json`
- `reference/` — on-demand normative modules, diagnostics, and version history
- `guides/` — advice on shaping a model and coding-agent role mapping; no rule of the language lives there
- `proposals/` — design proposals
- `examples/` — conformance example `.aim` contexts
- `agents/`, `brain/`, `PROMPT.md`, `AGENTS.md`, `GEMINI.md` — agent onboarding and Amy integrations
- `context-server/` — the [MCP interface specification](context-server/PROTOCOL.md), [connection guide](context-server/README.md) and optional Claude Code client. Run `node --test context-server/test/hooks.test.mjs` to test the client offline.

## Proposing spec changes

1. Open an issue describing the problem the change solves.
2. For accepted changes, edit `specification.md`. Keep section cross-references (`§N.M`) consistent, and add the version to `reference/versions.md`.
3. If the change affects authoring, update the personas (`agents/`, `brain/`) and `PROMPT.md` to match.
4. Add or update a conformance example under `examples/` so the change is demonstrated.
5. Open a pull request.

## Examples

Examples must be valid against the current spec: correct frontmatter (`aim`, `kind`), typed edges that resolve, no orphan nodes or dangling references. Keep them small and focused — one component per example. Run `python3 examples/check.py` for the seven models in §2 and `python3 -m unittest discover -s examples` for regression tests. Keep §4 excerpts in sync with their source facets.
