# Agentic Intent Model (AIM) v8.2 (working draft)

> **Unreleased.** The 8.2 feature set is frozen as of 19 December 2026. See the [8.2 changes](./reference/versions.md#approved-for-82-unreleased). Projects declaring 8.1 keep using the [published 8.1 specification](https://github.com/juicejs/application-intent-model/blob/8d3555fb37a0ba2e8c0413bb453fedc48401f811/specification.md).

## 1. The picture

AIM is an open, checkable model of intent. It connects what people want to achieve with the knowledge, commitments and actions needed to achieve it. People and AI agents work from the same model. Agents can manage the detail while people retain authority over what is intended, permitted and required.

### Intent

An intent states what someone wants to achieve or preserve. Its requirements express what must or should hold.

Knowledge and reasoning can inform intent. Neither can establish a new commitment or grant additional authority on its own.

Intent directs realization. Where reality differs from approved intent, the difference is made visible and resolved explicitly.

### The model

A model describes any subject — an organisation, a software product, a legal matter, a space mission, a business process, or personal records — through its commitments, data shapes, recorded entries, and typed relationships. Every `.aim` file is plain Markdown with YAML frontmatter that projects an underlying node-and-edge graph.

The domain-neutral Core defines **12 facets**, **13 edge verbs** and **6 relations**. Projects can load packages for more specific terms and rules (§4.12). Five normative modules under `reference/` give the detailed rules for the features a project uses.

| The question | Where the answer is written | § |
|---|---|---|
| What is this subject, topic, or container? | Subject (and every intent, with its Summary and `nature`) | 4.1, 16 |
| What must hold, how strongly, and why? | Requirements: each a "must" or a "(should)", with its source | 3 |
| Who is involved? | Persona, Agent, Organisation | 4.5, 4.10 |
| What is kept, and in what shape? | Record (plus stated rows, periods, replacing, completeness) | 4.2 |
| What was written down, and who said it? | Entries | 6 |
| What is known, to consult or to read as background? | Knowledge | 4.9 |
| What is done, and what does it guarantee? | Operation | 4.3 |
| In what order, with which forks and waits? | Process | 4.4 |
| What is handed over as a result? | Result | 4.11 |
| What happened that others wait for? | Event | 4.6 |
| What starts work without anyone starting it? | Trigger | 4.7 |
| How may a thing change over its life? | State | 4.8 |
| What domain terms or extensions apply? | Packages (`kind: package`, including `systems` and `software`) | 4.12 |
| How does the work connect? | Work edges | 5 |
| How do things stand to one another? | Relations between facets, intents or rows | 5, 6 |

Six invariants hold for every model:

- **One intent, many presentations.** A model may be presented as diagrams, text, tables, instructions or working context. Each presentation must preserve the meaning and status of what it represents. The model remains the single source of intent.

  A presentation may omit detail, but must make material differences, exceptions, conflicts and uncertainties relevant to its stated purpose visible. Its conclusions must be traceable to the underlying model and available evidence. An overview may be insufficient to perform the work. Omitting a detail leaves all applicable commitments in force.

- **Canonical addresses.** Every intent, facet, Record field, requirement, and row has one canonical address (§8).
- **What is written is kept apart from what is derived.** Only `.aim` files are authored. The graph, inverse edges, backlinks, impact sets, and the context of any node are derived automatically — never written by hand (§8, §9, §10).
- **What is checked is kept apart from what is judged.** Checkers verify the form of relations, including names and endpoints. People judge the claims they express. Shapes, work edges, comparisons, and links are mechanically checked (§5, §12).
- **Words are kept apart from readings.** Human testimony stays as written; AI proposals carry `— from: proposed by <name>, <date>` until confirmed (§5, §6).
- **Nothing is invented or changed silently.** Make gaps explicit. Resolve drift by fixing reality or revising intent (§11).

**On-demand normative modules** (load only when your model uses these features):
- `reference/values-and-checks.md` — advanced scalar types (`rough`, `duration`, `unit`, `position`, `modelref`, `fingerprint`), `part`/`map`, ownership (`owner`, `cross-owner`, `!owner`), `(should)`/`over`, `Criteria`/`check` comparisons & calculation, and Record `Rows`/`Period`/`Replaces`/`Complete`.
- `reference/process-semantics.md` — case lifecycle, races, `Ends on`, `for each` collection loops, timed waits (`after:`/`until`), and interrupting deadlines (`### Ends`).
- `reference/entries.md` — full `kind: entries` grammar, origin trailers, multi-language texts, anchors (`at #name`), and file fingerprints.
- `reference/review-and-evolution.md` — supplied-rows JSON profile (§7), Level-3 graph-diff & stated-row review (§12), evolution transforms & 7.0/8.0 migration (§14), and reverse encoding (§15).
- `reference/resolution-and-context.md` — detailed rules for canonical address resolution (§8, §9), derived context reach/backlinks/questions (§10), `State` (§4.8), and `Result` (§4.11).

**Packages.** `packages/` holds official extensions (`systems.aim`, `software.aim`) and starter domain packages (`legal.aim`, `aerospace.aim`, `work.aim`, `healthcare.aim`), indexed in `packages/index.json`.

### Authority

**Authority to act** is permission to perform work under the rules that govern it. **Authority over intent** is permission to define or change those rules or their purpose. Neither implies the other.

Each project decides who holds these authorities and how it handles approval and delegation. Where AIM requires owner confirmation, the project identifies the owner and chooses how to obtain confirmation.

In the [claims example](./examples/claims/aim/claims/claims.aim#requirements), an approver may decide a claim on day three. The deadline remains five working days. A diagram showing who decides claims may omit the deadline. A comparison of deadlines must distinguish a proposed three-day limit from the five-day rule in force.

### What the files establish

- **`.aim` files** under `aim_root` are the sole behavioral authority, including work edges and written relation statements. The derived graph is never a competing authority.
- **Entries files (§6)** are authoritative for recorded rows, values, links, and provenance — never for behavior.
- **Other documents** (`.md`, `README.md`, `AGENTS.md`, chat logs, code comments) explain the model and MUST NOT introduce behavioral requirements. Behavior stated only there is drift (§11).
- **Bindings (§12)** authoritatively locate realizations and carry their own provenance, but never define behavior.
- **Metadata** belongs in frontmatter or external tools. A fact is metadata if it would cease to apply when the team and tools maintaining the model change while the system stays the same. Actors, approvals and evidence within the system itself can be modeled as behavior. Reviewers enforce this distinction. Parsers MUST NOT reject a model on this basis.

## 2. Whole models

The seven examples below declare AIM 8.1. Run `python3 examples/check.py` to check them under their declared version. It checks Record schemas and data, requirement strength and sources, Entries and fingerprints, relations, local package declarations and selected work links (local endpoints, `continues:` labels and State moves). These checks do not establish conformance or prove that requirements are met.

- **`examples/diary/`** — Core-only personal journal (`nature: subject`) with stated `Mood` rows, `Entries` with AI proposal marks, and a weekly reflection (`Result`).
- **`examples/board/`** — Core-only meeting minutes (`nature: subject`) as a document `Entries` file with decisions, actions, and proposal provenance.
- **`examples/claims/`** — Expense reimbursement workflow using `software` with `Persona` (`Access`), `Record` (`Constraints`, `Immutable`), `State`, `Operation` (`Decides`/`Criteria`), `Process`, `Trigger`, and `View`.
- **`examples/scheduling/`** — Shift calendar using `software` with `Knowledge` bound to `Entries` explaining an operation via `modelref` (the worked example of derived context in §10).
- **`examples/incidents/`** — Operations incident register (`nature: subject`) with temporal `Period`, `Replaces`, file `fingerprint(...)`, and proposed causes.
- **`examples/legal/`** — Fictional lease dispute using `legal` with sample exhibits, `Matter`, `Evidence`, `Regulation`, `Filing`, and `CourtDeadline`.
- **`examples/nasa/`** — A 14-intent organisation tree using `aerospace` and `software` with `Organisation`, `Mission`, `Directive`, `Telemetry`, `Process`, `Software`, `Service`, `Capability`, and `kind: mapping`.

## 3. Statements and values

- **Headings.** H1 (`# <Title>`) is the display name. H2 introduces intent envelope sections (`## Summary`, `## Requirements`, `## Tests`, `## Children`, `## Dependencies`, `## Bindings`, `## Relations`), lifted sections of the intent's `nature`, or facets (`## <FacetType>: <Name>`). H3 introduces facet sub-blocks.
- **Sections of promoted intents.** An intent may carry its declared facet type’s sub-blocks as top-level `##` sections (`### Label` lifts to H1, `### Bindings` to `## Bindings`, and `### Relations` to `## Relations`). The same section checks apply before and after promotion (§4.0).
- **Facet names.** MUST match `[A-Za-z][A-Za-z0-9_]*` (ASCII identity). Human-readable display names in any script use `### Label` (facets), `label("…")` (fields), or quoted labels after enum values (`InPruefung "In Prüfung"`). Labels are display-only and never affect resolution.
- **After the facet heading.** An optional `### Label` comes first. Next comes `### Summary`, which is optional on a `Persona` or `Agent` (§4.5). Promoted intents still require `## Summary` (§17).
- **Declaring a requirement.** Write `- **LABEL** — <text>` (labels `[A-Za-z][A-Za-z0-9_-]*`, unique per intent). Every requirement is a "must" unless marked `(should)` after the label (with optional `over [<address>]` precedence between two `(should)` requirements). Requirements MUST NOT carry edge tokens.
- **Sources and attribution.** After any `over` trailer, a requirement may cite Knowledge, ancestor requirements, Events or rows in one `— from [<address>, …]` list. Attribution (`— from: <words>`) may stand alone or follow the list. When a source changes, including an Event’s emitter, identify the changed sources and flag the requirement for review (`STALE_SOURCE`). Keep its wording and history intact.
- **Proposals.** Use `— from: proposed by <name>, <date>`. On approval write `— from: <approver>, <date>, proposed by <name>, <date>` with dates in `YYYY-MM-DD` form. Approval confirms that requirement for reuse even if the rest of the file remains inferred (§16). Preserve legacy bare `proposed` marks without inventing missing details.
- **Reusing an ancestor’s requirement.** Under `## Requirements`, a child may explicitly reference an applicable, confirmed requirement declared by any ancestor (§17). Write its full address alone in backticks, for example ``- `claims#Requirements[FIVE-DAYS]` ``. The original declaration supplies the wording, strength and provenance. Use its address for `satisfies` (§5). Intermediate intents need no reference. Requirements are never inherited automatically.
  Reuse preserves the declaration’s meaning and references. Where interpretation depends on local circumstances, such as a branch’s working calendar, the requirement must state that dependency explicitly.
- **Relation bullets.** Each bullet in `Relations` names one relation and target. A bullet may carry a `from` trailer (§5).
- **Schema properties.** Fenced `schema` code blocks with one field per line: `<name>: <type> [modifiers]`.
  - **Core types:** `string`, `integer`, `decimal`, `number`, `boolean`, `date`, `datetime`, `email`, `url`, `phone`, `file`, `enum(a, b)`, `list(<type>)`, `map(<type>)`, `ref(<intent>#<Record>.<field>)` (derives `refs`), `part(<intent>#<Record>)` (derives `holds`), plus advanced types `duration`, `position`, `modelref(<Kind>)`, `fingerprint(<fileField>)`.
  - **Core modifiers:** `required`, `optional`, `unique`, `key` (on one `required unique` non-file scalar/enum field), `default(<val>)`, `min(n)`, `max(n)`, `ref(<intent>#<Record>.<field>)` on a matching scalar, `owner`, `!owner`, `rough`, `unit(<U>)`, `label("…")`, `relation(<name>)` (Record reference fields only, §5–§6).
  - **Types and identity.** Unknown types are errors. Every `ref(...)` must target a field declared `unique`. Each present reference must match exactly one row using the target field’s typed equality. Every independently stored Record needs exactly one `key` and every row a non-empty key value. An embedded-only `part(...)` needs no key.
  - **Authz & ownership:** `### Authz` lists backticked actor addresses (e.g. ``- `claims#Persona:Approver` cross-owner(claims#Record:Claim) !owner``). Owned rows default to caller-only visibility unless explicitly widened by `cross-owner(<Record>)`.
- **Preservation of meaning.** Tools rewriting `.aim` files MUST preserve all nodes, edges, relations, rules, modifiers, bindings, and provenance without silently dropping commitments.
- **Older spellings (read, never written):** `## Flow:` / `## Contract:` / `## Output:` (`Process`, `Operation`, `Result`), `## Schema:` (`Record`), `aim-attrs` (`schema`), `## Subintents` / `## Subcomponents` (`## Children`), `kind: binding` sidecars (`### Bindings`).

*Full normative grammar for `(should)`/`over`, `part`/`map`, ownership inheritance, `rough`, `duration`, `unit`, `position`, `modelref`, and `fingerprint`: see `reference/values-and-checks.md`.*

## 4. Facets

A facet is a graph node (`## <FacetType>: <Name>`) with `###` sub-blocks. The twelve Core facets are `Subject`, `Record`, `Operation`, `Process`, `Persona`, `Agent`, `Event`, `Trigger`, `State`, `Knowledge`, `Organisation` and `Result`. Packages can specialize or extend this vocabulary (§4.12).

- **Facet meaning vs. nesting.** A facet means the same thing at every tree depth. Nesting expresses scope and ownership, never organisational membership or build/deploy boundaries.

### 4.0 How a facet is specified

**Rules every facet shares:**

- **Promotion.** Every intent declares its facet type with `nature:`. Check the package’s `### Promotion` rule first (§4.12). For example, a `Capability` can never become an intent. Standard promotion keeps the name, lifts sub-blocks to top-level `##` sections (`### Label` → H1, `### Bindings` → `## Bindings`, `### Relations` → `## Relations`), sets `nature:`, adds the intent envelope, and rewrites every reference to the intent's namespace (§14). A promoted intent MUST NOT also contain a same-named facet of its own type. In `Decides`, `State` moves, `Ends on`, `continues:` and `Schedule`, a promoted intent of the required type can stand wherever a facet address is expected.
- **One type per node.** Each facet or intent has one declared type. A domain name specializes exactly one Core type (§4.12). Actors (`Persona`, `Agent`, `Organisation`) and stored data (`Record`) remain separate facets. Never merge `## Role` and `## Schema` at the top level of one intent.
- **Strict sections.** Each facet allows its declared sub-blocks, additions from loaded packages, and `Label`, `Bindings` and `Relations`. Intents also allow the envelope sections and embedded facets (§3). An unknown section is a hard error (`NATURE_SECTION_INVALID`). For example, an Operation with `### Ensure` instead of `### Ensures` is invalid.
- **Package fallback.** When a domain facet is read through its cached Core origin (§4.12), check the Core rules and report unknown additions on that facet as informational (`PACKAGE_FALLBACK`). The exception applies only to that facet, including its promoted form. Other facets remain fully checked.
- **Placement-scoped facets.** Moving `Knowledge` or a `software` `Style` into a child can narrow its reach. A change to inherited meaning needs owner review (§10, §14). A promoted `State` nests under its Record's intent.
- **Admission policy.** A new Core facet, facet sub-block, verb or relation requires a proposal showing what cannot be checked today, evidence from real models, and complete specification and diagnostics. Removing a Core facet or removing or renaming a Core verb is a breaking change. This policy does not apply to package declarations (§4.12).
- **Deprecated facet spellings.** `Flow` → `Process`, `Contract` → `Operation`, `Output` → `Result` are read everywhere (`##`, `nature:`, `kind:`, filenames, addresses, sidecars) and never written. Duplicate canonical + deprecated names in one intent are a hard error.
- **Work.** Prose saying *work* means `Operation` or `Process` (never an endpoint type of its own).

The following examples quote facets from `examples/claims/` (§§4.2–4.8), `examples/scheduling/` (§4.9), `examples/nasa/` (§4.10) and `examples/diary/` (§4.11).

### 4.1 Subject

**Purpose.** A topic, case, area, or container holding facets and child intents together without being a single Record, Process, or actor (a diary, board, legal matter, project, or module). Performs nothing itself.

**Form.** `### Summary` (required).

**Edges and relations.** A Subject can hold and receive relations. It has no Core work edges. In `software`, actors may `accesses` a Subject intent holding Views.

**Rules.** MUST NOT carry `### Role` or `### Access` or appear in `Authz`. Plain container intents declare `nature: subject` (or a package facet with `Origin: Subject`). May be root or child.

### 4.2 Record

**Purpose.** A structured data entity kept over time: its fields, integrity rules, immutability, and optionally owner-fixed rows or temporal history.

**Form.** `### Summary` (required), `### Schema` (optional `schema` fence), `### Constraints` (optional bullets + at most one `check` fence), `### Immutable` (optional list of field names), `### Rows` (optional closed set of owner-fixed rows; requires a `key` field), `### Period` (optional temporal validity), `### Replaces` (optional superseding link), `### Complete` (optional closed-world marker).

**Example.**
````markdown
## Record: Claim

### Summary

One expense claim an employee hands in.

### Schema

```schema
id: string required unique key
ownerId: ref(claims#Member.id) required owner
amount: decimal required min(0) unit(EUR)
lines: list(part(claims#ClaimLine)) required
status: enum(Submitted, Approved, Returned, Paid) required default(Submitted)
```

### Constraints

```check
amount = sum(lines.amount)
count(lines) >= 1
```

### Immutable

- `ownerId`
````

**Edges.** Declares no edge verbs; `ref(...)` derives `refs` and `part(...)` derives `holds`. Receives `reads`, `mutates`, `refs`, `holds`.

**Periods.** A `date` range includes both dates. A `datetime` range includes its start and excludes its end. Compare instants with their time-zone offsets. See `reference/values-and-checks.md` for open ends and adjacent periods.

**Rules.** Every write MUST satisfy Schema, Constraints, Immutable, ownership, and all States over this Record before committing. A Record with `### Rows` is read-only (no `mutates`, no `State`, no `Entries`). A Record read but never mutated owes supplied contents (§7) unless it has `### Rows`, `Entries`, or is part-only. *Full `check` constraints, `Rows`, `Period`, `Replaces`, and `Complete` grammar: `reference/values-and-checks.md`.*

### 4.3 Operation

**Purpose.** A single unit of work or decision: inputs, authorization, preconditions, guarantees, return shape, and decision outcomes. States outcomes, never implementation mechanics.

**Form.** `### Summary` (required), `### Input` (optional `schema` fence), `### Authz` (optional backticked actor addresses), `### Expects` (optional preconditions + at most one `check` fence), `### Ensures` (optional guarantees with edges), `### Returns` (optional, returned fields in a `schema` fence and/or bullets describing what is returned), `### Decides` (optional outcomes with consequences), `### Criteria` (optional `criteria` fence with first-hit rules + required `otherwise`).

**Example.**
````markdown
## Operation: ApproveClaim

### Summary

An approver approves or returns another person's claim.

### Input

```schema
claimId: ref(claims#Claim.id) required !owner
complete: boolean required
```

### Authz

- `claims#Persona:Approver` cross-owner(claims#Record:Claim) !owner

### Ensures

- The approver decides the claim within five working days of submission — [emits](aim:claims#Event:ClaimDecided), [satisfies](aim:claims#Requirements[FIVE-DAYS])
- The claim records the decision — [mutates](aim:claims#Record:Claim), [satisfies](aim:claims#Requirements[FAIR]), [satisfies](aim:claims#Requirements[RECEIPTS])

### Decides

- **Approved** — every line is supported by a receipt — [emits](aim:claims#Event:ClaimApproved)
- **Returned** — a line lacks its receipt — [mutates](aim:claims#Record:Claim)

### Criteria

```criteria
Approved when complete = true
otherwise Returned
```
````

**Edges.** Declares `reads`, `mutates`, `emits`, `invokes`, `consults`, `subscribes`, `produces`, `needs`, `satisfies` (and `invokes` → `Capability` with `systems`). Input/Returns `part(...)` derives `holds`. Receives `invokes`, `triggers` (and `exposes` with `software`).

**Calculations.** In `check` and Criteria, evaluate parentheses first, then multiplication and division, then addition and subtraction. Within each level, work left to right. Keep values exact through comparison unless intent explicitly specifies rounding.

**Rules.** `### Authz` is permission, never performance (§4.5). Every write is held to the model. An Operation acquiring outside information declares `consults` (Knowledge) or `invokes` (Capability in `systems`). *Full `Decides`, `Criteria`, `check` comparisons, clock (`now`/`today`), and calculation grammar: `reference/values-and-checks.md`.*

### 4.4 Process

**Purpose.** Multi-step ordered work with forks, waits, races, loops, and error recovery. A Process with only `### Summary` is valid (named before its steps are worked out).

**Form.** `### Summary` (required), `### Steps` (optional numbered list), `### Ends on` (optional Events ending the case), `### On Error` (optional recovery prose), plus optional Operation sub-blocks (`Input`, `Authz`, `Expects`, `Ensures`, `Returns`, `Decides`, `Criteria`).

**Example.**
```markdown
## Process: ReimburseClaim

### Summary

From a claim handed in to the money paid.

### Steps

1. The employee hands in the claim — [invokes](aim:claims#Operation:SubmitClaim)
2. The approver decides it — [invokes](aim:claims#Operation:ApproveClaim) — continues: Approved
3. Finance pays it — [invokes](aim:claims#Operation:PayClaim)

### On Error

- A failed payment leaves the claim approved and is retried the next day.
```

**Edges.** Declares `invokes`, `reads`, `mutates`, `emits`, `consults`, `subscribes`, `produces`, `needs`, `satisfies`. Receives `invokes`, `triggers` (and `exposes` with `software`).

**Rules.**
- **Steps & forks.** Steps run in order (`1.`, `2.`, …). A step invoking a deciding Operation names continuing outcomes with `— continues: <Outcome1>, <Outcome2>`. Unlisted outcomes end or branch per the operation's `### Decides`.
- **Who performs a step.** A plain instruction such as “Review the claim” inherits the enclosing Process’s performer, including an Agent. To require a human, have the step invoke work assigned to a Persona and restricted to human roles in `Authz` (§4.5). Step prose alone never assigns work.
- **Cases.** Each run of a Process is one *case* with its own ordered Events. Child cases end with their parent. If several rows could control a rule, the Process MUST identify which one applies.
- **Waiting & races.** A step declaring `subscribes` waits for that case's Event (hearing Events emitted earlier in the same case too). A step subscribing to several Events is a *race* taking whichever arrives first, with `— continues: <Event>` naming which Event continues the sequence. Use the full Event address when the name alone is ambiguous.
- **Ending a case (`### Ends on`).** Lists Events that terminate the case wherever it is; a deadline Trigger with `### Ends: the case` (§4.7) also interrupts and ends the case.
- **Collection steps (`for each`).** `— for each [<list field or Record>] as <var>` runs the step once per item (concurrently, or sequentially with `in order` for lists / `in order of [<field>]` for Records); the next step is the join. `continues:` is forbidden on collection steps.
- **Timed waits.** `— after: <n> <unit>` (`minutes`, `hours`, `days`, `business-days`, `weeks`, `months`, `years`) or `— until [<date/datetime field>]` delays a step in the enclosing `timezone` and `calendar` (§16).
- **Criteria & checks.** Process `### Expects` checks run at case start; `### Criteria` runs when the decision is reached. *Edge-case process semantics: `reference/process-semantics.md`; full `check`/`Criteria` expression grammar: `reference/values-and-checks.md`.*

### 4.5 Persona and Agent

**Purpose.** A `Persona` is a person or a role held by people. An `Agent` is an autonomous actor assigned work in the model. AI or automation used only to implement a step needs no Agent facet. Collectives use `Organisation` (§4.10).

**Form.** Both may have `### Summary`, `### Role` and `### Access`. In Role, `plays` connects actors of the same type. In Access, `invokes` assigns work and `produces` declares responsibility for a Result. In the software package a Persona may also declare `accesses`.

**Example.**
```markdown
## Persona: Approver

### Role

- Decides other people's claims

### Access

- Review submitted claims — [accesses](aim:claims#View:Claims) cross-owner(claims#Record:Claim)
- [invokes](aim:claims#Operation:ApproveClaim)
```

**Human decisions.** An `Agent` may review a change while a `Persona` decides whether to approve it. To reserve a decision for people, assign it to a Persona and list only human roles in its `Authz`. An Agent cannot satisfy a Persona entry. Review checks that the realization enforces the distinction.

**Rules.**
- **Performer resolution:** (1) An actor that `invokes` the work; (2) the Process itself for pure `reads`/`mutates`/`emits` steps; (3) inherited from the nearest enclosing Process. Process steps and work started by a Trigger or an Event subscription are incomplete without a performer.
- **Several performers.** If several actors each declare `invokes` for the same work, any one of them may perform it, subject to the restrictions below. For joint approval, model separate steps, each invoking work assigned to the required actor. One person may hold multiple roles. If the steps require distinct or independent people, state that requirement explicitly. Role and step prose alone assign no work.
- **Permission.** Where `Authz` is present, the performer MUST be permitted by a listed entry and meet its restrictions. Only backticked actor addresses name roles. Permission alone assigns no work. When an Operation or Process omits `Authz`, its designated performers face no additional role restriction. Ownership and all other explicit restrictions still apply. A Trigger starts work and never performs it. See [software 1.1](./packages/software.aim#facet-view) for optional actions offered exclusively through Views.
- **Representation.** An Agent can use `acts-for` to name the Persona or Organisation it represents (§5). Neither `plays` nor `acts-for` transfers work, permissions or row ownership. Check the actual performer.
- **Identity.** Store actor data in a separate Record. Use `nature: agent` for a promoted Agent and `modelref(Agent)` to reference one. A runtime, vendor or AI model is a realization choice unless a requirement constrains it.

### 4.6 Event

**Purpose.** A domain fact that happened, emitted by work and waited on by processes, operations, or deadline triggers. An outside announcement enters through a Trigger (§4.7). The Operation or Process it starts emits the corresponding Event inside the model.

**Form.** `### Summary` (required), `### Payload` (optional `schema` fence; `part(...)` derives `holds`), and in `systems` `### Routing` (optional delivery property bullets).

**Example.**
````markdown
## Event: ClaimApproved

### Summary

An approver approved a claim.

### Payload

```schema
claimId: ref(claims#Claim.id) required
```

### Routing

- Channel: `claims.approved`
- Durable: true
````

**Edges.** Declares none (Payload `part(...)` derives `holds`). Receives `emits`, `subscribes` (`emitted-by` derived). Anchors Triggers (§4.7) and ends cases (`Ends on`, §4.4).

### 4.7 Trigger

**Purpose.** A non-actor entry point starting work on a schedule, deadline, webhook, or external event. Never performs work.

**Form.** Every Trigger requires `### Summary`, `### Kind` and `### Fires`. Fires must contain at least one `triggers` link to an Operation or Process and may include `satisfies` links. Kind may be `schedule`, `deadline`, `webhook`, `event` or a domain kind such as `external`.

A `schedule` or `deadline` also requires `### Schedule`. Use a recurrence such as `cron: <expression>` or `weekly on Monday` for a schedule and an Event anchor for a deadline. Only a deadline may carry `### Ends` with `- the case`.

**Example.**
```markdown
## Trigger: ApprovalDeadline

### Summary

A claim that waits five working days for a decision goes to finance.

### Kind

- deadline

### Schedule

- 5 business-days after [claims#Event:ClaimSubmitted] — unless [claims#Event:ClaimDecided]

### Fires

- [triggers](aim:claims#Operation:EscalateClaim)
```

**Edges.** Declares `triggers`, `satisfies`. Receives none.

**Rules.**
- **Per-case deadlines.** A `deadline` Trigger (`<n> <unit> after [<Event>] — unless [<Event>]`) is armed per case, counts in the enclosing `timezone` and `calendar` (§16), and is disarmed only by its `unless` Event for that case. The anchor is required. The `unless` clause is optional. Each named Event must resolve under §9.
- **Interrupting a case (`### Ends`).** On a `deadline` Trigger only, `- the case` interrupts the running case when the deadline fires, runs the Trigger's `### Fires` cleanup operation, and ends the case and any child cases.
- **Performer.** Work started by a Trigger still owes a performer (§4.5). *Full cleanup & error rules: `reference/process-semantics.md`.*

### 4.8 State

**Purpose.** A finite lifecycle machine over one `required` `enum` field of a Record, enforced on every write.

**Form.** `### Summary` (required), `### Of` (required `<intent>#Record:<Name>.<field>`), `### States` (required list; exactly one `— initial`, optional `— final`), `### Moves` (optional `<From> → <To> — [<Operation|Process>]`; `deleted` allowed as target), `### Only in` (optional, lists the states in which named operations may run, as specified in `reference/resolution-and-context.md`). The universal `Label`, `Bindings` and `Relations` blocks are also allowed (§4.0).

**Example.**
```markdown
## State: ClaimStatus

### Summary

A claim is handed in, then approved or returned, and an approved claim is paid.

### Of

- `claims#Record:Claim.status`

### States

- Submitted — initial
- Approved
- Returned — final
- Paid — final

### Moves

- Submitted → Approved — [claims#Operation:ApproveClaim]
- Submitted → Returned — [claims#Operation:ApproveClaim]
- Approved → Paid — [claims#Operation:PayClaim]
```

**Edges.** Declares and receives no behavioral edges; structural edges to its Record and Operations are derived.

**Rules.** Lives in its Record's intent or a descendant. At most one State per field. Every move's operation MUST mutate that Record. No self-moves; no moves out of a final state except `→ deleted`.

### 4.9 Knowledge

**Purpose.** Reference material consulted by work to decide or inherited down the tree as background context (statutes, flight rules, handbooks, or an Entries collection).

**Form.** `### Summary` (required), `### Source` (optional prose naming where it lives), `### Bindings` (optional; `entries:<Record address>` binds an Entries collection).

**Example.**
```markdown
## Knowledge: SchedulingContext

### Summary

The conventions and examples behind the shift calendar.

### Bindings

- binds: `entries:scheduling#Record:ContextNote`
```

**Edges.** Declares none. Receives `consults` from Operations, Processes, Results (and Views in `software`). May be cited by requirement `from [...]` trailers (§3).

**Rules.** Knowledge may be searched, summarized and interpreted. Binding rules belong in Requirements, Expects or Decides. Knowledge on an intent enters the background context of that intent and its descendants (§10). Keep credentials out of `Source`.

### 4.10 Organisation

**Purpose.** A collective or legal actor that acts as one (a company, department, court, club, review board, or supplier). Distinct from human `Persona` (§4.5).

**Form.** `### Summary` (required), `### Role` (optional bullet; may carry `plays` to a shared Organisation), `### Access` (optional `invokes`, `produces`, and in `software` `accesses`).

**Example.**
```markdown
## Organisation: SpaceX

### Summary

The company that builds and flies the Starship human landing system under contract. It acts in the countdown: it reports when its lander, already in lunar orbit, is ready for the crew.

### Access

- Reports the lander ready — [invokes](aim:nasa.esdmd.artemis3.countdown#Operation:ReportLanderReadiness)
```

**Edges.** Declares `invokes`, `produces`, `plays` (and `accesses` in `software`). Receives `plays`. Named in `Authz`.

**Rules.** Performer and producer rules of §4.5 apply. Tree placement never implies corporate membership. Separate from stored `Record`s (§4.0).

### 4.11 Result

**Purpose.** What work hands over — a court filing, report, recipe, PDF document, data extract, or physical deliverable — named by what it is, never who makes it. Never acts and never kept (storing one uses an Operation that `produces` it and `mutates` a Record). *(Renamed from `Output` in 8.0; `Output` remains accepted as a deprecated spelling, §4.0.)*

**Form.** `### Summary` (required), `### Input` (optional `schema` fence), `### Contains` (optional `schema` fence; absent for free text), `### Constraints` (optional bullets + `check` fence; requires `Contains`; clock allowed since a Result is immutable once handed over), `### Format` (optional bullet starting with `text`, `data`, `document`, `file`, or `physical`, optionally followed by ` — <standard>`), `### Ensures` (optional guarantees with edges), `### Layout` (optional, `document` only, prose arrangement with no edges).

**Example.**
````markdown
## Result: WeeklyReflection

### Summary

A reflection on one week of the diary, made for the person who keeps it.

### Input

```schema
weekOf: date required
```

### Format

- text

### Ensures

- Names every entry it used and says nothing they do not hold — [consults](aim:diary#Knowledge:Journal), [satisfies](aim:diary#Requirements[CITED])
````

**Edges.** Declares `reads`, `consults`, `satisfies` (and `invokes` → `Capability` in `systems`). Input/Contains `part(...)` derives `holds`. Receives `produces` (work or actors; derives `produced-by`) and `needs` (work, and Views in `software`; derives `needed-by`).

**Rules.** Content (`Contains` + `Constraints`) MUST be validated before rendering `Format`. `produces` names the accountable producer, not the mechanism. A `Result` needed by work and produced by nothing in the model is owed from outside (§7). In `software`, a `document` Result inherits the nearest enclosing `Style`.

### 4.12 Declaring facets and packages

Projects extend Core by loading **packages** (`kind: package`) declared under `packages:` in `AGENTS.md` (§16). There is one package definition. **Package frontmatter:** `aim` (`[a-z][a-z0-9-]*`, matching `<aim>.aim`), `kind: package`, `version` (required for catalog packages), optional `includes:` (cycles are `PACKAGE_CYCLE`). A package holds two kinds of content, and each declaration's own form says which it is:

| Declaration | Kind | Without the package |
|---|---|---|
| `## Facet: X` **with** `### Origin` | domain name | read through the cached Core origin (`PACKAGE_FALLBACK`) |
| `## Relation: X` (always has an Origin) | domain name | read as its Core origin, or `related-to` |
| `## Facet: X` **without** `### Origin` | extension | the model needs the package |
| `## Verb:`, `## File Kinds`, `## Core Extensions` | extension | the model needs the package |

One package may hold both kinds (`software` does). **Any package may declare extensions**, project-local and community packages included. "Official" is a catalog mark for packages maintained alongside this specification (`systems`, `software`) so tools implement their checks. **Fallback is per part:** a model that uses only the domain names of a package reads without it (`PACKAGE_FALLBACK`); a model that uses an extension part it cannot load gets `PACKAGE_UNAVAILABLE`, only for the parts it actually uses. A `tier:` field in an older package file is read and ignored.

#### Domain names

A domain name specializes Core in **one flat step** and never adds a verb. Fallback checks the Core origin and the explicit model. A tool without the package cannot verify its `### Requires` rules.

**Domain facet (`## Facet: <Name>` with `### Origin`, PascalCase `[A-Z][A-Za-z0-9]*`):**
- Reserved names forbidden: Core facets, deprecated aliases (`Contract`, `Flow`, `Schema`, `Output`), file kinds (`Intent`, `Mapping`, `Entries`, `Binding`, `Package`), envelope sections (`Summary`, `Requirements`, `Tests`, `Children`, `Dependencies`, `Bindings`, `Relations`).
- `### Origin` *(makes it a domain facet)* — single bullet naming one Core facet (``- `Record` ``).
- `### Summary` *(required)* — one paragraph explaining when to use it.
- `### Adds` *(optional)* — ``- `<SubBlock>` (<optional|required>, <prose|list|schema|refs>) — <description>`` (added `schema` blocks carry parameters only, never a mutable store).
- `### Requires` *(optional)* — three checkable forms:
  1. ``- sub-block `<Name>` ``
  2. ``- sub-block `<Name>`: `<value>` ``
  3. (`Origin: Record` only) ``- field `<name>`: `<type>` [modifiers]`` or ``- field of type `<type>` [modifiers]``. Required fields MUST be written **explicitly** in the model's own `### Schema` so fallback tools never break.

**Naming, addressing, fallback, and collisions:**
- Multi-word facet names use PascalCase in headings/addresses (`## CourtDeadline: ReplyWindow`) and reversible kebab-case in `nature:`, sibling `kind:`, and filenames (`nature: court-deadline`, `<intent>.court-deadline.aim`).
- Links MUST match the declared facet type (`#Evidence:Exhibit`; `#Record:Exhibit` is `ADDRESS_TYPE_MISMATCH` when `legal` is loaded).
- Two facets sharing a Core `Origin` in one intent MUST NOT share a name (fallback uniqueness).
- If a package is unreachable locally, a tool reads each domain name it uses through `origins:` in `AGENTS.md` (`PACKAGE_FALLBACK`, tolerating unknown added sections as informational), or reports `PACKAGE_UNAVAILABLE` if no entry exists.
- If two loaded packages declare the same facet name, `aliases:` in `AGENTS.md` resolves it (`PACKAGE_FACET_COLLISION` otherwise).
- `modelref(Record)` accepts any `Record`-origin facet; `modelref(Evidence)` checks `Evidence` when `legal` is loaded and falls back to `Record` otherwise.

**Package relation (`## Relation: <Name>`, PascalCase).** `### Origin` names one Core relation in a bullet, optionally followed by `reversed`. `### Summary` states the meaning and `### From` and `### To` each give one bullet of admissible types, with backticked alternatives separated by `|`. Each list may name Core types or facets of the declaring package. A Core type admits its package specialisations. Each list must narrow or retain the corresponding Core origin list. `reversed` checks the holder against the origin’s To and the target against its From. The arrow remains **Holder → Target**. Optional `### Label` and `### Inverse Label` are display text. A loaded package relation without a Label uses its split name, and without an Inverse Label uses the Core origin’s Inverse Label, or its forward label for `reversed`.

Use the reversible kebab-case name in a model (`TreatedBy` → `treated-by`). Core relation names, work verbs and their inverses, and the block names `Relation` and `Relations` are reserved. Relation names that collide across loaded packages use `aliases:` (§16). An unavailable package with a cached `origins:` entry falls back to the Core origin, using its Inverse Label if `reversed`. Without that entry, read the relation as `related-to` with the written name as its words, shown as “related to — <name>”. Both cases report `PACKAGE_FALLBACK`. An undeclared name is an error when all relevant packages are available. See §13.

#### Extensions

An extension has no Core equivalent, so a model that uses one needs the package. Extension parts are standalone facets (`## Facet: <Name>` without `### Origin`, with their own sub-blocks), `## Verb:`, `## File Kinds`, `### Promotion` (`standard`/`scoped`/`connected`/`never`), `### Edges`, and `## Core Extensions` (new edges on Core facets toward extension facets, or added sub-blocks on Core facets). Examples: `systems` (`Service`, `Capability`, `kind: mapping`) and `software` (`Software`, `View`, `Style`, includes `systems`).

## 5. Edges and relations

Declare each explicit work edge once at its acting node with `[verb](aim:<address>)` using a full address (`aim:<intent>#<FacetType>:<Name>` or `aim:<intent>`). Backticked addresses without a preceding verb (`Authz`, `Of`, `Dependencies`) are structured references, never edges.

### Closed taxonomy (Core)

AIM Core has **13 edge verbs** and **5 derived inverses**. Authors write 11 verbs as links. Tools derive `refs` and `holds` from schema fields. Disallowed triples are hard errors. Official extensions (`packages/systems.aim`, `packages/software.aim`) extend this table with `exposes`, `navigates`, `accesses`, and Core-to-extension edges.

| Verb | From | To | Meaning | Kind |
|---|---|---|---|---|
| `invokes` | process, operation, persona, agent, organisation (and promoted) | operation, process (and promoted) | Calls or performs work. *(With `systems`: also targets `Capability`.)* | declared |
| `reads` | operation, process, result (and promoted) | record (and promoted) | Reads stored data. *(With `software`: also from `View`.)* | declared |
| `mutates` | operation, process (and promoted) | record (and promoted) | Creates, updates, or deletes stored data. | declared |
| `consults` | operation, process, result (and promoted) | knowledge (and promoted) | Reads or interprets knowledge while work runs. *(With `software`: also from `View`.)* | declared |
| `emits` | process, operation (and promoted) | event (and promoted) | Announces an Event. | declared |
| `subscribes` | process, operation (and promoted) | event (and promoted) | Starts work or waits for an Event in a Process step (§4.4). | declared |
| `plays` | persona, agent, organisation (and promoted) | actor of the same type | Names a shared role of that type. | declared |
| `triggers` | trigger (and promoted) | operation, process (and promoted) | Non-actor origin initiates work. | declared |
| `refs` | schema field | Record field for `ref(...)`, Record for `list(<Record>)` (including promoted Records) | References a row by a unique field or lists rows of a Record. | from schema |
| `holds` | schema field | record (and promoted) | Embedded value via `part(...)`. | from schema |
| `satisfies` | operation, process, trigger, result (and promoted) | requirement item | Declares a contribution to all or part of a requirement. With `software`, a View may also contribute. | declared |
| `produces` | operation, process, persona, agent, organisation (and promoted) | result (and promoted) | Answers for a Result. | declared |
| `needs` | operation, process (and promoted) | result (and promoted) | Requires a Result as input. *(With `software`: also from `View`.)* | declared |
| `triggered-by` | process, operation (and promoted) | caller / trigger / actor | Inverse of `invokes` / `triggers` (and `exposes`). | derived |
| `emitted-by` | event (and promoted) | process / operation | Inverse of `emits`. | derived |
| `satisfied-by` | requirement item | satisfier | Inverse of `satisfies`. | derived |
| `produced-by` | result (and promoted) | work / actor | Inverse of `produces`. | derived |
| `needed-by` | result (and promoted) | work (and `View`) | Inverse of `needs`. | derived |

**Intents as endpoints.** An intent is strictly the endpoint its `nature:` declares (§4.0, §16): `record` (data), `persona`/`agent`/`organisation` (actor), `process`/`operation` (work), `result` (Result), `subject` (container; zero Core edges). Using an intent as a work-edge endpoint its `nature` does not provide is a hard error. Inverses are always derived, never authored.

### Language extension policy

New Core verbs require a proposal with checkable edge need, endpoint types, inverse rule, and diagnostics. A package may declare verbs as extension parts (§4.12). Aliases and domain synonyms are forbidden, and domain names never add verbs.

### Relations

A relation states how things stand to one another. The checker verifies the statement’s form and a person judges its truth. Relations stay outside the work-edge taxonomy and behavioural traceability (§9).

Write one `- [<relation>](aim:<address>)` bullet per statement under `### Relations` on the holder, or `## Relations` on a promoted intent. Use a full facet or intent address, including a declared cross-model address (§8). A promoted intent supplies its endpoint type through `nature:`. An optional prefix `<words> — ` qualifies the relation and is required for `related-to`. An optional source trailer uses the forms in §3 and §6. The model owner or an existing authorised approver confirms a proposed relation by rewriting its trailer as `— from: <approver>, <date>, proposed by <name>, <date>` (§6). Confirmation of a bare `proposed` mark uses `— from: <approver>, <date>, proposed`. The statement and original proposer remain recorded. A relation uses at most one trailer. Work verbs belong in their own blocks and relation names belong in `Relations` bullets or the `relation(...)` modifier.

| Core relation | From | To | Meaning | Inverse label |
|---|---|---|---|---|
| `responsible-for` | Persona, Organisation | any except Result | Is accountable for a thing | answered for by |
| `acts-for` | Persona, Agent, Organisation | Persona, Organisation | Acts on another’s behalf | represented by |
| `member-of` | Persona, Organisation | Organisation | Belongs to a group | has member |
| `about` | Knowledge, Result, Record | any | Concerns a thing | described in |
| `same-as` | any except Persona | any except Persona | Denotes the same thing, including an Organisation in another model | same as |
| `related-to` | any | any | Holds the relation stated by the required words | related to |

`RELATION_RESTATES_LINK` is a note for the same explicit relation written twice. Match the holder and target addresses in order, declared relation name, and qualifying words. A work edge and relation can share endpoints, such as `invokes` and `responsible-for`. Plain references, parent links, and Requires entries have their own meanings. A shared package origin is insufficient to identify a duplicate.

**No inference.** Each relation shown has an explicit `Relations` bullet, annotated Record reference declaration, or written row link (§6). The arrow runs from holder to target, including in fallback. An inverse label describes the same statement. Relations derive no additional statements or work edges. `same-as` leaves both nodes intact, with no identity chaining, merging or propagation. A declaration on a Record reference supplies the relation name for explicit values of that field and implies no other links between the records’ rows. Tools can choose their own visual styling.

## 6. Entries

A `kind: entries` file holds rows of a `Record` (or `Record`-origin package facet) written directly in AIM — a second brain, team meeting minutes, diaries, legal exhibits, incident logs, or operational notes explaining a system.

- **Two file shapes (never both):**
  - **List** holds rows of one Record. For a facet, use `record: <intent>#<RecordType>:<Name>` in `<intent>.<RecordName>.entries.aim`. For a promoted Record, use `record: <intent>` in `<intent>.entries.aim`.
  - **Document** (`subject: <Record address>[<ID>]` in frontmatter, named `<intent>.<label>.entries.aim`): holds the subject's own entry plus entries of related Records (decisions, actions, observations) that link back to it via a `ref(...)` field.
- **Entry form:** `## <RecordName>: <ID>` starts a row. A promoted Record’s list uses `## Entry: <ID>`. IDs allow letters, digits, hyphens and underscores, e.g. `2026-11-28-a1`. Structured fields are bullets `- <field>: <value>`. Long human prose lives in `### Text: <field>` (optionally tagged with a language code such as `### Text: body (en)`), kept verbatim as written. Links to other rows use `[<label>](aim:<intent>#Record:<Name>[<ID>])`; links into a text may cite a named anchor `at #<name>`. Entries files are never scanned for behavioral edge tokens.

A Record Schema MAY annotate a `ref(...)` or reference list to a Record with one `relation(<name>)`. The declared relation applies between the holder and target Records and labels the explicitly written links in that field in Entries or stated `Rows`. It uses the same endpoint checks as a relation bullet and retains the field’s ordinary reference semantics. For `relation(related-to)`, the field label or name supplies the words. `modelref(...)` keeps its own reference semantics (§3).

### Who said each line

A line with no origin mark is attributed to the author by convention. The line alone cannot authenticate its author. Every heading, field line, or `### Text:` block may end with one provenance trailer:

| Trailer | Meaning |
|---|---|
| `— from: proposed by <name>, <date>` | Added by an assistant or agent on its own; stays unconfirmed until whoever the collection's rules name confirms it (a confirmed line keeps who proposed it). |
| `— from: <words>` or `— from [<address>]` | Records the human source, testimony, or cited row/Knowledge behind the line. |

- **Authority & integrity.** An agent MUST NEVER remove an origin mark or silently edit a line it did not write. Files referenced by `file` fields can carry a `fingerprint(<fileField>)` (`sha256:...`) verified against the file on disk. A Record cannot hold both `### Rows` and `Entries`. *Full edge-case Entries rules (anchors, multi-language conflict checks, standing, validation): `reference/entries.md`.*

## 7. Dependencies and supplied material

- **External capabilities & services** (`packages/systems.aim`): `## Dependencies → ### Requires` declares `- <Capability> as <Alias>`, resolved by a `kind: mapping` file (`## Map: <Alias>`, `### Target`, `### Operation Map`) or inline `### Bindings`. Connected provider intents (`nature: service`) are read-only and never rewritten.
- **Supplied material:** Copy, media, seed data, and read-only Records not mutated in-model are supplied by the owner and preserved verbatim; realization MUST NOT invent missing supplied content.

*Full supplied-rows JSON profile and made vs. handed-over rules: `reference/review-and-evolution.md`.*

## 8. Graph identity and derivation

The graph is derived by scanning all `.aim` files under `aim_root` (excluding `specs/`). Tree position determines ownership but does not constrain cross-intent or cross-level edges.

- **Canonical addresses:** `<intent>` (promoted intent), `<intent>#<FacetType>:<Name>` (facet), `<intent>#<Record>.<field>` (Record field), `<intent>#<field>` (promoted Record field), `<intent>#Requirements[<LABEL>]` (requirement), `<Record address>[<key>]` (row, percent-encoded if needed), `<model>/<address>` (cross-model reference via `AGENTS.md` `models:`).
- **Schema fields.** `claims#Claim.status` is the Record field address. A structured reference such as State `Of` uses the typed Record address followed by the field (`claims#Record:Claim.status`). Other schema fields are distinguished by facet, block and field name, so `Input` and `Returns` may each have an `amount`.
- **Written relations.** Tools collect explicit relation statements separately from work edges, retaining their trailers and source location. Inbound views point back to the same statement (§5).
- **Derived sets:** Inverse edges (`triggered-by`, `emitted-by`, `satisfied-by`, `produced-by`, `needed-by`), `refs`/`holds` from Schemas, structural links (State, Trigger anchors, requirement `from`, `modelref`, entry backlinks), and per-node Context (§10).

## 9. Resolution and traceability

- **Canonical resolution:** Every edge, relation, `ref()`, `part()`, `Authz`, `State`, `Trigger`, and `from [...]` address resolves deterministically by exact namespace and declared facet type (`ADDRESS_TYPE_MISMATCH` if types differ; deprecated spellings map per §4.0). Cross-model addresses resolve through `AGENTS.md` `models:`. A relation to a declared model that is unavailable remains written and reports `MODEL_UNVERIFIABLE`. A view can show a placeholder until the target is available.
- **Level 1** checks syntax and the minimum intent envelope (§17).
- **Level 2** checks graph resolution. It requires zero hard errors. If a declared external model is unavailable, Level 2 may still pass when all other checks pass and every unchecked reference is reported with `MODEL_UNVERIFIABLE`, its source location and target address. The result must disclose any unchecked references and any use of `PACKAGE_FALLBACK` (§4.12), including what could not be checked.
- **Level 3** verifies individual claims about the bound realization through independent, read-only review (§§11–12). Identify the evidence for each conclusion. A claim is verified only within the scope that the evidence supports, with no dangling binding or unresolved drift affecting it. Report a requirement as verified only when the evidence covers it in full. State the scope reviewed and distinguish failures from gaps in evidence.
- **Traceability.** A `satisfies` edge records a claim. Checking its endpoints establishes the link. Evidence that the requirement holds comes from review (§12). Traceability runs from `Requirements` via derived `satisfied-by` to behavioral nodes (`Operation`, `Process`, `Trigger`, `Result`, and `View` in `software`), their `reads`/`mutates`/`consults`/`emits`/`produces`/`needs` chains, and entry points (actors, Triggers). `State`, `Style`, rows, relation statements, and requirement `from` trailers stay outside behavioral traceability.

## 10. Context

Knowledge is written. Context is derived from the links and the tree (§8). A tool may cache a reader’s context and must derive it again when the model changes.

### The context of a node

A node is an intent, a facet, a labelled Requirements item or a row. Its context has six parts.

| Part | Holds | Derived from |
|---|---|---|
| Itself | The node, and the Summary and Requirements of the intent it belongs to | §17 |
| What it names | The targets of its edges and references, including requirements named by `satisfies`, consulted Knowledge and confirmed outbound relations | §3, §5 |
| Where it comes from | All sources cited by its requirements or by requirements it names through `satisfies` | §3 |
| What is said about it | The rows that link to it through a reference field or a `modelref` field | §3, §6 |
| What governs the work | For an Operation or Process, each State that names it in `Moves` or `Only in`, or governs a field of a Record it `mutates` | §4.8 |
| The background above it | The Knowledge declared on its intent and on that intent's ancestors | §4.9 |

- **Derived, never authored.** No file, block or edge holds a context. A tool computes it, and two tools derive the same parts from the same resolved project for a reader with the same access.
- **Fixed rules.** Each part follows the rule in its row. Sources can be reached through a requirement, and background can come from any ancestor. A question beyond these parts shows the path its answer took.
- **In reach, not read in full.** Small bodies are read whole; large collections are searched via *where it comes from* and *what is said about it*.
- **Access & marks hold.** Context obeys ownership/access rules and preserves every `— from:` origin mark (§6). Proposed relations stay in review. Inbound relations can be displayed as backlinks to the written statement.
- **Context informs.** It never decides (§4.9). A rule found only in the context is not a commitment, and a review asks for the requirement.
- **Reach by placement.** Background `Knowledge` inherits down the intent tree (missing background reports `BACKGROUND_UNAVAILABLE`); links do not import another intent's background.

For `scheduling#Operation:ListShiftsForDate` of `examples/scheduling/`:

| Part | Holds |
|---|---|
| Itself | The operation, and the Summary and Requirements of `scheduling` |
| What it names | `OVERNIGHT-DATE`, through `satisfies` |
| Where it comes from | The entry `OvernightShift`, the source of `OVERNIGHT-DATE` |
| What is said about it | The entry `OvernightShift`, through `explainsOperation` |
| What governs the work | No applicable State |
| The background above it | `SchedulingContext`, the collection of notes |

## 11. Who may write what

Recording entries (§6) is ordinary use of the model. Access, validation and provenance rules still apply. Changing a Record’s Schema, its fixed Rows or a requirement is authoring intent. Review stays read-only.

AIM separates three acts by what each may write.

| Act | May write | May not write |
|---|---|---|
| **Authoring intent** | `.aim` files (intents, facets, edges) and bindings when known | Reality (code, procedures, documents, or data) |
| **Realizing intent** | Reality and its inline `### Bindings` | Intent (never silently edit the model to fit reality) |
| **Reviewing** | Nothing — cold, read-only comparison of reality against intent | Either side (review and repair never share a turn) |

- **Separated acts, not job titles.** One person or assistant may perform all three at different times (software-agent conventions live in `guides/coding-agents.md`).
- **Changing intent.** File access, an assignment through `invokes` or permission under `Authz` alone cannot authorize a change of intent (§1). If authority is unclear, keep the change as a proposal.
- **Cold review.** Independent verification requires a fresh, read-only context separate from the session that built the realization. The same person or AI model may review in a separate session.
- **No silent invention.** Realization may choose how to meet a commitment. It MUST NOT invent material behavior or widen permissions. Authoring repairs hard errors before proposing and never assigns performers merely to clear a finding.

## 12. Bindings and review

Inline `### Bindings` on a facet (or `## Bindings` on a promoted intent) map intent nodes to realization sites using a path with an optional `#symbol` or a `<scheme>:<locator>` string — e.g. ``- binds: `procedures/onboarding.md#verify-id` — as: procedure`` or ``- binds: `src/tasks/create.ts#createTask` — as: handler`` — plus specified schemes `rows-json:<path>` and `entries:<Record address>`. Bindings are optional at Level 1/2 and enable bounded Level-3 graph-diff review (`DANGLING_BINDING`, `MISSING_EDGE`, `EDGE_MISMATCH`, `UNDECLARED_EDGE`, `AMBIGUOUS_BINDING`) and stated-row review. Changing any node computes its **impact set** (inbound edges + affected States/Styles/comparisons/rows). *Full review tables and verification modes: `reference/review-and-evolution.md`.*

**Shared requirements.** When shared requirements change, tools MUST produce one consolidated impact report for the change. Show each revised requirement once, with its previous and current wording and a summary of affected intents, work and bound realization sites. Make the details available on demand. Impact identifies what to review. Verification still requires evidence (§9).

**Verification after a change.** Retain verification for unaffected claims within their original scope. For each affected claim, re-evaluate applicable evidence against the revised commitment. Request additional evidence only for what remains unresolved. A previous verdict alone cannot verify a changed commitment.

## 13. Diagnostics

Assess model conformance over the complete resolved project graph (§9). Checking one file alone cannot establish it. Conforming checkers separate **Hard errors** (invalid model), **Data validation errors** (invalid Entries/rows), **Review/Handoff findings**, and **Informational notes** (orphans, coverage gaps, deprecation, `PACKAGE_FALLBACK`). Complete lists and stable codes live in `reference/diagnostics.md` and `reference/diagnostic-codes.md`.

## 14. Evolution

**ADD** creates an intent. **EXTEND** changes an existing intent, including additions, revisions and removals. When a requirement is rewritten, revisit every satisfier. Flag each unchanged one as a *stale satisfier* for explicit confirmation, even if only the wording changed.

**Proposed changes.** A proposed replacement or withdrawal leaves the confirmed requirement in force until the change is approved. Rejecting or withdrawing the proposal leaves that requirement unchanged.

**Changing a shared requirement.** Every direct reference (§3) automatically resolves to the current confirmed declaration at its original address. Editing that declaration updates all uses without rewriting child files or requiring approval at each use. Include every reusing intent in the impact report (§12). A missing or unconfirmed target remains an error. A separate requirement that cites the original with `from` keeps its own wording and follows the stale source rule (§3).

**Refinement.** A refinement preserves meaning when it makes existing intent more explicit and leaves the same commitments in force. A detail that requires something the existing intent leaves open introduces a new commitment, even if both rules can be met together. Make any change in commitments explicit.

For example, “Notify every claimant of the decision” already covers unsuccessful claimants. Requiring email adds a commitment if the channel was open. A phone call alone could meet the original rule and fail the new one. Check the reverse as well. Replacing “every claimant” with “successful claimants” would let some people go without notice.

A structural transform (promotion, split, move, merge or rename) MUST preserve meaning. Repoint all affected references, update `## Children` and preserve relations, provenance, bindings and their locators. Check effective Knowledge sources and reach, and inherited Style where applicable. If a reference cannot be preserved, stop the transform. A change in commitments requires owner review. Moving content never silently confirms it (§15).

**Promotion.** Reuse an applicable confirmed requirement (§3). If none applies, pause the move until the owner supplies or approves one. Every new commitment made during promotion needs that approval. A `modelref` follows an explicitly identified, same-type promotion. Typed row links follow a Record move only when they still identify the same row. Even on a line written by someone else, an authorized move updates only the address. Preserve all words, labels and provenance (§6).

**Adopting 8.2 (breaking).** Review the [changes from 8.1](./reference/versions.md#approved-for-82-unreleased) before upgrading (§16). An independently stored Record that lacks a suitable identifier needs an explicit identity decision. Migration must never invent one.

**Adopting 8.0 (breaking):**
1. Add required `nature:` to every intent (`nature: subject` for plain containers).
2. Declare `packages:` in `AGENTS.md` (`systems` for `Service`/`Capability`/`mapping` and an Event's `### Routing`; `software` for `Software`/`View`/`Style`, automatically including `systems`; `work` for `Project`).
3. Separate any 7.0 intent combining `## Role` and `## Schema` into an actor intent plus a `## Record:` facet.
4. `Output` remains accepted as a deprecated spelling of `Result` (§4.0).

*Full transform checklists, deprecated spelling rewrites, and 7.0 upgrade preview: `reference/review-and-evolution.md`.*

## 15. A model made from what is at hand

Reverse capture recovers intent from existing code, documents or human testimony. Survey the sources and draft the intent tree in `.aim` files marked `provenance: inferred`, with inline bindings to every discovered site. Leave the realization unchanged. The project decides when to review the tree. Each intent stays inferred until confirmed. Testimony defaults to `needs-human-check` until confirmed. *Full rules: `reference/review-and-evolution.md`.*

## 16. Files and project bootstrap

All AIM files end in `.aim` (YAML frontmatter + CommonMark Markdown + one H1).

| Frontmatter key | Meaning |
|---|---|
| `aim` | Required lowercase dotted namespace (or `[a-z][a-z0-9-]*` for `kind: package`) |
| `kind` | Required: `intent`, Core or kebab-case facet kind, `package`, `entries`, `mapping` (`systems`), or deprecated `binding` |
| `nature` | **Required and authoritative on every `kind: intent` file** — one Core or kebab-case package facet name. A root may have any permitted type. A child’s type is independent of its parent’s, subject to the facet’s placement and promotion rules (§4.0, §4.12). |
| `parent` | Parent namespace (required on child intents) |
| `provenance` | The file’s confirmation status (§15). `inferred` means unconfirmed. Absent or `confirmed` means confirmed. File status leaves individual proposals and approvals unchanged (§3) and grants no authority (§1). |
| `timezone`, `calendar` | IANA time zone (`Europe/Zurich`) and country or region code (`CH-ZH`, `DE`), inherited down-tree. `business-days` counts Monday through Friday excluding public holidays in that calendar. |
| `record` / `subject` | On `kind: entries`: list Record address or document row address (never both) |
| `version`, `includes` | On `kind: package`: SemVer (a missing patch means zero), included packages (`tier` in older files is read and ignored) |
| `display` | Optional display name that overrides the H1 in tools |
| `owner` | Optional identity used to route findings |
| `status` | `draft`, `review`, `approved` or `deprecated`. Absent means unspecified. |
| `tags`, `approved_by`, `approved_at` | Optional discovery tags, approver and approval date |

Tools ignore unknown frontmatter keys. Project keys MUST NOT redefine AIM keys. AIM source files have no per-file `spec` or language `version`. On `kind: package`, `version` identifies the package release.

**Root `AGENTS.md` example for 8.2**

```yaml
---
aim_version: "8.2"
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
packages:
  legal: https://intentmodel.org/packages/legal.aim
---
```

The project’s root `AGENTS.md` declares the governing `aim_version`. Writers MUST quote it. Readers also accept older unquoted declarations and compare the original dotted components as integers, so `8.10` follows `8.9`. An upgrade requires explicit owner approval and a changed declaration.

Use `aim_root` (default `./aim/`) to locate the model. Check `<aim_root>/specs/spec.md` first, then look for the matching published specification and modules. A URL or cache update cannot change the project version. If no matching version is available, report the mismatch and pause model edits. Keep cached copies verbatim.

Quote a package’s `version` when writing it. Read quoted or unquoted versions from the original text. Compare numeric components as integers. For example, `1.1` denotes `1.1.0`, while `1.10` is a different release. A catalog entry must identify the package and version it serves.

Resolve declared packages and their transitive includes from `<aim_root>/specs/packages/<name>.aim`, a local path or a URL (§4.12). Optional maps are `origins:` for cached Core origins, `aliases:` for conflicting package names and `models:` for external models (§8). Each `models:` entry maps a short name matching `[a-z][a-z0-9-]*` to the model’s location. The `specs/` directory is reserved.

## 17. Layout and tree

- **Files:** `<intent>.aim` (intent); `<intent>.<kebab-kind>.aim` (sibling facet or `mapping`); `<intent>.<RecordName>.entries.aim` (facet list), `<intent>.entries.aim` (promoted Record list), `<intent>.<label>.entries.aim` (document); `specs/packages/<name>.aim` (cached packages). Generic names (`aim.aim`, `intent.aim`, `schema.aim`, `mapping.aim`, `binding.aim`, `package.aim`) are hard errors.
- **Co-location.** Sibling facets, mappings and Entries belong in the directory of their intent. They create no child intents.
- **Tree:** Root directory matches full namespace; each child extends its parent by one segment in a nested directory matching `parent:`. Discover children by matching `parent:` in the nested intent directories. Header identity and path MUST agree. When present, `## Children` lists exactly those children in presentation order.
- **Minimum intent envelope.** Each intent needs valid `aim`, `kind: intent` and `nature:` frontmatter, one H1, a Summary paragraph and at least one `## Requirements` bullet. A child may meet this minimum with references to applicable ancestor requirements (§3), local declarations or both.
