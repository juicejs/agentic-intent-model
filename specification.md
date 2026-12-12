# Agentic Intent Model (AIM) v8.1

## 1. The picture

AIM is an open, checkable format for **shared context** between humans and AI agents. A model describes any subject — an organisation, a software product, a legal matter, a space mission, a business process, or personal records — through its commitments, data shapes, recorded entries, and typed relationships. Every `.aim` file is plain Markdown with YAML frontmatter that projects an underlying node-and-edge graph.

AIM Core is **100% domain-neutral**: **11 universal facets**, **13 edge verbs** and **6 Core relations** model any subject coarsely with zero software bias. What a field or project needs beyond Core it loads on demand from **packages** (§4.12) — official extensions (`systems`, `software`) or domain catalog packages (`legal`, `aerospace`, `work`, `healthcare`). Detailed grammar for advanced features lives in four on-demand normative modules under `reference/` so agents load a slim Core spec first (~10k tokens) and pull deeper modules only when needed.

| The question | Where the answer is written | § |
|---|---|---|
| What is this subject, topic, or container? | Subject (and every intent, with its Summary and `nature`) | 4.1, 16 |
| What must hold, how strongly, and why? | Requirements: each a "must" or a "(should)", with its source | 3 |
| Who is involved? | Persona, Organisation | 4.5, 4.10 |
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

Five invariants hold for every model:

- **Everything has an address.** Every intent, facet, field, requirement, and row has one canonical address (§8).
- **What is written is kept apart from what is derived.** Only `.aim` files are authored. The graph, inverse edges, backlinks, impact sets, and **shared context** of any node are derived automatically — never written by hand (§8, §9, §10).
- **What is checked is kept apart from what is judged.** Checkers verify the form of relations, including names and endpoints. People judge the claims they express. Shapes, work edges, comparisons, and links are mechanically checked (§5, §12).
- **Words are kept apart from readings.** Human testimony stays as written; AI proposals carry `— from: proposed by <name>, <date>` until confirmed (§5, §6).
- **Nothing is invented or changed silently.** Gaps become owner questions; drift is resolved explicitly by fixing reality or revising intent (§11).

**On-demand normative modules** (load only when your model uses these features):
- `reference/values-and-checks.md` — advanced scalar types (`rough`, `duration`, `unit`, `position`, `modelref`, `fingerprint`), `part`/`map`, ownership (`owner`, `cross-owner`, `!owner`), `(should)`/`over`, `Criteria`/`check` comparisons & calculation, and Record `Rows`/`Period`/`Replaces`/`Complete`.
- `reference/process-semantics.md` — case lifecycle, races, `Ends on`, `for each` collection loops, timed waits (`after:`/`until`), and interrupting deadlines (`### Ends`).
- `reference/entries.md` — full `kind: entries` grammar, origin trailers, multi-language texts, anchors (`at #name`), and file fingerprints.
- `reference/review-and-evolution.md` — supplied-rows JSON profile (§7), Level-3 graph-diff & stated-row review (§12), evolution transforms & 7.0/8.0 migration (§14), and reverse encoding (§15).
- `reference/resolution-and-context.md` — verbatim parser-grade rules for canonical address resolution (§8, §9), derived context reach/backlinks/questions (§10), `State` (§4.8), and `Result` (§4.11).
- `packages/` — official extensions (`systems.aim`, `software.aim`) and starter domain packages (`legal.aim`, `aerospace.aim`, `work.aim`, `healthcare.aim`), indexed in `packages/index.json`.

### Authority

- **`.aim` files** under `aim_root` are the sole behavioral authority, including work edges and written relation statements. The derived graph is never a competing authority.
- **Entries files (§6)** are authoritative for recorded rows, values, links, and provenance — never for behavior.
- **Other documents** (`.md`, `README.md`, `AGENTS.md`, chat logs, code comments) explain or onboard and MUST NOT introduce behavioral requirements; behavior stated only there is drift.
- **Bindings (§12)** authoritatively locate realizations and carry their own provenance, but never define behavior.
- **Metadata** about process, review status, or tooling belongs in frontmatter or external tools, never in behavioral bodies.

## 2. Whole models

Complete, checked AIM 8.1 models live under `examples/` (with `python3 examples/check.py` checking the five core models):

- **`examples/diary/`** — Core-only personal journal (`nature: subject`) with stated `Mood` rows, `Entries` with AI proposal marks, and a `Result` (`Output`).
- **`examples/board/`** — Core-only meeting minutes (`nature: subject`) as a document `Entries` file with decisions, actions, and proposal provenance.
- **`examples/claims/`** — Expense reimbursement workflow (`packages: [software]`) with `Persona` (`plays`), `Record` (`Constraints`, `Immutable`), `State`, `Operation` (`Decides`/`Criteria`), `Process`, `Trigger`, and `View`.
- **`examples/scheduling/`** — Software module (`packages: [software]`) with `Knowledge` bound to `Entries` explaining an operation via `modelref` (the worked Shared Context example of §10).
- **`examples/incidents/`** — Operations incident register (`nature: subject`) with temporal `Period`, `Replaces`, file `fingerprint(...)`, and proposed causes.
- **`examples/legal/`** — Domain-package model (`packages: [legal]`, zero software words): `Matter`, `Evidence`, `Regulation`, `Filing`, and `CourtDeadline`.
- **`examples/nasa/`** — Multi-package 14-intent organisation tree (`packages: [aerospace, software]`): `Organisation`, `Mission`, `Directive`, `Telemetry`, `Process`, `Software`, `Service`, `Capability`, and `kind: mapping`.

## 3. Statements and values

- **Headings.** H1 (`# <Title>`) is the display name. H2 introduces intent envelope sections (`## Summary`, `## Requirements`, `## Tests`, `## Children`, `## Dependencies`, `## Bindings`, `## Relations`), lifted sections of the intent's `nature`, or facets (`## <FacetType>: <Name>`). H3 introduces facet sub-blocks.
- **Sections of promoted intents.** Because every intent is a promoted facet declared by `nature:` (§4.0, §16), it may carry that facet's sub-blocks as top-level `##` sections (`### Label` lifts to H1, `### Bindings` to `## Bindings`, and `### Relations` to `## Relations`). Any top-level section outside the intent envelope and outside `nature`'s allowed sub-blocks is a hard error (informational only in package fallback mode, §4.12).
- **Facet names.** MUST match `[A-Za-z][A-Za-z0-9_]*` (ASCII identity). Human-readable display names in any script use `### Label` (facets), `label("…")` (fields), or quoted labels after enum values (`InPruefung "In Prüfung"`). Labels are display-only and never affect resolution.
- **After the facet heading.** Immediately followed by `### Summary`, or `### Label` then `### Summary` (exception: a `Persona` used only for `### Role`/`### Access`).
- **Requirements.** Bullets `- **LABEL** — <text>` (labels `[A-Za-z][A-Za-z0-9_-]*`, unique per intent). Every requirement is a "must" unless marked `(should)` after the label (with optional `over [<label>]` precedence). A bullet may end with one source trailer: `— from [<address>]` (naming a `Knowledge`, ancestor `Requirements[LABEL]`, `Event`, or row) or `— from: <words>` (including `— from: proposed by <name>, <date>`). Requirements MUST NOT carry edge tokens.
- **Relation bullets.** Each bullet in `Relations` names one relation and target. A bullet may carry a `from` trailer (§5).
- **Schema properties.** Fenced `schema` code blocks with one field per line: `<name>: <type> [modifiers]`.
  - **Core types:** `string`, `integer`, `decimal`, `number`, `boolean`, `date`, `datetime`, `email`, `url`, `phone`, `file`, `enum(a, b)`, `list(<type>)`, `map(<type>)`, `ref(<intent>#<Record>.<field>)` (derives `refs`), `part(<intent>#<Record>)` (derives `holds`), plus advanced types `duration`, `position`, `modelref(<Kind>)`, `fingerprint(<fileField>)`.
  - **Core modifiers:** `required`, `optional`, `unique`, `key` (on one `required unique` non-file scalar/enum field), `default(<val>)`, `min(n)`, `max(n)`, `owner`, `!owner`, `rough`, `unit(<U>)`, `label("…")`, `relation(<name>)` (Record reference fields only, §5–§6).
  - **Authz & ownership:** `### Authz` lists backticked actor addresses (e.g. ``- `claims#Persona:Approver` cross-owner(claims#Record:Claim) !owner``). Owned rows default to caller-only visibility unless explicitly widened by `cross-owner(<Record>)`.
- **Preservation of meaning.** Tools rewriting `.aim` files MUST preserve all nodes, edges, relations, rules, modifiers, bindings, and provenance without silently dropping commitments.
- **Older spellings (read, never written):** `## Flow:` / `## Contract:` / `## Output:` (`Process`, `Operation`, `Result`), `## Schema:` (`Record`), `aim-attrs` (`schema`), `## Subintents` / `## Subcomponents` (`## Children`), `kind: binding` sidecars (`### Bindings`).

*Full normative grammar for `(should)`/`over`, `part`/`map`, ownership inheritance, `rough`, `duration`, `unit`, `position`, `modelref`, and `fingerprint`: see `reference/values-and-checks.md`.*

## 4. Facets

A facet is a graph node (`## <FacetType>: <Name>`) with H3 sub-block properties. **AIM 8 Core defines eleven domain-neutral facets** (§4.1–§4.11): `Subject`, `Record`, `Operation`, `Process`, `Persona`, `Event`, `Trigger`, `State`, `Knowledge`, `Organisation`, and `Result`. Beyond Core, **facets are open through packages (§4.12)** — including official extensions `systems` (`Service`, `Capability`, `kind: mapping`) and `software` (`Software`, `View`, `Style`, including `systems`), plus domain catalog packages (`legal`, `aerospace`, `work`, `healthcare`).

- **Facet meaning vs. nesting.** A facet means the same thing at every tree depth. Nesting expresses scope and ownership, never organisational membership or build/deploy boundaries.

### 4.0 How a facet is specified

**Rules every facet shares:**

- **Universal promotion (one thing in two sizes).** Every intent is a facet grown to its own file, whose `nature:` declares its facet type (Core or package). Promotion keeps the name, lifts sub-blocks to top-level `##` sections (`### Label` → H1, `### Bindings` → `## Bindings`, `### Relations` → `## Relations`), sets `nature:`, adds the intent envelope, and rewrites every reference to the intent's namespace (§14). A promoted intent MUST NOT also contain a same-named facet of its own type. Where syntax expects a facet address (`Decides`, `State` moves, `Ends on`, `continues:`, `Schedule`), a promoted intent address is equally accepted.
- **One origin, always separate.** Every facet and every intent has strictly one origin. Actors (`Persona`, `Organisation`) and stored data (`Record`) ALWAYS remain separate facets — never merge `## Role` and `## Schema` at the top level of one intent.
- **Strict sub-blocks.** Facets and promoted intents allow only their declared sub-blocks (plus `Label`, `Bindings`, `Relations`, and on intents the envelope sections and embedded facets). Unknown sub-blocks are hard errors — except in package fallback mode, where unknown added sub-blocks are informational (§4.12).
- **Placement-scoped facets.** Promoting `Knowledge` background or `Style` (in `software`) into a child narrows its subtree reach (§10, §14). A promoted `State` nests under its Record's intent.
- **Admission policy.** New Core facets (and Core verbs and relations) require a proposal proving uncheckable need, real-model evidence, and complete spec/diagnostics. Packages follow §4.12 with no gate, whatever they declare.
- **Deprecated facet spellings.** `Flow` → `Process`, `Contract` → `Operation`, `Output` → `Result` are read everywhere (`##`, `nature:`, `kind:`, filenames, addresses, sidecars) and never written. Duplicate canonical + deprecated names in one intent are a hard error.
- **Work.** Prose saying *work* means `Operation` or `Process` (never an endpoint type of its own).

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
An expense reimbursement claim submitted by an employee.

### Schema
```schema
id: string required unique key
submitter: ref(claims#Member.id) required owner
total: decimal required min(0)
status: enum(draft, submitted, approved, paid) required default(draft)
```

### Immutable
- `submitter`
````

**Edges.** Declares no edge verbs; `ref(...)` derives `refs` and `part(...)` derives `holds`. Receives `reads`, `mutates`, `refs`, `holds`.

**Rules.** Every write MUST satisfy Schema, Constraints, Immutable, ownership, and all States over this Record before committing. A Record with `### Rows` is read-only (no `mutates`, no `State`, no `Entries`). A Record read but never mutated owes supplied contents (§7) unless it has `### Rows`, `Entries`, or is part-only. *Full `check` constraints, `Rows`, `Period`, `Replaces`, and `Complete` grammar: `reference/values-and-checks.md`.*

### 4.3 Operation

**Purpose.** One atomic unit of work or decision: inputs, authorization, preconditions, guarantees, return shape, and decision outcomes. States outcomes, never implementation mechanics.

**Form.** `### Summary` (required), `### Input` (optional `schema` fence), `### Authz` (optional backticked actor addresses), `### Expects` (optional preconditions + at most one `check` fence), `### Ensures` (optional guarantees with edges), `### Returns` (optional `schema` fence), `### Decides` (optional outcomes with consequences), `### Criteria` (optional `criteria` fence with first-hit rules + required `otherwise`).

**Example.**
````markdown
## Operation: ApproveClaim

### Summary
An approver decides whether a submitted expense claim is approved or returned.

### Input
```schema
claimId: string required ref(claims#Claim.id)
```

### Authz
- `claims#Persona:Approver` cross-owner(claims#Record:Claim) !owner

### Ensures
- Status is updated — [mutates](aim:claims#Record:Claim), [satisfies](aim:claims#Requirements[APPROVAL])
- Decision is announced — [emits](aim:claims#Event:ClaimApproved)
````

**Edges.** Declares `reads`, `mutates`, `emits`, `invokes`, `consults`, `subscribes`, `produces`, `needs`, `satisfies` (and `invokes` → `Capability` with `systems`). Input/Returns `part(...)` derives `holds`. Receives `invokes`, `triggers` (and `exposes` with `software`).

**Rules.** `### Authz` is permission, never performance (§4.5). Every write is held to the model. An Operation acquiring outside information declares `consults` (Knowledge) or `invokes` (Capability in `systems`). *Full `Decides`, `Criteria`, `check` comparisons, clock (`now`/`today`), and calculation grammar: `reference/values-and-checks.md`.*

### 4.4 Process

**Purpose.** Multi-step ordered work with forks, waits, races, loops, and error recovery. A Process with only `### Summary` is valid (named before its steps are worked out).

**Form.** `### Summary` (required), `### Steps` (optional numbered list), `### Ends on` (optional Events ending the case), `### On Error` (optional recovery prose), plus optional Operation sub-blocks (`Input`, `Authz`, `Expects`, `Ensures`, `Returns`, `Decides`, `Criteria`).

**Example.**
```markdown
## Process: ReimburseClaim

### Summary
End-to-end expense claim handling from submission to payment.

### Steps
1. Employee submits — [invokes](aim:claims#Operation:SubmitClaim)
2. Approver decides — [invokes](aim:claims#Operation:ApproveClaim) — continues: Approved
3. Finance pays — [invokes](aim:claims#Operation:PayClaim)

### On Error
- Returned claims notify the employee for correction.
```

**Edges.** Declares `invokes`, `reads`, `mutates`, `emits`, `consults`, `subscribes`, `produces`, `needs`, `satisfies`. Receives `invokes`, `triggers` (and `exposes` with `software`).

**Rules.**
- **Steps & forks.** Steps run in order (`1.`, `2.`, …). A step invoking a deciding Operation names continuing outcomes with `— continues: <Outcome1>, <Outcome2>`. Unlisted outcomes end or branch per the operation's `### Decides`. Step prose never assigns performers (§4.5).
- **Cases.** Each run of a Process is one *case* with its own ordered Events; child cases end with their parent.
- **Waiting & races.** A step declaring `subscribes` waits for that case's Event (hearing Events emitted earlier in the same case too). A step subscribing to several Events is a *race* taking whichever arrives first, with `— continues: <Event>` naming which Event continues the sequence.
- **Ending a case (`### Ends on`).** Lists Events that terminate the case wherever it is; a deadline Trigger with `### Ends: the case` (§4.7) also interrupts and ends the case.
- **Collection steps (`for each`).** `— for each [<list field or Record>] as <var>` runs the step once per item (concurrently, or sequentially with `in order` for lists / `in order of [<field>]` for Records); the next step is the join. `continues:` is forbidden on collection steps.
- **Timed waits.** `— after: <n> <unit>` (`minutes`, `hours`, `days`, `business-days`, `weeks`, `months`, `years`) or `— until [<date/datetime field>]` delays a step in the enclosing `timezone` and `calendar` (§16).
- **Criteria & checks.** Process `### Expects` checks run at case start; `### Criteria` runs when the decision is reached. *Edge-case process semantics: `reference/process-semantics.md`; full `check`/`Criteria` expression grammar: `reference/values-and-checks.md`.*

### 4.5 Persona

**Purpose.** A human actor — an individual or a role people hold (`Approver`, `Counsel`, `FlightDirector`). Collective groups are `Organisation` (§4.10). Declares what work the actor performs and which Results it answers for.

**Form.** `### Summary` (optional), `### Role` (optional bullet; may carry `[plays](aim:<address>)` to a shared Persona), `### Access` (optional bullets carrying `invokes`, `produces`, and in `software` `accesses`).

**Example.**
```markdown
## Persona: Approver

### Role
- Reviews other people's expense claims — [plays](aim:org#Persona:Employee)

### Access
- Decides submitted claims — [invokes](aim:claims#Operation:ApproveClaim)
```

**Edges.** Declares `invokes`, `produces`, `plays` (and `accesses` in `software`). Receives `plays`. Named in `Authz` without an edge.

**Rules.**
- **Performer resolution:** (1) Actor that `invokes` the work; (2) the Process itself for pure `reads`/`mutates`/`emits` steps; (3) inherited from the nearest enclosing Process. Owed work (Process steps, Trigger/subscription targets) without a performer is incomplete.
- **Permission vs. performance:** `Authz` permits; `invokes` performs. The performer MUST be permitted by `Authz`. A Trigger starts work and never performs it.
- **`plays`:** Binds a local role to a shared Persona without merging distinct handoff lanes or granting extra permissions.
- **Always separate from `Record`:** Stored data about a person lives in a separate `## Record:` facet, never as top-level `## Schema` on a `nature: persona` intent (§4.0).

### 4.6 Event

**Purpose.** A domain fact that happened, emitted by work and waited on by processes, operations, or deadline triggers.

**Form.** `### Summary` (required), `### Payload` (optional `schema` fence; `part(...)` derives `holds`), and in `systems` `### Routing` (optional delivery property bullets).

**Example.**
````markdown
## Event: ClaimApproved

### Summary
An expense claim passed review and is ready for payment.

### Payload
```schema
claimId: string required ref(claims#Claim.id)
approvedAt: datetime required
```
````

**Edges.** Declares none (Payload `part(...)` derives `holds`). Receives `emits`, `subscribes` (`emitted-by` derived). Anchors Triggers (§4.7) and ends cases (`Ends on`, §4.4).

### 4.7 Trigger

**Purpose.** A non-actor entry point starting work on a schedule, deadline, webhook, or external event. Never performs work.

**Form.** `### Summary` (required), `### Kind` (optional: `schedule`, `deadline`, `webhook`, `event`, or domain kind), `### Schedule` (optional: cron/calendar or `<n> <unit> after [<Event>] — unless [<Event>]`), `### Fires` (optional bullets carrying `triggers` and optionally `satisfies`), `### Ends` (optional `- the case`, on `deadline` only).

**Example.**
```markdown
## Trigger: ApprovalDeadline

### Summary
Escalates a claim still awaiting approval after five business days.

### Kind
- deadline

### Schedule
- 5 business-days after [claims#Event:ClaimSubmitted] — unless [claims#Event:ClaimApproved]

### Fires
- [triggers](aim:claims#Operation:EscalateClaim)
```

**Edges.** Declares `triggers`, `satisfies`. Receives none.

**Rules.**
- **Per-case deadlines.** A `deadline` Trigger (`<n> <unit> after [<Event>] — unless [<Event>]`) is armed per case, counts in the enclosing `timezone` and `calendar` (§16), and is disarmed only by its `unless` Event for that case.
- **Interrupting a case (`### Ends`).** On a `deadline` Trigger only, `- the case` interrupts the running case when the deadline fires, runs the Trigger's `### Fires` cleanup operation, and ends the case and any child cases.
- **Performer.** Work started by a Trigger still owes a performer (§4.5). *Full cleanup & error rules: `reference/process-semantics.md`.*

### 4.8 State

**Purpose.** A finite lifecycle machine over one `required` `enum` field of a Record, enforced on every write.

**Form.** `### Summary` (required), `### Of` (required `<intent>#Record:<Name>.<field>`), `### States` (required list; exactly one `— initial`, optional `— final`), `### Moves` (optional `<From> → <To> — [<Operation|Process>]`; `deleted` allowed as target), `### Only in` (optional `<State> — [<Operation>]` confining non-transitioning mutations). The universal `Label`, `Bindings` and `Relations` blocks are also allowed (§4.0).

**Example.**
```markdown
## State: ClaimStatus

### Summary
A claim moves from draft through review to paid.

### Of
- `claims#Record:Claim.status`

### States
- Draft — initial
- Submitted
- Approved
- Paid — final

### Moves
- Draft → Submitted — [claims#Operation:SubmitClaim]
- Submitted → Approved — [claims#Operation:ApproveClaim]
- Approved → Paid — [claims#Operation:PayClaim]
```

**Edges.** Declares and receives no behavioral edges; structural edges to its Record and Operations are derived.

**Rules.** Lives in its Record's intent or a descendant. At most one State per field. Every move's operation MUST mutate that Record. No self-moves; no moves out of a final state except `→ deleted`.

### 4.9 Knowledge

**Purpose.** Reference material consulted by work to decide or inherited down the tree as background context (statutes, flight rules, handbooks, or an Entries collection).

**Form.** `### Summary` (required), `### Source` (optional prose naming where it lives), `### Bindings` (optional; `entries:<Record address>` binds an Entries collection).

**Example.**
```markdown
## Knowledge: FlightRules

### Summary
Nominal limits and anomaly response rules for every vehicle system.

### Source
Flight Operations rules book.
```

**Edges.** Declares none. Receives `consults` from Operations, Processes, Results (and Views in `software`). May be cited by requirement `from [...]` trailers (§3).

**Rules.** Knowledge informs, never decides: binding rules belong in Requirements, Expects, or Decides. Declared on an intent, Knowledge automatically enters the derived background context of that intent and its descendants (§10).

### 4.10 Organisation

**Purpose.** A collective or legal actor that acts as one (a company, department, court, club, review board, or supplier). Distinct from human `Persona` (§4.5).

**Form.** `### Summary` (required), `### Role` (optional bullet; may carry `plays` to a shared Organisation), `### Access` (optional `invokes`, `produces`, and in `software` `accesses`).

**Example.**
```markdown
## Organisation: Shipping

### Summary
Packs and dispatches fulfilled customer orders.

### Access
- Packs and hands over — [invokes](aim:shop.orders#Operation:PackOrder)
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
A concise weekly summary of journal entries handed to the diarist.

### Format
- text

### Ensures
- Summarizes the week's entries — [reads](aim:diary#Record:DiaryEntry), [satisfies](aim:diary#Requirements[WEEKLY])
````

**Edges.** Declares `reads`, `consults`, `satisfies` (and `invokes` → `Capability` in `systems`). Input/Contains `part(...)` derives `holds`. Receives `produces` (work or actors; derives `produced-by`) and `needs` (work, and Views in `software`; derives `needed-by`).

**Rules.** Content (`Contains` + `Constraints`) MUST be validated before rendering `Format`. `produces` names the accountable producer, not the mechanism. A `Result` needed by work and produced by nothing in the model is owed from outside (§7). In `software`, a `document` Result inherits the nearest enclosing `Style`.

### 4.12 Declaring facets and packages

Projects extend Core by loading **packages** (`kind: package`) declared under `packages:` in `AGENTS.md` (§16). There is one package definition. **Package frontmatter:** `aim` (`[a-z][a-z0-9-]*`, matching `<aim>.aim`), `kind: package`, `version` (required for catalog packages), optional `includes:` (cycles are `PACKAGE_CYCLE`). A package holds two kinds of content, and each declaration's own form says which it is:

| Declaration | Kind | Without the package |
|---|---|---|
| `## Facet: X` **with** `### Origin` | domain name | read as its Core origin (coarser, correct) |
| `## Relation: X` (always has an Origin) | domain name | read as its Core origin, or `related-to` |
| `## Facet: X` **without** `### Origin` | extension | the model needs the package |
| `## Verb:`, `## File Kinds`, `## Core Extensions` | extension | the model needs the package |

One package may hold both kinds (`software` does). **Any package may declare extensions**, project-local and community packages included. "Official" (`systems`, `software`) is a catalog mark, not a language category: those packages are maintained beside this specification so tools implement their checks. The admission gate (§4.0, §5) applies to Core facets, Core verbs and Core relations only. **Fallback is per part:** a model that uses only the domain names of a package reads without it (`PACKAGE_FALLBACK`); a model that uses an extension part it cannot load gets `PACKAGE_UNAVAILABLE`, only for the parts it actually uses. A `tier:` field in an older package file is read and ignored.

#### Domain names

A domain name specializes Core in **one flat step** and never adds a verb.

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

Declare each work edge once, at its acting node, with `[verb](aim:<address>)` using a full address (`aim:<intent>#<FacetType>:<Name>` or `aim:<intent>`). Backticked addresses without a preceding verb (`Authz`, `Of`, `Dependencies`) are structured references, never edges.

### Closed taxonomy (Core)

AIM Core defines **13 declared verbs** and **5 derived inverses**, all domain-neutral. Disallowed triples are hard errors. Official extensions (`packages/systems.aim`, `packages/software.aim`) extend this table with `exposes`, `navigates`, `accesses`, and Core-to-extension edges.

| Verb | From | To | Meaning | Kind |
|---|---|---|---|---|
| `invokes` | process, operation, persona, organisation (and promoted) | operation, process (and promoted) | Calls or performs work. *(With `systems`: also targets `Capability`.)* | declared |
| `reads` | operation, process, result (and promoted) | record (and promoted) | Reads stored data. *(With `software`: also from `View`.)* | declared |
| `mutates` | operation, process (and promoted) | record (and promoted) | Creates, updates, or deletes stored data. | declared |
| `consults` | operation, process, result (and promoted) | knowledge (and promoted) | Reads or interprets knowledge while work runs. *(With `software`: also from `View`.)* | declared |
| `emits` | process, operation (and promoted) | event (and promoted) | Announces an Event. | declared |
| `subscribes` | process, operation, intent | event (and promoted) | Entry subscription or in-step wait. | declared |
| `plays` | persona, organisation (and promoted) | persona, organisation (and promoted) | Binds local role to shared actor. | declared |
| `triggers` | trigger (and promoted) | operation, process (and promoted) | Non-actor origin initiates work. | declared |
| `refs` | record field | record field | Foreign reference via `ref(...)`. | declared |
| `holds` | schema field | record (and promoted) | Embedded value via `part(...)`. | declared |
| `satisfies` | operation, process, trigger, result (and promoted) | requirement item | Realizes `aim:<intent>#Requirements[<LABEL>]`. *(With `software`: also from `View`.)* | declared |
| `produces` | operation, process, persona, organisation (and promoted) | result (and promoted) | Answers for a Result. | declared |
| `needs` | operation, process (and promoted) | result (and promoted) | Requires a Result as input. *(With `software`: also from `View`.)* | declared |
| `triggered-by` | process, operation (and promoted) | caller / trigger / actor | Inverse of `invokes` / `triggers` (and `exposes`). | derived |
| `emitted-by` | event (and promoted) | process / operation | Inverse of `emits`. | derived |
| `satisfied-by` | requirement item | satisfier | Inverse of `satisfies`. | derived |
| `produced-by` | result (and promoted) | work / actor | Inverse of `produces`. | derived |
| `needed-by` | result (and promoted) | work (and `View`) | Inverse of `needs`. | derived |

**Intents as endpoints.** An intent is strictly the endpoint its `nature:` declares (§4.0, §16): `record` (data), `persona`/`organisation` (actor), `process`/`operation` (work), `result` (Result), `subject` (container; zero Core edges). Using an intent as a work-edge endpoint its `nature` does not provide is a hard error. Inverses are always derived, never authored.

### Language extension policy

New Core verbs require a proposal with checkable edge need, endpoint types, inverse rule, and diagnostics. A package may declare verbs as extension parts (§4.12). Aliases and domain synonyms are forbidden, and domain names never add verbs.

### Relations

A relation states how things stand to one another. The checker verifies the statement’s form and a person judges its truth. Relations stay outside the work-edge taxonomy and behavioural traceability (§9).

Write one `- [<relation>](aim:<address>)` bullet per statement under `### Relations` on the holder, or `## Relations` on a promoted intent. Use a full facet or intent address, including a declared cross-model address (§8). A promoted intent supplies its endpoint type through `nature:`. An optional prefix `<words> — ` qualifies the relation and is required for `related-to`. An optional source trailer uses the forms in §3 and §6. The model owner or an existing authorised approver confirms a proposed relation by rewriting its trailer as `— from: <approver>, <date>, proposed by <name>, <date>` (§6). Confirmation of a bare `proposed` mark uses `— from: <approver>, <date>, proposed`. The statement and original proposer remain recorded. A relation uses at most one trailer. Work verbs belong in their own blocks and relation names belong in `Relations` bullets or the `relation(...)` modifier.

| Core relation | From | To | Meaning | Inverse label |
|---|---|---|---|---|
| `responsible-for` | Persona, Organisation | any except Result | Is accountable for a thing | answered for by |
| `acts-for` | Persona, Organisation | Persona, Organisation | Acts on another’s behalf | represented by |
| `member-of` | Persona, Organisation | Organisation | Belongs to a group | has member |
| `about` | Knowledge, Result, Record | any | Concerns a thing | described in |
| `same-as` | any except Persona | any except Persona | Denotes the same thing, including an Organisation in another model | same as |
| `related-to` | any | any | Holds the relation stated by the required words | related to |

`RELATION_RESTATES_LINK` is a note for the same explicit relation written twice. Match the holder and target addresses in order, declared relation name, and qualifying words. A work edge and relation can share endpoints, such as `invokes` and `responsible-for`. Plain references, parent links, and Requires entries have their own meanings. A shared package origin is insufficient to identify a duplicate.

**No inference.** Each relation shown has an explicit `Relations` bullet, annotated Record reference declaration, or written row link (§6). The arrow runs from holder to target, including in fallback. An inverse label describes the same statement. Relations derive no additional statements or work edges. `same-as` leaves both nodes intact, with no identity chaining, merging or propagation. A declaration on a Record reference supplies the relation name for explicit values of that field and implies no other links between the records’ rows. Tools can choose their own visual styling.

## 6. Entries

A `kind: entries` file holds rows of a `Record` (or `Record`-origin package facet) written directly in AIM — a second brain, team meeting minutes, diaries, legal exhibits, incident logs, or operational notes explaining a system.

- **Two file shapes (never both):**
  - **List** (`record: <intent>#<RecordType>:<Name>` in frontmatter, named `<intent>.<RecordName>.entries.aim`): holds rows of that one Record.
  - **Document** (`subject: <Record address>[<ID>]` in frontmatter, named `<intent>.<label>.entries.aim`): holds the subject's own entry plus entries of related Records (decisions, actions, observations) that link back to it via a `ref(...)` field.
- **Entry form:** `## <RecordName>: <ID>` starts a row (IDs allow letters, digits, hyphens, and underscores, e.g. `2026-11-28-a1`). Structured fields are bullets `- <field>: <value>`. Long human prose lives in `### Text: <field>` (optionally tagged with a language code such as `### Text: body (en)`), kept verbatim as written. Links to other rows use `[<label>](aim:<intent>#Record:<Name>[<ID>])`; links into a text may cite a named anchor `at #<name>`. Entries files are never scanned for behavioral edge tokens.

A Record Schema MAY annotate a `ref(...)` or reference list to a Record with one `relation(<name>)`. The declared relation applies between the holder and target Records and labels the explicitly written links in that field in Entries or stated `Rows`. It uses the same endpoint checks as a relation bullet and retains the field’s ordinary reference semantics. For `relation(related-to)`, the field label or name supplies the words. `modelref(...)` keeps its own reference semantics (§3).

### Who said each line

A line with no origin mark is the owner's own word. Every heading, field line, or `### Text:` block may end with one provenance trailer:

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

- **Canonical addresses:** `<intent>` (promoted intent), `<intent>#<FacetType>:<Name>` (facet), `<intent>#<Record>.<field>` or `<intent>#<field>` (field), `<intent>#Requirements[<LABEL>]` (requirement), `<Record address>[<key>]` (row, percent-encoded if needed), `<model>/<address>` (cross-model reference via `AGENTS.md` `models:`).
- **Written relations.** Tools collect explicit relation statements separately from work edges, retaining their trailers and source location. Inbound views point back to the same statement (§5).
- **Derived sets:** Inverse edges (`triggered-by`, `emitted-by`, `satisfied-by`, `produced-by`, `needed-by`), `refs`/`holds` from Schemas, structural links (State, Trigger anchors, requirement `from`, `modelref`, entry backlinks), and per-node Context (§10).

## 9. Resolution and traceability

- **Canonical resolution:** Every edge, relation, `ref()`, `part()`, `Authz`, `State`, `Trigger`, and `from [...]` address resolves deterministically by exact namespace and declared facet type (`ADDRESS_TYPE_MISMATCH` if types differ; deprecated spellings map per §4.0). Cross-model addresses resolve through `AGENTS.md` `models:`. A relation to a declared model that is unavailable remains written and reports `MODEL_UNVERIFIABLE`. A view can show a placeholder until the target is available.
- **Verification levels:** Level 1 (valid syntax & minimum envelope), Level 2 (complete resolved graph, zero hard errors), Level 3 (bound realizations verified by cold graph-diff review, zero dangling bindings or unaddressed drift).
- **Traceability:** Runs from `Requirements` via derived `satisfied-by` to behavioral nodes (`Operation`, `Process`, `Trigger`, `Result`, and `View` in `software`), their `reads`/`mutates`/`consults`/`emits`/`produces`/`needs` chains, and entry points (actors, Triggers). `State`, `Style`, rows, relation statements, and requirement `from` trailers stay outside behavioral traceability.

## 10. Context

Knowledge is written and context is derived. Nothing called context is authored, stored or handed over. What someone needs in reach to work on a node — a person, an authoring, realizing or reviewing pass, or a skill while it runs — follows from the links and from the tree, as the graph itself does (§8).

### The context of a node

A node is an intent, a facet, a labelled Requirements item or a row. Its context has five parts.

| Part | Holds | Derived from |
|---|---|---|
| Itself | The node, and the Summary and Requirements of the intent it belongs to | §17 |
| What it names | The targets of the edges and references it declares, including satisfied requirements and consulted Knowledge, plus its confirmed outbound relations | §3, §5 |
| Where it comes from | The sources that its requirements, or the requirements it satisfies, cite with `from` | §3 |
| What is said about it | The rows that link to it through a reference field or a `modelref` field | §3, §6 |
| The background above it | The Knowledge declared on its intent and on that intent's ancestors | §4.9 |

- **Derived, never authored.** No file, block or edge holds a context. A tool computes it, and two tools derive the same parts from the same project.
- **One step.** Each part is one step from the node. This is what a worker has without asking. Anything further is a question along exact links and comparisons whose answer shows the path it took.
- **In reach, not read in full.** Small bodies are read whole; large collections are searched via *where it comes from* and *what is said about it*.
- **Access & marks hold.** Context obeys ownership/access rules and preserves every `— from:` origin mark (§6). Proposed relations stay in review. Inbound relations can be displayed as backlinks to the written statement.
- **Context informs.** It never decides (§4.9). A rule found only in the context is not a commitment, and a review asks for the requirement.
- **Reach by placement.** Background `Knowledge` inherits down the intent tree (missing background reports `BACKGROUND_UNAVAILABLE`); links do not import another intent's background.

For `scheduling#Operation:ListShiftsForDate` of `examples/scheduling/`:

| Part | Holds |
|---|---|
| Itself | The operation, and the Summary and Requirements of `scheduling` |
| What it names | `OVERNIGHT-DATE`, which it satisfies |
| Where it comes from | The entry `OvernightShift`, the source of `OVERNIGHT-DATE` |
| What is said about it | The entry `OvernightShift`, through `explainsOperation` |
| The background above it | `SchedulingContext`, the collection of notes |

## 11. Who may write what

AIM separates three acts by what each may write:

| Act | May write | May not write |
|---|---|---|
| **Authoring intent** | `.aim` files (intents, facets, edges) and bindings when known | Reality (code, procedures, documents, or data) |
| **Realizing intent** | Reality and its inline `### Bindings` | Intent (never silently edit the model to fit reality) |
| **Reviewing** | Nothing — cold, read-only comparison of reality against intent | Either side (review and repair never share a turn) |

- **Separated acts, not job titles.** One person or assistant may perform all three at different times (software-agent conventions live in `guides/coding-agents.md`).
- **Cold review.** Independent verification requires cold, read-only context — never continuing the session that built the realization.
- **No silent invention.** Realization never invents undocumented behavior; authoring repairs hard errors before proposing and never assigns performers merely to clear a finding.

## 12. Bindings and review

Inline `### Bindings` on a facet (or `## Bindings` on a promoted intent) map intent nodes to realization sites using open `<scheme>:<locator>` strings — e.g. ``- binds: `procedures/onboarding.md#verify-id` — as: procedure`` or ``- binds: `src/tasks/create.ts#createTask` — as: handler`` — plus specified schemes `rows-json:<path>` and `entries:<Record address>`. Bindings are optional at Level 1/2 and enable bounded Level-3 graph-diff review (`DANGLING_BINDING`, `MISSING_EDGE`, `EDGE_MISMATCH`, `UNDECLARED_EDGE`, `AMBIGUOUS_BINDING`) and stated-row review. Changing any node computes its **impact set** (inbound edges + affected States/Styles/comparisons/rows). *Full review tables and verification modes: `reference/review-and-evolution.md`.*

## 13. Diagnostics

Conforming checkers separate **Hard errors** (invalid model), **Data validation errors** (invalid Entries/rows), **Review/Handoff findings**, and **Informational notes** (orphans, coverage gaps, deprecation, `PACKAGE_FALLBACK`). Complete lists and stable codes live in `reference/diagnostics.md` and `reference/diagnostic-codes.md`.

## 14. Evolution

Every model change is an **EXTEND** or **ADD**. Structural reshapes (**promote**, **split**, **move/re-home**, **merge**, **rename**) are graph-preserving transforms that repoint all inbound references, including relation targets, update `## Children`, preserve relation provenance and inline bindings and locators, preserve background Knowledge reach, and never silently confirm `inferred` provenance. Rewriting a requirement flags every satisfier as a *stale satisfier* for explicit confirmation.

**Adopting 8.0 (breaking):**
1. Add required `nature:` to every intent (`nature: subject` for plain containers).
2. Declare `packages:` in `AGENTS.md` (`systems` for `Service`/`Capability`/`mapping` and an Event's `### Routing`; `software` for `Software`/`View`/`Style`, automatically including `systems`; `work` for `Project`).
3. Separate any 7.0 dual-origin intent combining `## Role` and `## Schema` into an actor intent plus a `## Record:` facet.
4. `Output` remains accepted as a deprecated spelling of `Result` (§4.0).

*Full transform checklists, deprecated spelling rewrites, and 7.0 upgrade preview: `reference/review-and-evolution.md`.*

## 15. A model made from what is at hand

Reverse capture recovers intent from existing code, documents, or human testimony in two steps: (1) survey and get owner approval on the proposed intent tree; (2) write `.aim` files marked `provenance: inferred` with inline bindings to every discovered site, changing nothing in reality. Testimony defaults to `needs-human-check` until confirmed. *Full rules: `reference/review-and-evolution.md`.*

## 16. Files and project bootstrap

All AIM files end in `.aim` (YAML frontmatter + CommonMark Markdown + one H1).

| Frontmatter key | Meaning |
|---|---|
| `aim` | Required lowercase dotted namespace (or `[a-z][a-z0-9-]*` for `kind: package`) |
| `kind` | Required: `intent`, Core or kebab-case facet kind, `package`, `entries`, `mapping` (`systems`), or deprecated `binding` |
| `nature` | **Required and authoritative on every `kind: intent` file** — one Core or kebab-case package facet name (`subject`, `organisation`, `process`, `matter`, `mission`, `software`, `court-deadline`, …) |
| `parent` | Parent namespace (required on child intents) |
| `provenance` | `inferred` (unconfirmed) or absent/`confirmed` — sole authority qualifier |
| `timezone`, `calendar` | IANA zone (`Europe/Zurich`) and holiday code (`CH-ZH`, `DE`), inherited down-tree |
| `record` / `subject` | On `kind: entries`: list Record address or document row address (never both) |
| `version`, `includes` | On `kind: package`: SemVer, included packages (`tier` in older files is read and ignored) |
| `display`, `tags`, `owner`, `status`, `approved_by`, `approved_at` | Optional portable metadata (open frontmatter; unknown keys ignored) |

**Root `AGENTS.md` bootstrap:**

```yaml
---
aim_version: 8.1
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
packages:
  legal: https://intentmodel.org/packages/legal.aim
---
```

Optional `AGENTS.md` keys: `origins:` (offline Core origins for facets and relations, including `reversed` relation origins), `aliases:` (facet or relation collision disambiguation between loaded packages), `models:` (cross-model namespace map). Agents resolve: (1) `AGENTS.md` → (2) `<aim_root>/specs/spec.md` or `spec` URL (refuse if neither resolves) → (3) each package in `packages:` via local path, `<aim_root>/specs/packages/<name>.aim`, or URL (with transitive `includes:`). `specs/` is reserved and never an intent namespace.

## 17. Layout and tree

- **Files:** `<intent>.aim` (intent); `<intent>.<kebab-kind>.aim` (sibling facet or `mapping`); `<intent>.<RecordName>.entries.aim` or `<intent>.<label>.entries.aim` (entries); `specs/packages/<name>.aim` (cached packages). Generic names (`aim.aim`, `intent.aim`, `schema.aim`, `mapping.aim`, `binding.aim`, `package.aim`) are hard errors.
- **Tree:** Root directory matches full namespace; each child extends its parent by one segment in a nested directory matching `parent:`. Header identity and path MUST agree. Explicit `## Children` must list every discovered child.
- **Minimum intent envelope:** Valid `aim`, `kind: intent`, and `nature:` frontmatter; one H1; a Summary paragraph; and at least one `## Requirements` bullet.
