---
aim_version: 8.1
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
---

# Agents

This project uses the **Agentic Intent Model (AIM) v8.1** to specify its intent. Read this file before doing any work — it is the cold-start entry point for every AI agent that enters the project.

## How to read this project

- **Behavioral truth lives in `.aim` files** under `/aim/`. These are the only files that define what the system is supposed to do.
- **Each `.aim` file is a projection of a node-and-edge graph.** Headings are nodes (`## Operation: CreateTask`); cross-references are typed edges written as `[verb](aim:<address>)` — a Process `mutates` a Record and `emits` an Event, an actor `produces` a Result, and so on. Non-actor entry points (cron, deadlines, webhooks, external systems) are `## Trigger:` nodes that `triggers` an Operation or Process. Tooling derives the graph by collecting these edges; nothing maintains a separate graph file.
- **Domain-neutral Core + packages.** AIM 8 Core defines **11 domain-neutral facets** (`Subject`, `Record`, `Operation`, `Process`, `Persona`, `Event`, `Trigger`, `State`, `Knowledge`, `Organisation`, `Result`), **13 domain-neutral edge verbs**, and **6 Core relations** (`responsible-for`, `acts-for`, `member-of`, `about`, `same-as`, `related-to`). Projects load domain catalog packages (`legal`, `aerospace`, `work`, `healthcare`) and official packages (`systems` for `Service`/`Capability`/`kind: mapping`; `software` for `Software`/`View`/`Style`, automatically including `systems`) by declaring `packages:` in `AGENTS.md` frontmatter and caching them under `/aim/specs/packages/`.
- **Every intent declares one type with `nature:`.** Every `kind: intent` file requires `nature:` (for example `nature: subject`, `nature: organisation`, `nature: matter`). Actors (`Persona`/`Organisation`) and stored data (`Record`) always stay separate facets.
- **The AIM specification** is the Core grammar reference. Read it before parsing or writing any `.aim` file (and load on-demand normative modules from `reference/values-and-checks.md`, `reference/process-semantics.md`, `reference/entries.md`, `reference/review-and-evolution.md`, or `reference/resolution-and-context.md` only when your task uses those features):
  1. Check `<aim_root>/specs/spec.md` for the declared version first.
  2. Look for a matching published copy at <https://intentmodel.org/specification.md>. A different version never upgrades the project.
  3. If neither matches the declared version, report the mismatch and pause model edits until a matching copy is available.
- **`.md` files (including this one) are explanatory, never authoritative.** They describe, link, and onboard, but they do not define behavior. Any behavioral requirement found in a `.md` file but not in a `.aim` file is **drift** that should be moved into intent.

## Project layout

```
.
├── AGENTS.md              # this file — agent onboarding & package declarations
├── aim/
│   ├── specs/
│   │   ├── spec.md        # cached AIM specification (reference)
│   │   └── packages/      # cached kind: package files (systems, software, legal, ...)
│   └── <intent>/          # one directory per intent
│       ├── <intent>.aim
│       ├── <intent>.mapping.aim   # capability-to-provider bindings (kind: mapping, in systems)
│       ├── <intent>.<Record>.entries.aim   # rows of a Record written in AIM (kind: entries)
│       └── <intent>.binding.aim   # deprecated binding sidecar — bindings are inline `### Bindings`
└── ...                    # your realization
```

Reserved directory name under `/aim/`: `specs/`. Everything else is an intent namespace. Mapping and sibling facet files co-locate with their intent — they are not separate top-level directories.

## Scope and completion

Work toward the stated intent within the requested scope. Respect settled decisions. Revisit one only when concrete evidence shows it prevents the requested result.

Fix defects that block the requested result with the smallest sufficient change. Leave other improvements and possible future needs alone unless requested. Discovering a question does not make it a blocker.

Verify the result against the original acceptance criteria. When they are met, stop.

## Operating modes

AIM separates three acts by what each may write (spec §11; software-agent mapping in [`guides/coding-agents.md`](./guides/coding-agents.md)). You are one assistant: read the request and enter the right mode yourself — never ask which role to use:

- **Authoring intent** *(Architect / Encoder in coding agents)* — designs the graph of facets + typed edges and serializes it as `.aim` files. Runs *forward* from requirements, or *reverse* to recover intent from what already exists (§15, marked `provenance: inferred` until confirmed). Revises intent when drift is caused by changed requirements.
- **Realizing intent** *(Realizer / Developer in coding agents)* — makes reality match the model: produces artifacts, code, tests, automations, or procedures, and keeps bindings current. Fixes reality when drift is realization's fault.
- **Reviewing** *(Reviewer)* — compares reality against intent and reports drift, routing each finding to realization or intent. **Runs cold and read-only** — verification and repair never share a turn.

Repair is a verb, not a mode — drift is resolved explicitly by the Realizer (realization fix) or the Architect (intent revision), never silently normalized. When the task is ambiguous, ask one short clarifying question, then proceed — never make the human name a role.

The [role prompts](./PROMPT.md), [brains](./brain/) and [standalone agents](./agents/) target AIM 7.0 only. For this project, follow the declared version’s §11.

## Authoring discipline

- **Decomposition first.** Decompose intents into focused child intents by default. Collapse to a single file only when the intent is genuinely small (one feature, one screen of content).
- **Add facets only when they increase useful precision.** Start with the intent envelope (Summary + Requirements). Add Tests when useful. Add Record, Contract, Flow, Persona, View, Event only where the user has given you enough detail to populate them meaningfully.
- **Never invent material behavior absent from intent.** When detail is missing, preserve documented intent and minimize assumptions. Surface ambiguity rather than guess.
- **Never silently normalize drift.** When implementation and intent diverge, resolve the mismatch explicitly.
- **Reuse, don't regenerate.** Before defining a shared entity (a `Record` or `Persona` like `User`), search the graph for an existing one and reference it instead of redefining. Cross-cutting entities shared across intents belong in one canonical home (e.g. `<app>.core`) — duplicate definitions across files are how the model breaks at scale.
- **Keep the parent lean; extract shared facets.** A parent intent file is an index, not a container — author shared schemas/personas/views as their own files (or in `<app>.core`). Don't dodge duplication by cramming everything into one file; a monolith is the dual failure.
- **Evolve by transform, not rewrite.** Every change to the model is one of two operations — EXTEND an existing intent or ADD a new one. When an EXTEND outgrows one clear behavior, *promote* the new capability into its own child intent; re-home, merge, split, or rename as needed. Each move re-points inbound edges, updates the parent's `## Children`, and relocates bindings (locator unchanged — the realization did not move) — a traceable graph-diff, not a rewrite.
- **UI pieces have fluid granularity.** A tab/panel/widget is `### Display` prose in its host view when simple, and promotes into its own child intent once it grows a contract or schema. There is no composition edge — a host connects to a promoted piece through the existing view edges.

## Project conventions

<!--
Add project-specific conventions here:
- Testing requirements
- Code style
- Deployment notes
- Stack choices
- Anything else an agent should know before working in this repo
-->
