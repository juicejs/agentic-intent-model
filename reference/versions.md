# AIM versions

[AIM 8.2](../specification.md) is the current release. Projects that declare 8.1 keep using the [8.1 specification](https://github.com/juicejs/agentic-intent-model/blob/8d3555fb37a0ba2e8c0413bb453fedc48401f811/specification.md) until their owner approves an upgrade.

## AIM 8.2

**Released 21 December 2026.** This release adds the Agent facet, direct reuse of shared requirements and claim-by-claim verification. It also tightens several validation rules. Review the compatibility notes below before upgrading.

**Version declarations (§16).** Starting with AIM 8.2, writers MUST quote `aim_version` in the project’s `AGENTS.md`, for example `aim_version: "8.2"`. Readers MUST also accept existing unquoted declarations. Read the original text before any numeric conversion and compare each dot-separated component as an integer. Thus `8.10` follows `8.9` and is distinct from `8.1`.

**Which version governs (§16).** The project’s `aim_version` governs until the owner explicitly approves an upgrade and the declaration changes. The `spec` URL tells tools where to look. A new publication, cache refresh or tool update cannot upgrade a project.

Use the matching specification and its reference modules. Check `<aim_root>/specs/spec.md` first. If it is missing or names a different version, look for a matching published copy. If none is available, report the declared version and what was found, then pause model edits. For example, a project declaring 8.1 keeps its 8.1 Trigger rules even if the URL now serves 8.2.

**Compatibility with 8.1.** Some valid 8.1 models need changes before upgrading. Check field types, reference targets, stored Record keys, Trigger blocks and uses of the new Core name `Agent`. Review timestamp boundaries and calculations even when the model still parses.

An unknown field type becomes a hard error (`UNKNOWN_FIELD_TYPE`). AIM 8.1 warns and reads the field as text. Before upgrading, correct misspellings or write `string` explicitly where text was intended. The aliases `int`, `float`, `bool`, `text` and `uuid` remain valid.

Every `ref(...)` MUST target a Record field declared `unique`. This applies to references used as types, modifiers and inside lists or maps. A unique field need not be the Record’s primary key. Each present reference, including empty text, must identify exactly one row using the target field’s typed equality. Before upgrading, point ambiguous references at a stable identifier. Declare an existing field unique only if the model actually requires it.

Every independently stored Record MUST declare exactly one `key` field, including promoted Records and package specializations. A Record used only as an embedded `part(...)` has no rows of its own and needs no key (§3). If the same Record also has independent rows, or work reads, writes or references those rows, the key is required.

**Key migration is a breaking change.** An independently stored Record could previously have no key. Use an existing suitable identifier or obtain an explicit owner decision before upgrading. Never invent identifiers during migration. The key field must be a `required unique` non-file scalar or enum (§3). Every row must supply a non-empty key value. The empty string `""` is invalid as a key or key default. Numeric `0` and Boolean `false` remain valid keys. This rule leaves ordinary text fields unchanged.

For a `Period` (§4.2) with two `datetime` fields, the start is included and the end is excluded. Compare instants, accounting for time-zone offsets. With `one at a time`, the next start is the exclusive cutoff for the previous row. A written end equal to that start is valid. Under `one at a time`, any proven overlap within a group is now a data error. This includes equal starts. In 8.1 an explicit end overlapping a later start produced a note. For `date` fields both calendar days remain included. An omitted end remains open until a later start cuts it off under `one at a time`.

A `modelref(<FacetType>)` may point to an intent by its namespace when its `nature` satisfies the same type checks as a facet (§3). During promotion, tools MUST update the links to the new address in the same change (§14). The move must identify the original facet and preserve its declared type. Keep link labels and provenance intact. A matching name or type alone cannot establish that two nodes are the same. A `modelref(Requirement)` still names a labelled requirement.

**Reusing ancestor requirements (§§3, 17).** A child may explicitly reference an applicable, confirmed requirement declared anywhere along its `parent:` chain. For example, `claims.west.review` can list ``- `claims#Requirements[FIVE-DAYS]` `` even if `claims.west` never mentions it. The reference counts toward the minimum in §17 and creates no second label. A labelled bullet with a `from [...]` citation declares a separate requirement. If each branch’s calendar determines the deadline, say so in the shared requirement. Reuse alone leaves its meaning and references unchanged.

**[Shared requirement impact](./review-and-evolution.md#shared-requirement-impact-82) (§§12, 14).** If one deadline changes from five working days to three, all 500 intents that reuse it resolve to three days. One report shows the change, how many intents are affected and which realizations need review. Readers can inspect the individual references and bindings without approving the same change 500 times.

When a facet becomes an intent (§14), reuse a confirmed requirement that already applies to the facet. If no requirement applies, pause the move until the owner supplies or approves one. Every new commitment needs that approval, even when another requirement is reused.

The context of an Operation or Process (§10) automatically includes each applicable State (§4.8). Include a State once if it names the work in `Moves` or `Only in`, or governs a field of any Record the work `mutates`. Reading a Record alone does not bring its States into context. Existing access and ownership rules apply. Report an inaccessible State without revealing its contents. Context grants no permission to act.

For example, `PayClaim` brings `ClaimStatus` into reach, so the reader sees that only an approved claim can move to Paid. `SubmitClaim` also gets `ClaimStatus` because it creates the claim and must respect its initial state.

A `satisfies` link (§5) declares that its source contributes to all or part of a requirement. Follow every `satisfied-by` link to find the declared contributions (§9). Tools MUST NOT infer from the links alone that one contribution is sufficient or that all of them together meet the requirement. Review (§12) checks the evidence against the full requirement.

In the [pull request example](../examples/pr-review/README.md), `AuditDiff` requests maintainer clearance and `ClearRiskGate` records it. Both link to `HUMAN-ON-RISK`. A reviewer must also check that the agent waits for clearance before posting a review of sensitive changes.

**Level 2 and external models (§9).** Level 2 may pass when a model declared in `models:` is unavailable, provided all other Level 2 checks pass. The result MUST list every unchecked reference with `MODEL_UNVERIFIABLE`, its source location and its target address. The result must also identify any package fallbacks and the checks they leave open. Keep unavailable links unresolved and check them when the model becomes available. An undeclared model, a missing target in an available model or a target of the wrong type remains a hard error.

**Level 3 applies to individual claims (§§9, 11–12).** A claim is a specific assertion about what a realization does. Report it as verified only when an independent review of the bound realization supports it and no dangling binding or unresolved drift affects it. Identify the evidence for each conclusion. Distinguish what failed from what remains unchecked or could not be checked. For example, a test that observes only the request for clearance leaves the wait before posting unchecked.

One model can specify the entire intended behavior of a software product. A review may cover the whole product or a single feature. Any summary MUST state the scope reviewed and identify gaps. Report a requirement as verified only when the evidence covers the whole requirement.

**[Reusing verification evidence](./review-and-evolution.md#reusing-verification-evidence-82) (§§9, 12, 14).** Unaffected claims retain verification within their original scope. Re-evaluate applicable evidence for each affected claim against the revised commitment. Request new evidence only where needed. An earlier pass alone cannot establish the revised claim.

### Refinement

[§14](../specification.md#14-evolution) distinguishes detail that follows from existing intent from a new commitment. Check whether the revision rules out previously permitted behavior or allows behavior previously ruled out. A change of wording alone still prompts review of the linked work.

### One intent, many presentations

[§1](../specification.md#1-the-picture) allows presentations to vary in detail while preserving meaning and status. Material differences, exceptions, conflicts and uncertainties relevant to the presentation’s purpose must stay visible. Readers must be able to trace conclusions to the model and available evidence.

In the [500-branch review exercise](../examples/branch-review/), a proposed revision shortens the deadline from five working days to three. A deadline review must flag the branch that still instructs staff to decide on day five. A review of the whole revision must also flag a separate change allowing an Agent to decide claims previously reserved for people.

### Authority to act and authority over intent

[§1](../specification.md#authority) separates permission to perform work from authority to define or change the rules governing it. Projects choose their approval and delegation procedures. For example, the project decides when to review a recovered intent tree (§15). Each intent keeps its own confirmation status.

### Approval of proposed requirements

Each proposed requirement (§3) records who proposed it and when, using the [entry convention](./entries.md#who-said-each-line). When an authorized person approves it, put their name and approval date before the original proposal in the same `from:` trailer. Keep both names and dates. Use `YYYY-MM-DD` for each date.

For example, Amy proposes a shorter deadline on 17 December. Mira approves it on 18 December. Only the trailer on that requirement changes.

| Stage | Trailer |
|---|---|
| Proposed | `— from: proposed by Amy, 2026-12-17` |
| Approved | `— from: Mira, 2026-12-18, proposed by Amy, 2026-12-17` |

Children can reuse the approved deadline even while the file remains `inferred`. Other proposals stay pending. Preserve any legacy bare `proposed` mark without inventing a proposer or date. The record describes the approval. It cannot authenticate the people named.

Under [§14](../specification.md#14-evolution), the five-day deadline still applies while a proposal to shorten or withdraw it is pending. It also remains in force if the proposal is rejected or withdrawn.

### Requirement sources and review

A requirement (§3) may cite one or more sources in a single `from [...]` list. Separate addresses with commas. The list identifies what the requirement rests on. The independent `from:` mark records who proposed or approved it. Either may appear alone. When present together, write `over` first, then the source list, then the attribution. This applies only to requirements.

```markdown
- **ON-TIME** — File the reply within 20 days. — from [matter#Knowledge:Procedure, matter#Knowledge:CourtOrder] — from: Mira, 2026-12-18, proposed by Amy, 2026-12-17
```

Check each citation independently. If any cited Knowledge, ancestor requirement, Event or row changes, flag the affected requirement for review with `STALE_SOURCE` and name the changed sources. A change of Event emitter counts. Keep the requirement and its approval history intact. In this example, a revised court order prompts review even if the procedure stays the same. A broken citation remains an error. Report unavailable external references under §9.

### Strict facet sections

8.2 retains the [§4.0 rule](../specification.md#40-how-a-facet-is-specified) introduced in 8.0. Unknown sections on facets and promoted intents are hard errors. If a domain facet’s package is unavailable, its cached Core origin still governs. Unknown additions on that facet receive `PACKAGE_FALLBACK` until the package can be checked.

### Agent as the twelfth Core facet

Use `## Agent: <Name>` for an autonomous actor that performs delegated work in the model. `Persona` is exclusively human, including roles held by people. `Organisation` remains a collective or legal actor. An assistant that helps build a product needs an Agent facet only if the product’s intent assigns it work.

- **Form.** An Agent may have `Label`, `Summary`, `Role`, `Access`, `Bindings` and `Relations`. Standard promotion (§4.0) gives it `nature: agent` and the usual intent envelope (§17). Keep stored data in a separate Record. The runtime, vendor and AI model are realization choices unless an explicit requirement constrains them.
- **Work.** In `Access`, an Agent can declare `invokes` links to Operations or Processes and `produces` links to Results. In `Role`, `plays` connects an Agent only to another Agent. Performer resolution and traceability follow §§4.5 and 9. An Agent may be named directly in `Authz` and targeted by `modelref(Agent)`.
- **Authority.** An Agent can use `acts-for` to name the Persona or Organisation it represents. All other relation endpoints stay as defined in §5. Neither `acts-for` nor `plays` assigns work, transfers permission or changes who owns a row. Apply `Authz` and ownership rules to the actual performer. Without `Authz`, the existing rule for designated performers still applies.
- **Process steps.** A plain instruction inherits the Process’s performer (§4.4). When assigning a Process to an Agent, check which steps must stay with people. Give each such step an explicit invocation of work assigned to a Persona and restricted to human roles in `Authz`. An Agent cannot satisfy a Persona entry. Review checks that the realization authenticates the performer and enforces the restriction.

The [pull request example](../examples/pr-review/README.md#aim-82) illustrates the distinction. When upgrading, inspect each existing Persona before changing its type and updating its references. Tools MUST NOT infer an actor’s type from its name or silently transfer a human permission to an Agent.

### Recording entries is ordinary use

When an authorized person or agent records rows in a `kind: entries` file, only the recorded data changes (§6). The three acts in §11 stay the same. Review remains read-only. Changing a Record’s Schema, its fixed `Rows` or a requirement is still authoring intent.

The collection’s access, validation and confirmation rules still apply. In the [board minutes](../examples/board/aim/board/board.2026-11-28.entries.aim), the board decided to move the launch. The assistant’s suggestion that Ben notify customers stays marked as proposed until the designated person confirms it.

### Arithmetic in comparisons

In `check` and Criteria (§4.3), parentheses take precedence. Evaluate `*` and `/` before `+` and `-`. Operators at the same precedence apply from left to right.

Numeric values MUST stay exact through the comparison, including intermediate results. For example, a realization can keep `10 / 3` as a fraction. If the work requires rounding, the author must state when and how to round in the intent. Division by zero still makes the comparison fail.

| Comparison when `amount` is 10 | Holds? |
|---|---|
| `amount + 2 * 3 = 16` | Yes |
| `(amount + 2) * 3 = 36` | Yes |
| `amount / 3 * 3 = [amount]` | Yes |
| `amount / 3 = 3.33` | No |

### Required Trigger blocks

Every Trigger (§4.7) MUST state its `Kind` and name at least one Operation or Process with a `triggers` link under `Fires`. A `satisfies` link alone leaves the work unspecified. For `deadline` and `schedule`, `Schedule` MUST give the deadline or recurrence. A deadline must name an anchor Event. If it also names a cancellation Event with `unless`, both references must resolve under §9. A missing Event in an available model is now a hard error. These rules also apply to promoted Triggers and package specializations.

The [claims deadline](../examples/claims/aim/claims/claims.aim#trigger-approvaldeadline) starts escalation after five business days without a decision. The [pull request webhook](../examples/pr-review/aim/pr_review/pr_review.aim#trigger-pullrequestopened) starts a review when a request arrives and needs no Schedule.

### View dependencies in the software package

8.2 keeps the View links introduced in 8.0. A View can offer an Operation or Process through `exposes` and reference a Result through `needs`. A dashboard can depend on a prepared report without specifying who produces it.

### Optional actions in the software package

AIM 8.2 requires [`software` 1.1](../packages/software.aim#facet-view) to omit a separate performer assignment for an optional action offered exclusively through Views. For example, an employee can choose **Download my receipt**. The download checks that employee’s permissions and ownership independently of what the screen can display.

Check the version in the package actually loaded. Read the original dotted components even in unquoted package headers. Here `1.1` and `1.1.0` denote the same release. `1.10` is distinct. With `software` 1.0 or an unrecognized version, keep existing assignments and report when the optional action rule cannot be checked. View access alone grants no permission in that case. To use the rule, review the affected actions and update the project’s local package or `<aim_root>/specs/packages/software.aim` to 1.1. Refreshing the package alone leaves an AIM 8.1 project’s performer rules unchanged.

## Release summary

| Version | Highlights |
|---|---|
| **8.2** | **Breaking.** Agent as a separate actor, shared requirements, source and approval history, claim-by-claim verification, stricter checks for records and triggers, and explicit version upgrades. See the [migration notes](#aim-82). |
| **8.1** | **Additive.** Relations (§5): a universal `### Relations` block (`## Relations` on a promoted intent) on any facet or intent; six Core relations (`responsible-for`, `acts-for`, `member-of`, `about`, `same-as`, `related-to`; words required before `related-to`); package relations (`## Relation: <Name>`) with a Core `### Origin` (optionally `reversed`) that may only narrow endpoints (§4.12); the `relation(<name>)` Record-reference modifier (§3, §6); source trailers on relation bullets; no inference; new diagnostic codes (§13). One package definition: each declaration is a domain name (with a Core `### Origin`, falls back) or an extension (no Core equivalent, needs the package); any package may declare extensions; `tier:` retired (read and ignored). No existing model breaks; only `Relation` and `Relations` become reserved names. |
| **8.0** | **Breaking.** Domain-neutral Core (11 facets: adds `Subject`, renames `Output` → `Result`; 13 edges), `kind: package` static registry (`systems`, `software`, `legal`, `aerospace`, `work`, `healthcare`), universal promotion, strict required `nature:`, one declared type per facet/intent (actor ≠ stored Record), coding-lens removal (§11), and on-demand normative modules in `reference/`. |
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
