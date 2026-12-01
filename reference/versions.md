# AIM versions

The history of the language, kept beside the specification. Nothing here is needed to write or to read a model in the current version. Section numbers are those of AIM 7.0.

## What each version added

What each version added and what it deprecated. A project declares one language version (§16), and a tool that adopts a version migrates as §14 says.

- Source valid under AIM v5.13 is valid v6.0 source and is read as it is, without migration. v6.0 adds constructs (`plays`, `cross-owner(...)`, in-state guards, explicit modifier properties) and changes no existing meaning; the 5.13 edge shorthand is read as a deprecated spelling (§5).
- Source valid under v6.0 is valid v6.1 source; v6.1 adds `part(<Record>)`, `map(<type>)`, `map(ref(<Type>.<field>), <type>)` and the `holds` edge (§3) and changes no existing meaning.
- Source valid under v6.1 is valid v6.2 source. v6.2 adds labels (§3), the Knowledge facet and `consults` (§4.11), `### Only in` on a State (§4.10), `continues:` on a deciding step and waiting on an Event inside Steps (§4.3), deadlines per case (§4.7), the `timezone` and `calendar` keys, and intents as edge endpoints by what they hold (§5). It deprecates short addresses (§8), `### Imports` (§7) and the `unchanged` guard target (§4.10): they stay readable, and migration rewrites them into the full address, full addresses and `### Only in` (§14).
- Source valid under v6.2 is valid v6.3 source. v6.3 adds the Organisation, Project, Software and Service facets (§4.12–§4.15) with their `nature` values, names a Process before its steps (§4.3), lets a requirement carry its source (§3), and makes a Capability the function apart from what provides it (§4.8). It renames Flow to Process and Contract to Operation: `## Flow:`, `nature: flow`, `kind: flow`, `#Flow:` and `## Bind: Flow:`, and `## Contract:`, `kind: contract`, `#Contract:` and `## Bind: Contract:`, are deprecated spellings, read as their new forms and rewritten together by migration (§4.0, §14).
- Source valid under v6.3 is valid v6.4 source. v6.4 says what a case is and what a wait hears (§4.3), and adds a wait on several Events with `continues:`, `### Ends on`, a step over a collection (`for each`), timed waits (`after:`, `until`), `### Criteria` beside `### Decides` (§4.2) and `### Ends` on a deadline (§4.7); a realization that discarded an Event arriving before its wait was reached was within the 6.2 text and is outside 6.4's.
- Source valid under v6.4 is valid v6.5 source. v6.5 adds the Output facet (§4.16) with `nature: output`, the verbs `produces` and `needs` with their derived inverses, and an Output endpoint on `reads`, `consults`, `invokes`, `satisfies` and `holds` (§5); it changes no existing meaning, narrows no allowed realization and deprecates nothing, so nothing is migrated (§14).
- Source valid under v6.5 is valid v6.6 source. v6.6 widens a comparison to a field on the right, a field of the row a `ref` or `part` Input names, and the clock (`now`, `today`), in Criteria (§4.2), and adds a `check` fence to Expects and Constraints (§4.1, §4.2, §4.3, §4.16); a right side without brackets is a literal as before, Expects and Constraints without a fence stay prose, and it changes no existing meaning, narrows no allowed realization and deprecates nothing, so nothing is migrated (§14).
- Source valid under v6.6 is valid v7.0 source, with the exceptions an upgrade preview lists (§14): v7.0 gives a meaning to the type words `duration` and `position`, to the Record blocks `### Rows`, `### Period`, `### Replaces` and `### Complete`, to `(should)` after a requirement's label and to the trailer `over [...]`, all of which 6.6 read as text. v7.0 adds the `key`, `rough` and `unit(...)` modifiers and the types `modelref(...)` and `fingerprint(...)` (§3); stated rows, periods, replacing and completeness on a Record (§4.1); the `kind: entries` file with origin trailers, languages, anchors and row addresses (§8, §6); the derived context (§10); a requirement's strength, its precedence and a row as its source (§3); calculation in comparisons (§4.2); `months` and `years` as units of time (§4.3, §4.7); the `entries:` and `rows-json:` locators (§12); the JSON profile for supplied rows (§7); stable diagnostic codes (§13); and addresses into other models (§16, §9). It deprecates nothing.

## When each facet got what it has

| Facet | Since |
|---|---|
| §4.1 Record | 3.1 as a facet; named Record in 5.1 (formerly `Schema`); the `owner` modifier by 5.13; inherited ownership, `cross-owner` and `!owner` in 6.0; parts, maps and reference-keyed maps in 6.1; field labels and the promoted entity's own address in 6.2; a `check` fence in Constraints 6.6; the `key` modifier, stated rows, periods, replacing and completeness 7.0. |
| §4.2 Operation | 3.1 as Contract; typed edges 4.0; `### Decides` 5.4; Capability consultation 5.6; every write held to the model 6.0; Knowledge consultation 6.2; named Operation in 6.3; `### Criteria` 6.4; `produces` and `needs` 6.5; comparisons with a field, a row's field and the clock, and `check` in Expects, 6.6; calculation 7.0. |
| §4.3 Process | 3.1 as Flow; structured Steps 5.3; joint work, decision continuation and phases 5.4–5.5; event continuation 5.9; `continues:` and waiting 6.2; named Process, and a Process before its steps, in 6.3; cases, races, `Ends on`, steps over a collection and timed waits 6.4; `produces` and `needs` 6.5; an Expects check at case start and Criteria when the decision is reached 6.6; `months` and `years` in a timed wait 7.0. |
| §4.4 Persona | 3.1; performers from edges 5.9–5.10; `plays` and View grants 6.0; the promoted persona as an address and its required Role 6.2; a Persona is a human, and the performer rules shared by reference, 6.3; `produces` 6.5. |
| §4.5 View | 3.1; Layout 5.12; ownership grants 6.0. |
| §4.6 Event | 3.1; derived emitters 4.0; Events in their case's one order 6.4. |
| §4.7 Trigger | 4.0; deadline and calendar schedules 5.0; deadlines per case, `timezone` and `calendar` 6.2; `### Ends` 6.4; `months` and `years` 7.0. |
| §4.8 Capability | 4.0 as a requirement surface; a graph node named Capability since 5.6; information consulted as text moved to Knowledge in 6.2; the function apart from what provides it, named by what it does, in 6.3; invoked by an Output 6.5. |
| §4.9 Style | 5.11; Layout family 5.12; a `document` Output wears it 6.5. |
| §4.10 State | 5.13; in-state guards and several machines per record enforced at run time 6.0; `### Only in` replacing the `unchanged` guard 6.2. |
| §4.11 Knowledge | 6.2; consulted by an Output 6.5; Entries as its content and reach by placement 7.0. |
| §4.12 Organisation | 6.3; `produces` 6.5. |
| §4.13 Project | 6.3. |
| §4.14 Software | 6.3; `produces` 6.5. |
| §4.15 Service | 6.3; `produces` 6.5. |
| §4.16 Output | 6.5; a `check` fence in Constraints 6.6. |

## The section numbers of AIM 6.6

AIM 7 orders its text by the picture of §1, so every section of 6.6 has a new number. The proposals up to 6.6 cite the old numbers. §2, §6 and §10 are new in 7.0.

| AIM 6.6 | Title in 6.6 | AIM 7 |
|---|---|---|
| §1 | Core and authority | §1; its *Operating capabilities* are §11 |
| §2 | Files and project bootstrap | §16; its version history is the first part of this file |
| §3 | Body structure and schema grammar | §3 |
| §4 | Graph identity and derivation | §8 |
| §5 | Layout, tree, and resolution | §17 for the layout of files and the minimum intent envelope; §9 for *Canonical resolution* and *Levels and traceability*. Its advice on decomposition is in `guides/modelling.md` |
| §6 | Facets | §4, with 6.0 to 6.16 as 4.0 to 4.16. Each block's *Diagnostics* are in `reference/diagnostics.md`, and its *Since* line is in the table above |
| §7 | Edges | §5 |
| §8 | Dependencies and supplied material | §7 |
| §9 | Bindings and review | §12 |
| §10 | Diagnostics | §13; its lists of conditions are in `reference/diagnostics.md`, and those about a model's shape in `guides/modelling.md` |
| §11 | Decomposition and verification rules | Not in the specification; `guides/modelling.md` |
| §12 | Evolution | §14 |
| §13 | Re-encoding existing realization | §15 |
