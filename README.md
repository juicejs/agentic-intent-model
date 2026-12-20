# Agentic Intent Model (AIM) v8.1

AIM is an open, checkable model of intent. It connects what people want to achieve with the knowledge, commitments and actions needed to achieve it. People and AI agents work from the same model. Agents can manage the detail while people retain authority over what is intended, permitted and required.

You can keep a [personal diary](./examples/diary/), describe how a team [handles expense claims](./examples/claims/), or specify when a [review agent](./examples/pr-review/) must wait for a human decision. Each model lives in plain Markdown files with the `.aim` extension.

AIM has been in production since February 2026. Across two industries, 30 people use it to build and manage 60+ applications every month.

[8.1 specification](https://github.com/juicejs/application-intent-model/blob/8d3555fb37a0ba2e8c0413bb453fedc48401f811/specification.md) · [8.2 working draft](./specification.md) · [Reference](./reference/) · [Packages](./packages/) · [Example models](./examples/)

---

## Examples, drawn from their own words

Every AIM model draws itself: these pictures come straight from the `.aim` files in [`examples/`](examples/), nothing drawn by hand.

### An agent skill: pull request review

> Review opened pull requests only after CI is green. Audit the diff against our shared team standards, cite exact files and lines, wait for a maintainer on auth, billing, or migration changes, and post a structured summary without silently merging.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/pr-review-dark.svg">
  <img src="docs/pictures/pr-review-light.svg" alt="Relation graph of the pull request review skill: its operations, decisions, knowledge and requirements.">
</picture>

[The model](examples/pr-review/) · [Explore it on intentmodel.org](https://intentmodel.org/registry/reference/pr-review/)

### A legal matter: a lease dispute

> We are defending a tenant against an early lease termination. Keep every exhibit unaltered with its file fingerprint, cite Swiss civil procedure rules, draft the reply brief, and alert the partner if 20 days pass after service without a filing.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/legal-dark.svg">
  <img src="docs/pictures/legal-light.svg" alt="Relation graph of the lease dispute matter: exhibits, rules, the reply brief and the deadline alert.">
</picture>

[The model](examples/legal/) · [Explore it on intentmodel.org](https://intentmodel.org/registry/reference/legal/)

### A business process: expense claims

> An employee submits an expense claim with lines and receipts. An approver has five working days to approve or return another employee’s claim. Finance pays approved claims and escalates overdue decisions.

[Try the local AIM 8.2 walkthrough](./examples/claims_demo/). Shorten the deadline to three working days, decide a claim on day four and see what the evidence shows.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/claims-workflow-dark.svg">
  <img src="docs/pictures/claims-workflow-light.svg" alt="Workflow of the expense claims model: the employee submits, the approver decides, finance pays.">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/claims-lifecycle-dark.svg">
  <img src="docs/pictures/claims-lifecycle-light.svg" alt="Lifecycle of an expense claim: its four states and the operation behind each move.">
</picture>

[The model](examples/claims/) · [Explore it on intentmodel.org](https://intentmodel.org/registry/reference/claims/)

**Try the 8.2 draft.** [Review a change across 500 branches](./examples/branch-review/). Generate two claims models and see whether a reviewer can explain the consequences to the owner in a few sentences.

### A team working on expense claims

The team shares one model through the hosted AIM Server on intentmodel.org. Ana's agent adds the claim record, Ben's adds the approval step, and Cleo's records why late payments matter. Each agent hears about the others' changes.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/team-dark.svg">
  <img src="docs/pictures/team-light.svg" alt="Three agents link the claim record, approval step and reason for the policy in one expense claims model.">
</picture>

[How sharing works](context-server/README.md#tell-a-running-agent)

---

## What's new in AIM 8

**The Core specification** defines the language. Five [normative modules](./reference/) cover values and checks, processes, entries, review and evolution, and graph resolution and context.

**Domain-neutral Core.** The current 8.1 release has 11 facets, 13 edge verbs and 6 relations. The [8.2 draft](./specification.md#45-persona-and-agent) adds a twelfth facet, `Agent`, for autonomous actors. `Persona` remains human.

**Static Package Registry (`kind: package`).** Load only the packages your field needs in `AGENTS.md`: official extensions [`systems`](./packages/systems.aim) and [`software`](./packages/software.aim), plus flat 1-step domain packages ([`legal`](./packages/legal.aim), [`aerospace`](./packages/aerospace.aim), [`work`](./packages/work.aim), [`healthcare`](./packages/healthcare.aim)) with Core fallback for declared origins and a compact machine index at [`packages/index.json`](./packages/index.json) (§4.12).

**One declared type.** Every intent is a promoted facet with a required `nature:` (§4.0, §16). Actors (`Persona`, `Organisation`) and stored data (`Record`) always stay separate facets.

**No coding lens.** Software-team job titles left the specification in favor of §11's three domain-neutral acts (**authoring intent**, **realizing intent**, **reviewing**). Software coding-agent conventions live in [`guides/coding-agents.md`](./guides/coding-agents.md).

*(Earlier release history lives in [`reference/versions.md`](./reference/versions.md).)*

---

## Why AIM

- **Keep decisions traceable.** A requirement can cite the meeting entry, policy or event behind it (§3).
- **Distinguish proposals from decisions.** An agent marks its suggestions in entries so readers can see what still needs confirmation (§6).
- **See what a change affects.** Follow a requirement to the operations that claim to meet it, then to the records they read or change (§5, §8–9).
- **Check what happens in practice.** Bindings point an independent reviewer to the code, documents or procedures to compare with the intent (§11–12).

---

## File format at a glance

```markdown
---
aim: matter_41
kind: intent
nature: matter
---

# Lease Dispute — Müller vs. Berg AG

## Summary

Defending the tenant against an early lease termination notice.

## Requirements

- **ON-TIME** — The reply brief is filed within 20 days of service — from [matter_41#Regulation:ZPO]

## Operation: FileReply

### Summary

Counsel submits the signed reply brief to the court.

### Ensures

- The court receives the reply — [satisfies](aim:matter_41#Requirements[ON-TIME])
- Filing is recorded — [emits](aim:matter_41#Event:ReplyFiled)
```

Every `[verb](aim:<address>)` token is a typed edge (`Operation:FileReply → emits → Event:ReplyFiled`, `→ satisfies → Requirements[ON-TIME]`). Collect those tokens across files and you get the full relation graph, flowcharts, and coverage charts automatically.

The specification includes these example models.

- [examples/pr-review/](./examples/pr-review/) — a **Pull Request Review agent skill** written in pure AIM Core (why structured intent beats a 180-line prose `SKILL.md`).
- [examples/legal/](./examples/legal/) — a fictional lease dispute (`legal` package) with fingerprinted sample exhibits, filings, and a statutory deadline.
- [examples/nasa/](./examples/nasa/) — a 14-intent Artemis III mission tree (`aerospace` + `software` packages) with 8-step launch countdown, lifecycle gates, anomaly resolution, and mission control software.
- [examples/claims/](./examples/claims/), [board/](./examples/board/), [scheduling/](./examples/scheduling/), [incidents/](./examples/incidents/), and [diary/](./examples/diary/) — five focused AIM 8.1 models.

Run `python3 examples/check.py` for the seven models listed in [§2](./specification.md#2-whole-models), including legal and NASA. It checks data, requirements, relations, local package declarations and selected work links. Passing these checks does not prove that the requirements are met.

For the 8.2 preview, run `python3 examples/check.py --against OLD NEW` with two project directories. The checker groups [shared requirement changes](./reference/review-and-evolution.md#shared-requirement-impact-82) and flags changes to cited sources for requirements with the same intent and label in both versions. Add `--details` to see affected local nodes and declared realization sites. The comparison leaves both directories unchanged.

Each project needs its own declared `aim_version`. The offline checker reads the project’s `aim_root` and keeps cached specifications out of the model. It reads AIM’s `aliases:` map and reports unsupported YAML features such as anchors and merge keys. Review any unchecked external references and package fallback notices before relying on the result.

---

## The roles

AIM separates three acts by what each may write (§11; software-agent mapping in [`guides/coding-agents.md`](./guides/coding-agents.md)):

1. **Authoring intent** designs the shared model and typed edges in `.aim` files *(called Architect — or Encoder in reverse — in coding-agent workflows)*.
2. **Realizing intent** makes reality match the model — a team, a procedure, an automation, or software — and keeps bindings current *(called Realizer or Developer in coding-agent workflows)*.
3. **Reviewing** diffs reality against the declared graph, cold and read-only, and reports drift — routed explicitly to a realization fix or a model update *(called Reviewer)*.

---

## Render `.aim` files as Markdown on GitHub

Drop a `.gitattributes` file at your repo root:

```gitattributes
*.aim linguist-language=Markdown
*.aim linguist-detectable=true
```

GitHub renders `.aim` files as Markdown — frontmatter, headings, lists, and typed edges as clickable links.

---

## Repository contents

- **[specification.md](./specification.md)** — the AIM 8.2 working draft, with [approved changes](./reference/versions.md#approved-for-82-unreleased).
- **[packages/](./packages/)** — static Package Registry: official extensions ([`systems.aim`](./packages/systems.aim), [`software.aim`](./packages/software.aim)), starter domain packages ([`legal.aim`](./packages/legal.aim), [`aerospace.aim`](./packages/aerospace.aim), [`work.aim`](./packages/work.aim), [`healthcare.aim`](./packages/healthcare.aim)), and compact machine index [`index.json`](./packages/index.json).
- **[examples/](./examples/)** — AIM 8.1 models ([pr-review](./examples/pr-review/), [legal](./examples/legal/), [nasa](./examples/nasa/), [claims](./examples/claims/), [board](./examples/board/), [scheduling](./examples/scheduling/), [incidents](./examples/incidents/), [diary](./examples/diary/)) with `check.py`.
- **[reference/](./reference/)** — on-demand normative modules ([values-and-checks.md](./reference/values-and-checks.md), [process-semantics.md](./reference/process-semantics.md), [entries.md](./reference/entries.md), [review-and-evolution.md](./reference/review-and-evolution.md), [resolution-and-context.md](./reference/resolution-and-context.md)), plus [diagnostics.md](./reference/diagnostics.md), [diagnostic-codes.md](./reference/diagnostic-codes.md), and [versions.md](./reference/versions.md).
- **[guides/](./guides/)** — [modelling.md](./guides/modelling.md) and [coding-agents.md](./guides/coding-agents.md).
- **[AIM over MCP](./context-server/README.md)** — [interface specification](./context-server/PROTOCOL.md) and connection guide for the hosted AIM Server. You can keep a model private or make it public on [intentmodel.org](https://intentmodel.org/registry/#yours).
- **[AGENTS.md](./AGENTS.md)**, **[PROMPT.md](./PROMPT.md)**, **[GEMINI.md](./GEMINI.md)**, **[skills/amy/](./skills/amy/)**, **[agents/](./agents/)**, **[brain/](./brain/)** — agent onboarding and Amy integrations.

*(The website <https://intentmodel.org> builds from this repository in a separate repository.)*

---

## Meet Amy

**Amy is an assistant that works with AIM.** Tell Amy in plain language what you want to achieve. She can model a process, update an intent, build from the model or run an independent review.

- **Claude Code** — add this repo as a plugin marketplace, then install Amy:
  ```
  /plugin marketplace add juicejs/agentic-intent-model
  /plugin install amy@intentmodel
  ```
- **Gemini CLI** — install the extension from this repo:
  ```
  gemini extensions install https://github.com/juicejs/agentic-intent-model
  ```
- **OpenAI Codex** — drop [codex/prompts/amy.md](./codex/prompts/amy.md) into `~/.codex/prompts/` for `/amy`, or let Codex read [AGENTS.md](./AGENTS.md) directly.

Every integration should follow the project’s declared `aim_version` and load the matching specification. The older [role prompts](./PROMPT.md), [brains](./brain/) and [standalone agents](./agents/) target AIM 7.0 only. The 8.2 draft remains a preview.

---

Current spec: **AIM v8.1**

Built by **[Juice d.o.o.](https://juice.com.hr)** · MIT License
