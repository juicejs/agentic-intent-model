# Proposal — removing the coding lens from the specification

Status: **applied on 2026-12-01** — split out from [open-facets.md](./open-facets.md) on 2026-12-01 · Author: Michael & working sessions · Applied to: `specification.md` (§7, §9, §10, §11, §12, §14, §15, §16), `reference/diagnostic-codes.md`, `reference/diagnostics.md`, `guides/modelling.md`, and new companion guide [`guides/coding-agents.md`](../guides/coding-agents.md). **Non-breaking editorial change.**

## The principle

AIM specifies intent for any subject, not only software. §11 already says that the operating modes are "not language constructs or a required agent roster", yet the specification still names them with software-team job titles (`Architect`, `Developer`, `Realizer`, `Reviewer`).

**Keep the rules; drop the job titles.** §11 states who may write what by the three acts — writing intent, making reality match it, and comparing the two without changing either. Guidance specific to software coding agents moves to a separate page beside the specification, alongside `AGENTS.md`, `PROMPT.md`, `brain/`, and `agents/`.

## Why this is split from open-facets

Removing coding-lens vocabulary changes no grammar, invalidates no existing `.aim` file, and blocks on none of the open questions in [open-facets.md](./open-facets.md). It can be applied cleanly on its own (for example in a minor editorial update or as the first step toward the next revision).

## Owner decision

- "Maybe it would be good to remove all last references to the coding lens — there are still architects, developers etc. If we keep them, then in a separate page." (1 December 2026)
- Confirmed splitting this change out of `open-facets.md` on 1 December 2026.

## Audit of AIM 7.0

Verified against `specification.md` and companion files on 1 December 2026:

### 1. Capitalized role names in `specification.md` (31 occurrences)

| Role word | Count | Chapters |
|---|---:|---|
| `Realizer` | 16 | §7 (1), §11 (6), §12 (8), §14 (1) |
| `Architect` | 9 | §7 (2), §10 (1), §11 (2), §12 (1), §14 (1), §15 (2) |
| `Reviewer` | 5 | §7 (1), §10 (1), §11 (1), §12 (1), §15 (1) |
| `Developer` | 1 | §11 (1 — "Realizer, called Developer in software") |
| `Encoder` | 0 | None (lives only in `AGENTS.md` / `GEMINI.md` / agent prompts) |

### 2. Lowercase operating-mode references in `specification.md` (4 occurrences)

- §7 (line 2686): "where a `reviewer` has no such reader"
- §9 (line 2801): "reaches a requirement's `realizers`"
- §10 (line 2830): "and the `reviewer` asks for the requirement"
- §12 (line 2937): "A `reviewer` checks a Record's stated rows"

*(Note: line 1296 mentions "a Record's reviewer `ref(...)` field" as a domain example, not an operating mode — keep as is.)*

### 3. Companion files (18 occurrences)

| File | Count | Breakdown |
|---|---:|---|
| `reference/diagnostic-codes.md` | 11 | `Realizer` (9), `Architect` (2) |
| `reference/diagnostics.md` | 6 | `Architect` (2), `Reviewer` (2), `reviewer` (2) |
| `guides/modelling.md` | 1 | `Architect` (1) |

### 4. Adjacent coding-lens phrasing to review in the same pass

- **§16 (line 3135):** `AGENTS.md` description says *"Its prose explains roles"* — update to match the role-free §11 wording.
- **§12 (lines 2900–2904):** Binding locator examples currently use mostly software paths (`src/orders/cancel.ts#cancelOrder`, `handler`, `component`, `route:`). Keep software as one example alongside non-software bindings (document sections, calendar events, forms, spreadsheets, procedures) so §12 reads as domain-neutral.

## Proposed wording direction for §11

Replace the named-role framing with the three separated acts:

| Act | May write | May not write |
|---|---|---|
| **Authoring intent** | `.aim` files (the model) | Reality (the realized artifact, code, process, or data) |
| **Realizing intent** | Reality and its `### Bindings` | Intent (never silently change the model to fit reality) |
| **Reviewing** | Nothing — read-only comparison of reality against intent | Either side (review and repair never share a turn) |

Reverse capture (§15) stays as authoring intent from existing material, marked `provenance: inferred` until the owner confirms it.

## What moves to the separate coding-agent guide

A companion page beside the specification (for example `guides/coding-agents.md`) holds the software-engineering mapping (`Architect`, `Developer` / `Realizer`, `Reviewer`, `Encoder`) and points to `AGENTS.md`, `PROMPT.md`, `brain/`, and `agents/`.

## Open questions

1. Exact phrasing in `reference/diagnostic-codes.md` for the "Who acts" column (e.g., *"Update the realization"* / *"Update the model"* instead of *"The Realizer …"* / *"The Architect …"*).
2. Target filename and location for the coding-agent companion guide (e.g., `guides/coding-agents.md`).
