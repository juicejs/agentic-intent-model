# AIM Packages

AIM Core defines **11 domain-neutral facets** and **13 domain-neutral edges** — enough to model any subject coarsely with zero software bias. Packages extend Core with specialized vocabulary and validation rules so a project loads only what its field needs.

Projects declare their packages in `AGENTS.md`:

```yaml
---
aim_version: 8.0
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
packages:
  legal: https://intentmodel.org/packages/legal.aim
---
```

## Official extension packages (Tier 2)

Maintained alongside the specification. May introduce specialized edge verbs, companion file kinds, and Core-to-extension edge rules.

| Package | Version | Includes | Facets | Purpose |
|---|---|---|---|---|
| [`systems`](./systems.aim) | 1.0 | — | `Service`, `Capability` (+ `kind: mapping`) | Connect any model to external systems and abstract capabilities without loading UI/software concepts. |
| [`software`](./software.aim) | 1.0 | `systems` | `Software`, `View`, `Style` (+ `exposes`, `navigates`, `accesses`) | Model software applications, interactive UI screens, and visual design tokens. |

## Domain catalog packages (Tier 1)

Specialize AIM Core facets in **one flat step** (`Origin: <CoreFacet>`). Require fields explicitly in `### Schema`, add no new edge verbs, and guarantee safe fallback to Core for any tool that has not loaded the package.

| Package | Version | Facets (Origin) | Purpose |
|---|---|---|---|
| [`aerospace`](./aerospace.aim) | 1.0 | `Mission` (`Subject`), `Directive` (`Knowledge`), `Telemetry` (`Record`), `FlightProcedure` (`Process`) | Spaceflight and mission operations. |
| [`healthcare`](./healthcare.aim) | 1.0 | `CareCase` (`Subject`), `PatientRecord` (`Record`), `ClinicalGuideline` (`Knowledge`), `CarePathway` (`Process`), `ClinicalReport` (`Result`) | Clinical episodes, patient records, guidelines, and care pathways. |
| [`legal`](./legal.aim) | 1.0 | `Matter` (`Subject`), `Evidence` (`Record`), `Regulation` (`Knowledge`), `Filing` (`Result`), `CourtDeadline` (`Trigger`) | Legal matters, immutable evidence, statutes, court filings, and statutory deadlines. |
| [`work`](./work.aim) | 1.0 | `Project` (`Subject`), `Task` (`Record`), `Meeting` (`Record`), `Decision` (`Record`), `Deliverable` (`Result`) | Time-bound projects, meetings, recorded decisions, tracked tasks, and deliverables. |

## Machine index

For agents and tooling (including Amy), [`index.json`](./index.json) provides a compact one-entry-per-package index so an assistant can choose packages in a few hundred tokens before loading only the chosen `.aim` files.
