# AIM Packages

AIM Core defines **11 domain-neutral facets**, **13 domain-neutral edges** and **6 Core relations**. Packages extend Core with specialized vocabulary and validation rules so a project loads only what its field needs.

Projects declare their packages in `AGENTS.md`:

```yaml
---
aim_version: 8.1
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
packages:
  legal: https://intentmodel.org/packages/legal.aim
---
```

## Official packages

Maintained alongside the specification so tools implement their checks. They hold extensions: standalone facets, specialized edge verbs, companion file kinds, Core-to-extension edge rules, and added sub-blocks on Core facets. A model that uses them needs the package.

| Package | Version | Includes | Facets | Purpose |
|---|---|---|---|---|
| [`systems`](./systems.aim) | 1.1 | — | `Service`, `Capability` (+ `kind: mapping`, `### Routing` on `Event`) | Connect any model to external systems and abstract capabilities without loading UI/software concepts. |
| [`software`](./software.aim) | 1.1 | `systems` | `Software`, `View`, `Style` (+ `exposes`, `navigates`, `accesses`) | Model software applications, interactive UI screens, and visual design tokens. |

The [optional View action rule](../reference/versions.md#optional-actions-in-the-software-package) requires both the AIM 8.2 preview and `software` 1.1. Existing 8.1 projects retain their performer rules.

## Domain catalog packages

Hold domain names: facets that specialize AIM Core in **one flat step** (`Origin: <CoreFacet>`). Required fields appear explicitly in `### Schema`. With cached origins a tool can still check Core rules when the package is missing. Package-specific requirements remain unchecked.

| Package | Version | Facets (Origin) | Purpose |
|---|---|---|---|
| [`aerospace`](./aerospace.aim) | 1.0 | `Mission` (`Subject`), `Directive` (`Knowledge`), `Telemetry` (`Record`), `FlightProcedure` (`Process`) | Spaceflight and mission operations. |
| [`healthcare`](./healthcare.aim) | 1.0 | `CareCase` (`Subject`), `PatientRecord` (`Record`), `ClinicalGuideline` (`Knowledge`), `CarePathway` (`Process`), `ClinicalReport` (`Result`) | Clinical episodes, patient records, guidelines, and care pathways. |
| [`legal`](./legal.aim) | 1.0 | `Matter` (`Subject`), `Evidence` (`Record`), `Regulation` (`Knowledge`), `Filing` (`Result`), `CourtDeadline` (`Trigger`) | Legal matters, immutable evidence, statutes, court filings, and statutory deadlines. |
| [`work`](./work.aim) | 1.0 | `Project` (`Subject`), `Task` (`Record`), `Meeting` (`Record`), `Decision` (`Record`), `Deliverable` (`Result`) | Time-bound projects, meetings, recorded decisions, tracked tasks, and deliverables. |

Any package may hold both kinds of content, and any package may declare extensions. Each declaration says which it is: a facet or relation with a Core `### Origin` is a **domain name** (read as its origin without the package); anything else is an **extension** (the model needs the package).

## Machine index

For agents and tooling (including Amy), [`index.json`](./index.json) provides a compact one-entry-per-package index so an assistant can choose packages in a few hundred tokens before loading only the chosen `.aim` files.
