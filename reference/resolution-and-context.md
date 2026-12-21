# AIM Graph Resolution, Context, State, and Result Details (Normative Reference)

This [AIM 8.2 specification](../specification.md) covers addresses and traceability (§§8–9), context (§10), State (§4.8) and Result (§4.11). Projects on 8.1 keep using the [8.1 rules](https://github.com/juicejs/agentic-intent-model/blob/8d3555fb37a0ba2e8c0413bb453fedc48401f811/specification.md).

## 8. Graph identity and derivation

The graph is derived from the `.aim` files (§1). Work edges are declared once at the acting end and their specified inverses are derived. Each relation is written at its holder (§5). Tree position determines ownership but does not constrain cross-intent or cross-level edges. Tools SHOULD expose useful graph queries and views without requiring people to comprehend the entire graph.

| Node | Source | Identity/type |
|---|---|---|
| Intent | `aim` and `nature` in frontmatter | The namespace identifies the intent. Its required `nature` alone supplies its facet type (§4.0, §5, §16). |
| Facet | `## <FacetType>: <Name>` | The heading declares the type and name within the intent. |
| Section | Bare top-level section | `section` |
| Sub-block/item | H3 and its list items | Addressable `block`, not an independent facet type |

**Edge endpoints.**

- **Sections.** Sections are valid report anchors but are edge-inert.
- **Intents and facets.** Typed edges connect intents/facets, with only two sub-block exceptions:
  - schema attributes participate in `refs` and `holds`;
  - individual top-level Requirements items are targets of `satisfies`.
- **Other sub-blocks.** No other sub-block is an edge endpoint.
- **Rows.** A row is no edge endpoint either.
- **Relationships outside work edges.** A link between two rows is a data relationship labelled by its field (§6). A `Relations` bullet or annotated Record reference states a relation (§5). A `modelref` field and a requirement’s `from` and `over` are structured references (§3). These forms stay outside behavioural traceability.

**Addresses.**

- **An intent address** is its namespace.
- **A facet address** is:

```text
<intent>#<FacetType>:<Name>
```

- **A Record field address** is `<intent>#<Record>.<field>` for a field of a Record facet, or `<intent>#<field>` for a field in a promoted Record's top-level `## Schema`. The dot separates the Record name from the field name. Names retain their declared case.
- **A promoted facet** is addressed by its intent's namespace (§4.0, §5). No alias keeps its former facet address alive.
- **A row address** is `<Record address>[<key>]`, as in `game#Record:Level[W1-01]` and `diary#Record:DiaryEntry[2026-11-28]`, or `<intent>[<key>]` for a promoted Record.
  - The key is the value of the Record's key field (§3).
  - A text key stands without quotes. A character an address cannot carry is percent-encoded as in any web address, so the key `Team Plus` is written `[Team%20Plus]`.
  - The key field gives the type: `game#Record:Level[3]` names the row whose integer key is 3.
  - A row has this one address wherever it is written, in the Record's `### Rows` (§4.2) or in any Entries file (§6). The address never names a file.
  - Reports name a row by it, links between entries use it, and a requirement may cite it as its source (§3).
- **Fully qualified.** Every reference is written fully qualified, inside its own intent too: `[invokes](aim:juice.tasks#Operation:CreateTask)`, never `#Operation:CreateTask`. One spelling per thing reads the same in every file and lets a transform rewrite every reference to it (§14).
- **Verbatim.** Facet type capitalization and name match the heading verbatim. No percent encoding is required for valid names.
- **Older spellings.** The short forms are deprecated spellings: `#<FacetType>:<Name>`, and `ref(<Record>.<field>)`, `part(<Record>)` or `list(<Record>)` without an intent. Tools read them (§9) and write only full addresses.

**Pointers and Requirements targets.**

- **A report pointer.** A report may add ` → ### <Sub> [<index>]`, or ` → ## Requirements [<index>]`, to identify a 1-based list item. Such pointers are revision-specific and MUST NOT be authored edge targets. Work artifacts SHOULD include the item's text as a content anchor.
- **An authored `satisfies` target** uses `<intent>#Requirements[<LABEL>]` (§3, §5). Readers also resolve 1-based numeric positions in legacy source.
- **Reused requirements.** Follow the declared `parent:` chain (§17) to verify that the named intent is an ancestor. Resolve the label at its original, confirmed declaration (§3). Intermediate intents need no reference. Reuse creates no local label or numbered position and makes no claim of satisfaction.
- **Positional requirements.** Inserting or reordering positional requirements is a rename-class transform and MUST re-point all inbound positional edges.

**Deriving the graph.** Collect nodes, inline work edges and structured references. Derive `refs` and `holds` from schema fields (§3). Resolve targets, validate source/verb/target triples and add the specified work-edge inverses. Collect relation statements separately from their written forms. An inbound read or inverse label refers to the same statement (§5).

The graph may live in memory or a build artifact, never as an independent source file.

## 9. Resolution and traceability

### Canonical resolution

All references MUST use the following algorithm. On input, normalize deprecated facet spellings everywhere they occur, including in addresses and `nature` (§4.0). In particular, read `Output` as `Result` and `nature: output` as `nature: result`. Write only the current spellings.

1. **A full address names where the thing is declared.**
   - `<intent>#<FacetType>:<Name>` resolves in that intent's file and its sibling facet files only.
   - It matches type and name together: `company#Operation:Review` and `company#Record:Review` are distinct and both valid, since one name MAY serve two facet types.
   - An intent address `<intent>` resolves to that intent. Check edges and typed `modelref` targets against its `nature` (§§3, 5). Sections such as `## Steps`, `## Role` and `## Format` never supply an additional type.
   - For a domain name, match the declared type when its package is loaded. Apply the origin and fallback rules of §4.12 when the package is unavailable.
   - A field address resolves to the field of the Record facet or of the intent's own Schema (§8). Every `ref(...)` target must be declared `unique` (§3).
   - The named intent MUST exist and the thing MUST be declared there. No lookup continues upward.
2. **A deprecated short form resolves from the current intent**, by first match:
   1. embedded facet in the intent file;
   2. sibling facet file;
   3. an alias in deprecated `### Imports`;
   4. parent, grandparent, and continuing upward;
   5. a required alias through a mapping or Capability binding in `systems` (§7);
   6. absent.

   A schema `ref(<Record>.<field>)`, `part(<Record>)` or `list(<Record>)` names a Record. Tools rewrite each short form into the full address it resolves to (§14).
3. A typed reference whose name exists there only under another facet type is a hard error (`ADDRESS_TYPE_MISMATCH`).
4. **A report pointer and a Requirements key.**
   - Resolve any report sub-block pointer by heading and 1-based item index.
   - Resolve a Requirements key against the named intent's top-level Requirements, by numeric position or a bullet label declared as `- **Label** — …`.
   - Missing/out-of-range keys and duplicate labels are hard errors.
5. **A row address** resolves its Record by step 1 and then the row, by typed equality on the Record's key (§3), among the Record's stated rows or its entries in every Entries file of the resolved project. Exactly one row MUST match.
6. **An address into another model**, `<name>/<address>`, resolves `<name>` in the `models` map of `AGENTS.md` (§16) and the rest inside that model by these rules.
   - An undeclared model is a hard error. When the model can be read, the target MUST exist and be of the kind its place requires.
   - When a declared model cannot be read, keep each reference unresolved. Report `MODEL_UNVERIFIABLE` with its source location and target address. Resume target checks when the model becomes available.
   - Nothing is copied: the other model stays the one place where the thing is described, only its own source changes it, and a link gives no right to read what it points at.
   - A target that was renamed or removed over there is reported the next time both models are at hand, and it is never repaired by guessing.
   - A link to something that is not written in AIM remains a `url`.

After the algorithm:

- **Unresolved.** A required reference that fails to resolve in an available model is a hard error. This includes an address left behind by a promotion or move. Never repair it by guessing. Step 6 distinguishes an unavailable model from a missing target.
- **Shadows.** Under a deprecated short form, lower-precedence definitions produce informational shadow diagnostics.

### Levels and traceability

Tools MAY report the verification levels defined in §9 of `specification.md`.

| Level | What it establishes |
|---|---|
| 1 | Valid syntax and the minimum intent envelope (§17). |
| 2 | The graph resolves with no hard errors. If a declared model is unavailable, Level 2 may still pass when every unchecked reference is reported as in step 6 and all remaining checks pass. Show any unchecked references and package fallbacks with the result, including the limits on validation (§4.12). |
| 3 | An independent review of the bound realization verifies an individual claim within the scope of its evidence. No dangling binding or unresolved drift affects that claim (§§11–12). |

At Level 3, an unbound facet is a coverage gap. A supplied realized-graph manifest may support structural comparison. Check guarantees separately. Identify the evidence and confidence for each conclusion, state the scope inspected and distinguish failures from gaps.

After a change, [retain unaffected results and re-evaluate applicable evidence](./review-and-evolution.md#reusing-verification-evidence-82) for affected claims.

**Traceability.**

- **Where it begins.** From an individual requirement, follow the derived `satisfied-by` links to the Operations, Processes, Triggers and Results that declare `satisfies`. With `software`, Views may also make this declaration. The same rules apply to promoted intents of the corresponding type (§5).
- **Partial contributions.** A `satisfies` link declares a contribution to all or part of the requirement. Links alone cannot establish fulfillment. Verify a requirement only when the evidence covers it in full.
- **Entry points.** A Persona, Agent or Organisation `invokes` work or `produces` a Result. A Trigger starts an Operation or Process. With `software`, actors may also reach work through a View. The `systems` and `software` packages define when a Service or Software acts.
- **The chain.** Follow calls between Operations and Processes, the Records they read or mutate, the Knowledge they consult, the Events they emit and the Results they produce or need. With `software`, Views may expose or invoke Operations and Processes, read Records, consult Knowledge and need Results.
- **Results.** A Result may read Records and consult Knowledge. With `systems`, work and Results may invoke Capabilities. A Result with neither producer nor consumer is an orphan (§4.11).
- **Outside the chain.** State links are structural. Style in `software` applies by placement. Written relations, stated rows, entries and requirement sources stay outside behavioral traceability. Knowledge joins the chain only through `consults`.
- **A complete trace.** A complete trace has no orphan behavioral nodes or dangling edges in the scope reviewed.
- **Coverage.** No inbound `satisfies` is a coverage gap. A requirement upheld by the shape of the data (`### Immutable`), by the conduct of tools (§6) or by who is given the files may have no satisfier. Its coverage gap stays informational for the owner to answer.

## 10. Context

The links and the tree determine what a reader needs in reach to work on a node (§8). People and agents can use different presentations of the same derived context (§1).

### The context of a node

A node is an intent, a facet, a labelled Requirements item or a row. Its context has six parts. AIM 8.1 omitted the part covering governing States.

| Part | Holds | Derived from |
|---|---|---|
| Itself | The node, and the Summary and Requirements of the intent it belongs to | §17 |
| What it names | The targets of its edges and references, including requirements named by `satisfies`, consulted Knowledge and confirmed outbound relations | §3, §5 |
| Where it comes from | All sources cited by its requirements or by requirements it names through `satisfies` | §3 |
| What is said about it | The rows that link to it through a reference field or a `modelref` field | §3, §6 |
| What governs the work | For an Operation or Process, each State that names it in `Moves` or `Only in`, or governs a field of a Record it `mutates` | §4.8 |
| The background above it | The Knowledge declared on its intent and on that intent's ancestors | §4.9 |

- **Derived, never authored.** No file, block or edge holds a context. Two tools derive the same parts from the same resolved project for a reader with the same access.
- **Reused requirements.** Resolve each direct reference to the current confirmed declaration and follow its sources. Preserve the original address, strength and provenance. Recompute affected contexts when the declaration changes (§14). Other ancestor requirements do not enter context by placement.
- **Governing States.** Include each applicable State once. Reading a Record alone brings in no States. Report an inaccessible State without revealing its contents. Context grants no permission to act.
- **In reach, not read in full.** A small body is read whole. A large or growing collection is searched, and entered through *where it comes from* and *what is said about it*.
- **Access holds.** Deriving a context obeys the access rules of what it reaches, ownership included (§3). What cannot be read is reported.
- **Marks travel.** A row or a line in a context keeps its origin mark (§6). Of a node’s relations, context includes only confirmed outbound statements. Review can show pending proposals and backlink views can show inbound relations.
- **Context informs.** It never decides (§4.9). A rule found only in the context is not a commitment. Review asks for the requirement.
- **Not an edge.** Deriving a context declares no edge and is outside traceability. `consults` stays the declaration that running work reads a body. A realization builds a lookup at run time only where `consults` says so.

For `scheduling#Operation:ListShiftsForDate` of §2:

| Part | Holds |
|---|---|
| Itself | The operation, and the Summary and Requirements of `scheduling` |
| What it names | `OVERNIGHT-DATE`, through `satisfies` |
| Where it comes from | The entry `OvernightShift`, the source of `OVERNIGHT-DATE` |
| What is said about it | The entry `OvernightShift`, through `explainsOperation` |
| What governs the work | No applicable State |
| The background above it | `SchedulingContext`, the collection of notes |

### Reach by placement

- **Background reaches down the tree.** The Knowledge declared on an intent and on its ancestors in the resolved tree is the last part of the context of every node in that intent. Several facets in reach accumulate.
- **A link brings no background.** A reference or a dependency into another intent does not bring that intent's background along.
- **Placement sets reach.** Placement therefore sets reach, and a rule drawn from background is a requirement that cites it with `from` (§3).
- **A handover of the repository alone.** A handover that passes on the repository alone includes the background it expects the next group to read, or says how to read it from the checkout.
- **Background that is not available.** Background that applies and is missing, unreadable or reachable only through a service that is not available is reported as `BACKGROUND_UNAVAILABLE` against the Knowledge address and the affected intent. The review records which claims stay unverified and goes on with those that have enough evidence. Missing access is a handoff or verification finding, never a defect of the model.

### What is said about a node

Two kinds of structured reference connect entries to the model. Each is authored once and stays outside the relation vocabulary (§5).

| Reference | Authored on | It is used when |
|---|---|---|
| The rule comes from the entry | The requirement, with `from [<row address>]` (§3) | The rule would be reconsidered if the entry changed. The entry shows the requirement drawn from it, and a change to the entry flags the requirement as a *stale source*. |
| The entry is about the node | The entry, with a `modelref` field (§3) | The entry explains or illustrates the node. A facet has no `from`, so this is the only link from an entry to an Operation or any other facet. |

- **The inverse is derived.** A requirement that cites an entry needs no `modelref` back from it, because the inverse is derived.
- **Backlinks follow access.** Backlinks are shown according to the reader's access to the entries.

### A question shows its way

The six parts are in reach without asking. A person or a skill can ask a question that goes further.

- **As far as it needs.** A question may go as far as it needs, along several links or by comparing typed values, such as an entry's date with the start and end of a period (§4.2).
- **The answer shows the way.** The one condition is that the answer shows the way it went: the links it followed and the values it compared. Two answers from a diary: "12 entries, found through the circle Zürich friends, its 4 people, and the entries that mention them", and "31 entries, found by date, between the start and the end of the phase".
- **Every step is exact.** A link resolves or it does not, and values compare under the rules of §4.3.
- **The choice of way is a reading.** It is visible, so the person can reject it.
- **Nothing is written twice.** No entry carries a link to a phase or a circle that its date or its people already imply.
- **What a grouping contains is the owner's to say.** Whether "my time at Juice" means the entries dated in that period, the entries that mention colleagues, or both, is written once in the owner's words, as a requirement of the collection or in the skill that shows it.
- **An answer says what it rests on.** It says "possibly" for a rough date (§3), "about" for a value so marked, "not recorded" for an absence in an open list and "not in what I have" for a list it holds in part (§4.2), the standing of a claim (§6), and which of the lines it used are proposed.

AIM checks and does not draw conclusions, and it keeps who said what, not what is true.

## State detailed rules (§4.8)

**Purpose.** A State is the complete list of how one enum field of a Record may change: where it starts, where it ends, every move with the operation that makes it, where deletion is allowed, and which operations may run only in certain states.

**Form.** A State allows the following sub-blocks and the universal `### Label`, `### Bindings` and `### Relations` blocks (§4.0).

| Sub-block | Required | Holds |
|---|---|---|
| `### Summary` | yes | How the record moves. |
| `### Of` | yes | One bullet with a backticked `<intent>#Record:<Name>.<field>` or `<intent>#<field>` for a promoted Record (the short `Record:<Name>.<field>` is deprecated, §8). The field MUST be a required enum. States show the labels of its values (§3). |
| `### States` | yes | One bullet per enum value, one to one. Names compare case-insensitively with spaces as underscores (`In review` is `in_review`); a different value follows in parentheses (`Waiting (on_hold)`). Exactly one is marked `— initial`; any number `— final`. |
| `### Moves` | no | Write `<From> → <To> — <operations>` once per move (`->` accepted), with bracketed full Operation or Process addresses separated by commas. The reserved target `deleted` declares deletion. A State with no moves is an informational finding (§13). |
| `### Only in` | no | One bullet per confinement: `<State>, <State> — <operations>`: those operations run only while the record is in one of the listed states. |

**Example.** This separate example illustrates confinement and deletion for a draft claim.

```markdown
## State: ClaimStatus

### Summary

A claim moves from draft through submission to approval. Only a draft may be edited or withdrawn.

### Of

- `claims#Record:Claim.status`

### States

- Draft — initial
- Submitted
- Approved — final

### Moves

- Draft → Submitted — [claims#Operation:SubmitClaim]
- Submitted → Approved — [claims#Operation:ApproveClaim]
- Submitted → Draft — [claims#Operation:CorrectClaim]
- Draft → deleted — [claims#Operation:WithdrawClaim]

### Only in

- Draft — [claims#Operation:EditClaim]
```

**Edges.** A State declares no work edges. Its moves are structured references. The graph derives the structural links `governs` to its Record and `moved-by` to each named operation. A State is never an orphan and is outside behavioral traceability.

**Rules.**

- **One State per field.** One State per field across the whole model. Separate fields have separate States, never combined ones. A State lives with its Record or in a descendant intent.
- **An enum without a State.** An enum without a State is only a set of values. A machine MUST NOT be inferred from an enum or from guard prose. A recovered machine carries its provenance and remains a proposal until the owner confirms it (§15).
- **How a move is written.**
  - Each endpoint of a move MUST be a state. The reserved `deleted` is the exception, as a target only: it MUST NOT be the `<From>` of a move.
  - A move MUST NOT go from a state to that same state (`<From> → <From>`).
  - A move MUST name an operation. Each operation it names MUST resolve, MUST be an Operation or a Process, and MUST mutate the Record.
  - The same move MUST NOT be declared twice by the same operation.
  - A move MUST NOT name an operation that Only in confines to other states, because that move can never happen. The report of this error names both lines.
- **Writing the Record.** For every operation writing the Record:
  - *A changed value.* A changed value MUST be a declared `<From> → <To>` move, made by an operation the move names. The realization MUST refuse any other change before it commits.
  - *The same value.* Writing the same state value is no move.
  - *Creation.* Creation starts in the initial state, by any creating operation. Creation is no move.
  - *Deletion.* Where `→ deleted` moves exist, deletion is allowed only from their states and by their operations, a final state included. With none, the State says nothing about deletion.
  - *Final states.* No move leaves a final state except a declared deletion.
  - *Only in.* An operation listed under `### Only in` runs only while the record is in one of the listed states, whatever it writes. The realization MUST refuse it in any other state. An operation in several Only-in bullets runs in any of their states. Any other operation follows its own rules. Other fields and related records are otherwise not frozen.
  - *No permission.* A legal move grants no permission. It changes nothing about the operation's Input, Authz, Expects or Ensures. When `Authz` is absent, it imposes no additional role restriction on designated performers. Ownership and all other explicit restrictions still apply (§4.5).
- **What a State keeps and touches.** Moves keep their resolved operations and any role restrictions declared in those operations' `Authz` blocks. A State's impact includes its Record, its operations and every other operation that mutates the Record. References are rewritten when the Record or operations move.
- **Older spellings.** The deprecated guard `<From> → unchanged — [X]` is read as `<From> — [X]` under Only in. Such a line is a confinement and not a move, so its `unchanged` is not an endpoint that is no state.
- **Enforcement.** A realization that does not enforce these rules is drift and MUST NOT be described as enforcing the State.

## Result detailed rules (§4.11)

**Purpose.** A Result is what work hands over. It may be information or a physical thing, such as a recipe, an invitation, a corrected exam, a DDEX file or a poured foundation. Name it for what it is, independently of who makes it. A Result describes what goes into it, what it contains, the form in which it is handed over and what holds for every instance. It leaves the method of production open. A View in `software` describes the surface people use.

**Form.** A Result allows the following sub-blocks and the universal `### Label`, `### Bindings` and `### Relations` blocks (§4.0).

| Sub-block | Required | Holds |
|---|---|---|
| `### Summary` | yes | What the thing is and what it is for. |
| `### Input` | no | What one is made from, in a `schema` fence, in the grammar of an Operation's Input (§4.3). A field may be a `file`. |
| `### Contains` | no | The content of one, or for a thing in the world the properties it is described by, in a `schema` fence, in the grammar of §3. Absent for free text. |
| `### Constraints` | no | Rules on the content, one bullet each, and at most one `check` fence, as on a Record (§4.2). Requires `### Contains`. |
| `### Format` | no | One bullet beginning with `text`, `data`, `document`, `file` or `physical`. A named standard, format or carrier may follow after ` — `. If absent, the form is unspecified and a realization that makes the Result itself hands over text. |
| `### Ensures` | no | What holds for every one, one bullet each, with its edges. |
| `### Layout` | no, only for a `document` | Arrangements the owner stated, one bullet each, in their words. Layout declares no work edges. |

**Example.**

````markdown
## Result: Rezept

### Summary

Ein schnelles Rezept für eine Mahlzeit.

### Input

```schema
wunsch: string required
personen: integer
```

### Contains

```schema
titel: string required
zutaten: list(string) required
schritte: list(string) required
minuten: integer required max(30)
```

### Ensures

- Enthält kein Gluten und keine Nüsse — [satisfies](aim:kueche#Requirements[ALLERGIEN])
````

**Edges.** A Result declares `reads` (Records), `consults` (Knowledge) and `satisfies` (requirements) in Ensures bullets. With `systems`, it may also declare `invokes` to a Capability. Input and Contains derive `holds` from each `part(...)` (§3).

A Result receives `produces` from Operations, Processes, Personas, Agents and Organisations. The `systems` and `software` packages extend this to Service and Software respectively. Operations and Processes may declare `needs`, as may a View in `software`. The same rules apply to promoted intents of the corresponding type (§5). The inverses are `produced-by` and `needed-by`.

**Rules.**

- **It never acts.** A Result declares no `mutates`, `emits`, `exposes`, `navigates`, `subscribes` or `triggers`. It invokes no Operation and no Process. Work that changes something while making one is an Operation that `produces` it.
- **It is never kept.** The Result definition has a model address (§8). A delivered Result has no row identity and cannot be a `ref(...)` target. Work that keeps one is an Operation that `produces` it and `mutates` a Record whose fields take its values. A `document` or `file` is kept in a `file` field.
- **Content and representation.** Contains and Constraints describe the content. Format describes the representation that is handed over.
  - A realization that makes or carries a Result MUST check required fields, types, value rules and Constraints before rendering or handing over the content in any Format.
  - `data` hands the content over as its fields.
  - `text`, `document` and `file` render the content. The representation MUST carry the whole content and state nothing the content does not hold.
  - Where the Format names a standard that can be validated, the representation MUST be valid in it.
  - A Result without Contains is free text, and only its Format and Ensures apply.
- **Checked content.** `### Constraints` MUST NOT be written without `### Contains`. A `check` fence in Constraints compares fields of Contains, as on a Record (§4.2, §4.3). A Constraints block that holds only the fence is not empty. The content is held to its lines once, when it is handed over. A Result is never changed afterwards, so the clock is allowed.
- **Judged guarantees.** Ensures prose is judged, as an Operation's is (§4.3). A realization records the judgment and never claims a judged rule as proven. A rule that can be stated as a comparison on the content belongs in a `check` fence, where it is checked.
- **Input by document.** A `file` field in Input is a document the requester supplies. The Result owns the commitments made from it (§3).
- **The look.** `### Layout` states only what the owner specified. It names its subject through the Result's Contains fields and declares no edges. With `software`, a `document` inherits the nearest enclosing Style. Its own Layout takes precedence over that Style's Layout. Pixels and templates are realization.
- **Dependencies.** A Result that depends on a particular external function declares `invokes` to a Capability in `systems` (§4.12). Examples include a certified signature, a rating from a scoring service and validation by the body that owns a standard.
  - That Capability is required in `## Dependencies` like any invoked Capability (§7).
  - The Ensures bullet says what the function is used for.
  - Reading an Input and rendering a Format are the realization's responsibility and need no declared Capability. A model declares one for reading or rendering only when the work depends on a particular function doing it.
- **The accountable producer.** A `produces` edge names who answers for the Result. It leaves the method of production open.
  - From an Operation, a Process or a step, the Result is made as part of that work, for whoever performs it (§4.5).
  - When the source is an actor, that actor makes the Result or has it made.
  - Where a realization makes it, the making runs on the actor's behalf and under the actor's identity. Every `reads` of the Result is that actor's read, narrowed by ownership as any read of theirs is (§3).
  - An Operation that `produces` a Result hands it back. Its `### Returns` need not restate the Result's Contains.
- **Who or what makes it is open.** A Result may be made by a person, an organisation or an outside system, or realized by code, by a single model call, by a workflow or by an agent. The model states its commitments and the dependencies it requires. How it is made is chosen by whoever makes it, except where intent prescribes steps.
- **Needed by work.** Work declares `needs` for a Result it requires as input.
  - Within one case, a step that needs a Result an earlier step produced gets that one (§4.4, *A case*).
  - A Result that work needs and nothing in the model produces is supplied from outside and is owed, as a Record that is read and never mutated owes its contents (§7).
  - `needs` states a dependency. Work that waits for a Result to arrive waits on the Event that announces it (§4.4, *Waiting for an Event*).
- **When steps are intent.** Drafting, checking and revising inside the making are realization. A step belongs in the model when its occurrence, its order or its hand-over is a commitment. For example, a teacher must approve a correction before release. Model that work as a Process or an Operation that `produces` the Result (§4.3, §4.4).
- **The model stays the authority.** The model states the Result's Contains, Constraints, Format, Layout and Ensures, the Requirements it satisfies and the Knowledge it consults.
  - A realization may use instructions, templates and examples to implement those commitments. It MUST NOT carry a rule for the Result that the model does not state.
  - A correction meant for one Result changes that one. A correction meant for every later one is a change to the model.
- **Acceptance.** Where no realization makes or carries the Result (a person, an organisation or an outside system makes it, or it is `physical`), its Contains, Constraints and Ensures are what one is accepted against. An Operation or a step that `needs` the Result states the work of accepting it. A realization records the acceptance and never claims a rule as held that nobody checked.
- **A promoted Result.** A Result may become an intent under the promotion rules (§4.0, §14). It declares `nature: result`, a Summary and Requirements in the intent envelope. Its sub-blocks lift to top-level sections, including `## Format` when present. Its namespace is the target of `produces` and `needs` (§5). It MUST NOT contain a same-named Result facet.
