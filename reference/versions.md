# AIM versions

Brief version history kept beside the specification. Nothing here is needed to read or write an AIM 8.0 model.

## Release summary

| Version | Highlights |
|---|---|
| **8.0** | **Breaking.** Slim ~12k-token domain-neutral Core (11 facets: adds `Subject`, renames `Output` → `Result`; 13 edges), `kind: package` static registry (`systems`, `software`, `legal`, `aerospace`, `work`, `healthcare`), universal promotion, strict required `nature:`, strictly one origin per facet/intent (actor ≠ stored Record), coding-lens removal (§11), and on-demand normative modules in `reference/`. |
| **7.0** | `kind: entries` files with line-level provenance (`— from: proposed by`), derived 5-part Context (§10), Record `Rows`/`Period`/`Replaces`/`Complete`, `(should)`/`over`, calculation in `check`, `modelref`/`fingerprint`, stable diagnostic codes, cross-model addresses. |
| **6.5–6.6** | `Output` facet (`produces`/`needs`), field-to-field and clock comparisons, `check` fences in `Expects`/`Constraints`. |
| **6.3–6.4** | `Organisation`/`Project`/`Software`/`Service`, `Flow`→`Process` and `Contract`→`Operation`, requirement `from` sources, case semantics, Event races, `Ends on`, `for each`, timed waits, `Criteria`. |
| **6.0–6.2** | Single-pass language revision, `plays`, ownership/`cross-owner`/`!owner`, `part`/`map`/`holds`, labels, `Knowledge`/`consults`, `Only in`, full addresses. |
| **4.0–5.x** | Graph-founded `.aim` format, typed `[verb](aim:...)` edges, inline `### Bindings`, `State`, `Style`, `Trigger`, `Capability`. |

## Section mapping: AIM 7.0 → AIM 8.0 (§4)

Top-level chapters §1–§17 keep their numbers. Inside §4:

| AIM 7.0 | AIM 8.0 |
|---|---|
| §4.1–§4.4 (`Record`, `Operation`, `Process`, `Persona`) | §4.2–§4.5 (with §4.1 `Subject` added) |
| §4.5 `View`, §4.9 `Style`, §4.14 `Software` | `packages/software.aim` (§4.12) |
| §4.6 `Event`, §4.7 `Trigger` | §4.6, §4.7 (unchanged) |
| §4.8 `Capability`, §4.15 `Service` | `packages/systems.aim` (§4.12) |
| §4.10 `State`, §4.11 `Knowledge`, §4.12 `Organisation` | §4.8, §4.9, §4.10 |
| §4.13 `Project` | §4.1 `Subject` / `packages/work.aim` (§4.12) |
| §4.16 `Output` | §4.11 `Result` (`Output` stays readable) |
| *(new)* | §4.12 Declaring facets and packages |
