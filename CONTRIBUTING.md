# Contributing

This repository is the **AIM language specification** and its reference material — nothing else. Tooling, the package catalog, and publishing live in separate repositories.

## What lives here

- `specification.md` — the authoritative AIM language spec
- `reference/` — kept beside the spec: the version history, the list of diagnostics and their stable codes
- `guides/` — advice on shaping a model; no rule of the language lives there
- `proposals/` — the proposal behind each version, citing the section numbers of its own version
- `examples/` — conformance example `.aim` files
- `agents/`, `brain/`, `PROMPT.md` — role personas and prompt templates
- `AGENTS.md` — the reference project-bootstrap file
- `site/` — builds <https://intentmodel.org> from the files above; it holds no text of the language

## Proposing spec changes

1. Open an issue describing the problem the change solves.
2. For accepted changes, edit `specification.md`. Keep section cross-references (`§N.M`) consistent, and add the version to `reference/versions.md`.
3. If the change affects authoring, update the personas (`agents/`, `brain/`) and `PROMPT.md` to match.
4. Add or update a conformance example under `examples/` so the change is demonstrated.
5. Open a pull request.

## Examples

Examples must be valid against the current spec: correct frontmatter (`aim`, `kind`), typed edges that resolve, no orphan nodes or dangling references. Keep them small and focused — one component per example. `python3 examples/check.py` checks the five whole models the specification shows in §2; a change to one of them is a change to that section.
