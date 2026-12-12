# Proposal — relations: how things stand to each other, beside the verbs of work

Status: **First-version design incorporated into the AIM specification** · Sections updated: §§1, 3–6, 8–10, 13–14 and 16 of AIM 8.0, with matching reference updates · Related: [open-facets.md](./open-facets.md)

Every part below carries one of three marks:

- **Owner** — decisions recorded in the owner’s words.
- **Worked out** — the proposed wording and examples.
- **Open** — a question still to be settled, listed in §16.

The first draft limited relations to references between Records. The second allowed any two facets. The third gave Core a small set of relation names so it can describe the world on its own and packages can add precision. This revision settles the first-version defaults (§3).

**Examples for review.** [NASA (§11)](#11-nasa-work-and-responsibility) shows a work edge and a responsibility relation with the same endpoints. [Legal (§13)](#13-legal-reading-an-exhibit-and-filing-it) shows an existing work edge and one proposed annex statement to confirm or reject. The [integrated AIM specification](../specification.md#5-edges-and-relations) carries the language rules.

---

## 1. What AIM is for

**Owner.** Michael, restating the purpose of the language:

> "i somehow thought AIM is a tool to explain the world - we want to visualie for HUmans what the AI understood and validate it"

**Worked out.** Read as a working loop: an AI writes what it understood as a model; a person sees the model drawn; the person says yes or no to it, statement by statement. For that to close, a person must be able to see and judge four things:

| # | What a person validates | Where AIM 8.0 writes it | Drawn by its meaning today? |
|---|---|---|---|
| 1 | What kinds of thing exist | Core and package facets (§4, §4.12) | Yes |
| 2 | How things stand to each other | Edges (§5), reference fields (§3), entry links (§6) | **Only where the relation is work** |
| 3 | What happens | Operation, Process, Trigger, Event (§4.3–§4.7) | Yes |
| 4 | Who said each statement | Source trailers (§3, §6), `provenance:` (§15, §16) | Per line in Entries and Requirements; per file elsewhere |

## 2. The gap

**Worked out.** The 13 Core verbs (§5) are relations of *work*: who invokes what, what reads or mutates which Record, what emits which Event. Outside work, Core has `plays` (role binding), `refs` and `holds` (data shapes between Records), and nothing else. A domain package may name its kinds (§4.12) but "never add verbs" (§5).

So a statement about how the world is has no place to be written except prose. The examples are full of such prose (quoted in §5.4): who is accountable for a mission, who acts for whom, who belongs to which organisation. `packages/healthcare.aim` (`patientId`) and `packages/work.aim` (`assignee`) go further and require fields of type `` `string | ref(*)` `` — a type the grammar does not have — because they want to say how a record stands to a person. Prose is judged, never drawn as a line, and a person cannot say yes or no to one relation inside a sentence that holds three.

## 3. What the owner decided

**Owner.** On the first direction — a domain relation named like a domain facet, falling back safely to something Core knows — his answer was:

> "exactly what i thouht!!"

**Owner.** On which things a relation may join, after the first draft limited them to Records:

> "i would say any tow, records is data - the general concept of relations will be part of the core spec ? domain reltions are only provided through packages ?"

The first half is a decision: any two. The second half was a question. The second draft took the split it asked about (Core defines what a relation is; names come only from packages). On going ahead with that he said:

> "Yes, revise it"

**Owner.** Asked after that:

> "what about relations between intents?"

Answered in §5.6.

**Owner.** Asked whether the new construct keeps the name *relation*, with the spec's existing uses of the word for verb links reworded to *edge* (§9):

> "Yes, keep relation"

**Owner.** On the second draft's recommendation that Core ship no relation names:

> "i somehow feel there shluld be something in the core, i can also model with the core without any package - you know what i mean ?"

This reverses that recommendation. The principle is the one already set for facets (§4, §4.12): Core alone models everything coarsely, and packages only add precision. The design below — a small Core set ending in `related-to`, and package relations that name a Core relation as their origin — was put to him, and he said:

> "Yes, revise it"

**Owner.** Asked whether to accept the Core set of §5.4 as drafted, with `part-of` and `depends-on` held back:

> "accepted, i will give tihs anyway again to another reviewer"

**Owner.** On the first-version defaults:

> "Only flag actual duplicates, keep the no-inference rule, and just update the proposal for now."

**Owner.** After review of the integrated version, his sign-off on four points:

> "Spec changes: Keep them—since the checker already passes, we don't need to revert to proposal-only. You can drop the "just update the proposal for now" part from the quote or note that I later approved merging it."

> "`same-as` with `Organisation`: Approved. Record that as my decision."

> "The settled defaults (context, approvers, universal block, cross-model in v1, dropping the two softer notes): All approved as v1 defaults."

> "The two spec slips: Please fix both (§5 line 441 "relational need" → "edge", and the cross-model reference §9 → §8)."

So the integration into the specification is approved, `same-as` admitting Organisation endpoints (including across models) is his decision, and the first-version defaults of §16 are his decisions: confirmed outbound relations in context (§10), confirmation by the model owner or an existing authorised approver (§5.3), the universal `Relations` block (§5.2), cross-model relations in v1 (§5.6), and no `RELATION_SHADOWS_VERB` or repeated-words note (§5.7). Both slips are fixed in the specification.

The revision keeps six Core relation names and allows `same-as` between Organisations, including across models. It uses a universal `Relations` block, independent endpoint lists, row-level relations for rows, and confirmed outbound relations in context. The duplicate note checks only repeated statements. The picture draws the written relations, with arrows from holder to target. The first-version decisions and deferrals are recorded in §16.

---

## 4. Two kinds of statement: verbs and relations

**Worked out.**

| | Verb (§5, unchanged) | Relation (new) |
|---|---|---|
| Says | How work runs: what it calls, reads, changes, emits, produces | How things stand to each other in the world |
| Names | Closed: 13 Core verbs, plus extension verbs through the gate | A small Core set (§5.4), and package names, each with a Core relation as its origin (§6) |
| Endpoints | Fixed by the verb's table row | Per name: From and To. `related-to` joins any two facets or intents |
| Checked | Endpoints, and the model's consequences: performers, writes, States, traceability (§4.5, §9) | Endpoints, name, address and provenance. Whether it is *true* is judged by a person |
| Written | As a token in the acting facet's own blocks (Ensures, Access, Steps, Fires, …) | As a bullet in one universal block, `### Relations` |
| Drawn | As work | As a statement waiting for, or carrying, a person's yes |

§1's invariant "What is checked is kept apart from what is judged" holds this together. Verbs are the checked side. Relations are judged statements with a checked frame, as Requirements are: labels and trailers checked, words judged.

---

## 5. Core: the relation

### 5.1 What a relation is

**Worked out.** A relation is a named statement that one facet or intent (the holder) stands in a stated relation to another (the target). Its name is a Core relation (§5.4) or a package relation with a Core origin (§6). It derives no edge of §5, adds nothing to behavioural traceability (§9), and commits no work.

### 5.2 Where it is written

**Worked out.** In a block every facet may carry:

```markdown
## Persona: MissionManager

### Role

- Accountable for one mission from formulation to the end of flight; owns its reviews and their actions.

### Relations

- [responsible-for](aim:nasa.esdmd.artemis3)
- Owns the reviews held by — [related-to](aim:nasa.esdmd.artemis3#Organisation:StandingReviewBoard) — from: proposed by modelling-assistant, 2026-12-12
```

- **A bullet** is `- [<relation>](aim:<address>)`, optionally preceded by words and `— ` (as Ensures and Access bullets are, §4.3, §4.5), optionally ended by one source trailer (§5.3). Exactly one relation token per bullet, so one bullet is one statement a person can answer. For `related-to` the words are required (§5.5).
- **The address** is a facet, an intent, or a cross-model address (§5.6). Not a field, a requirement item or a row: fields relate through `ref(...)` (§7), requirements through `satisfies` and `from`, rows through entry links (§7).
- **A universal sub-block.** Every facet can carry `### Relations`, including State, Trigger and Event. It joins `Label` and `Bindings` in §4.0 and in the applicable strict sub-block lists. A promoted intent uses top-level `## Relations`.
- **Telling relations from verbs.** A parser classifies a token by the block it stands in: tokens in `Relations` are relation names; tokens anywhere else are verbs (§5). No relation name may equal a verb or derived inverse (§6). A verb inside `Relations` is a hard error, and so is a relation name outside it — today's `ILLEGAL_EDGE`, with the hint to move the bullet.

### 5.3 Who said it

**Worked out.** Each relation bullet may end with one trailer of §3/§6: `— from: proposed by <name>, <date>` for a relation an assistant added on its own, `— from: <words>` or `— from [<address>]` for the person or source behind it. Confirming rewrites the trailer and changes nothing else; rejecting removes the bullet (§6's rules, carried over). A file's `provenance: inferred` still covers every bullet in it (§15). The model owner or an existing authorised approver confirms a relation bullet. Schema lines and stated Rows keep their existing provenance rules.

### 5.4 Core relations

**Worked out.** Core ships six domain-neutral relation names. Use `related-to` with words for a relation outside the named set.

| Name | Meaning | From | To | Inverse label | Evidence in the examples |
|---|---|---|---|---|---|
| `responsible-for` | An actor answers for a thing | Persona, Organisation | any but Result | answered for by | nasa `MissionManager`: "Accountable for one mission"; nasa.esdmd: "The decision authority for Artemis missions"; club `Uebungsleiterin`: "Leads one group" |
| `acts-for` | An actor acts on another's behalf | Persona, Organisation | Persona, Organisation | represented by | legal `Counsel`: "Represents tenant Anna Müller"; nasa.jpl: "JPL is operated for the agency by Caltech under contract" |
| `member-of` | An actor belongs to a group | Persona, Organisation | Organisation | has member | club `Mitglied`: "A person who applied to the club or belongs to it"; nasa.jsc `FlightOperationsDirectorate`: "a part of the center" |
| `about` | Knowledge, a Result or a Record concerns a thing | Knowledge, Result, Record | any | described in | A `modelref` field already "says that the entry is about that node" (`values-and-checks.md`), at row level only |
| `same-as` | Two nodes, possibly in two models, denote one thing in the world | any but Persona | any but Persona | same as | The same Organisation can be named in two models. `PROBABLE_DUPLICATE` also leaves room for an explicit identity statement. |
| `related-to` | Any other relation; the words say which | any | any | related to | Every prose relation that fits none of the above |

- **`responsible-for` excludes Result.** Answering for a Result is `produces` (§4.11), a verb. Responsibility for work is allowed: being accountable for an Operation is not performing it, and performing is `invokes`.
- **Organisation identity and role binding.** Use `same-as` when two Organisation nodes denote the same organisation, including across models. Persona stays outside its endpoint lists. Use `plays` to bind a local role to a shared actor (§4.5). The identity statement leaves the two nodes and their work intact (§15).
- **`part-of` and `depends-on` are deferred.** Revisit either name when a real model shows what it needs to say (§9).
- **`replaces` / `supersedes` is not in the set.** Row-level superseding is §4.2's `### Replaces`. A model's own versions are §14 evolution, not the world. A package that needs it at facet level (a statute superseding another) declares it with origin `related-to`.

### 5.5 `related-to` and its words

**Worked out.** `related-to` makes Core complete, so nothing has to stay prose. Bare, it would be prose with extra syntax — a line no one can validate because it states no meaning. So **words before the token are required**:

```markdown
- Contradicts the termination notice — [related-to](aim:matter_41#Evidence:Exhibit)
```

Even so, it is an addressed, drawn, confirmable line. The words are what the person judges.

### 5.6 Relations between intents

**Owner.** "what about relations between intents?"

**Worked out.**

- **Intents count on both ends.** An intent is a promoted facet (§4.0), addressed `aim:<intent>`, and §4.0 accepts a promoted intent address "where syntax expects a facet address". A From or To naming a facet type also admits an intent whose `nature:` is that type. The holder writes `## Relations` at top level.
- **Subjects too.** §4.1 says a Subject "Declares none; receives none in Core", and §5 "Intents as endpoints" gives `subject` "zero Core edges". Relations are not edges of §5, so a Subject may hold and receive them. Rewording needed:
  - §4.1 *Edges* adds "Holds and receives relations".
  - In §5, "Using an intent as an endpoint its nature does not provide is a hard error" becomes "…as an *edge* endpoint…".
  - §4.0's list of places that accept a promoted intent address gains `Relations`.
- **Existing links.**
  - The tree says containment and scope (`parent:`, `## Children`, §17).
  - `## Dependencies` says what an intent requires.

  Organisational membership is a separate statement. `member-of` can join an organisation to its parent in the model tree (§4).
- **Across models.** The first version accepts `<model>/<address>` through `models:` in `AGENTS.md` (§8). This lets two models state that their Organisation nodes denote the same organisation. When the declared target model is unavailable, the relation remains written, the target can be drawn as a placeholder, and the checker reports `MODEL_UNVERIFIABLE`. Target resolution and type checking resume when that model is available.
- **Row level.** The first version uses Record references for row relations (§7). The target rules for `modelref` stay as specified in `values-and-checks.md`.

### 5.7 Duplicate statements

**Worked out.** `RELATION_RESTATES_LINK` is a note for the same explicit relation written twice. Match the holder and target addresses in order, the declared relation name, and any words that qualify it. For example, the same relation on a Record reference with `relation(...)` and in a `Relations` bullet repeats the Record-level statement. Two package names can share a Core fallback while retaining distinct meanings.

A work verb and a world relation can connect the same things. An Organisation can have an `invokes` edge and a `responsible-for` relation to the same Operation. A filing can read an exhibit during drafting and the exhibit can be filed as an annex. A plain `ref(...)`, the model tree, and `### Requires` also carry their own statements. Shared endpoints alone are insufficient to establish a duplicate. The checker uses the written forms and leaves comparisons of meaning to a person.

---

## 6. Packages: relation names with a Core origin

**Worked out.** A package (`tier: domain`, project-local, or extension) declares a relation as it declares a facet: a name, the Core relation it specialises, and narrower endpoints.

````markdown
## Relation: TreatedBy

### Origin

- `responsible-for` reversed

### Summary

A patient is in the care of a clinician.

### From

- `Persona`

### To

- `Persona`

### Inverse Label

treats
````

| Sub-block | Required | Holds |
|---|---|---|
| `### Origin` | yes | One bullet naming one Core relation, optionally followed by `reversed` |
| `### Summary` | yes | What the relation means, in the domain's words — what a person validates against |
| `### From`, `### To` | yes | One bullet per list, with backticked facet types separated by `\|`. A Core facet name admits every facet with that origin. A package facet name admits that type. |
| `### Label`, `### Inverse Label` | no | One line each, display only (§3). The default forward label splits the name into words. The default inverse label uses the Core origin’s opposite reading, taking `reversed` into account. |

- **Origin, as for facets.** `### Origin` names what a tool without the package reads (§8), exactly as a domain facet's Origin names a Core facet (§4.12). Where nothing more precise fits, the honest origin is `related-to`, and the package's name serves as its words.
- **`reversed`.** The arrow always runs **Holder → Target**. For a `reversed` origin, check the holder against the origin’s To and the target against its From. In fallback, use the origin’s Inverse Label. A patient’s `treated-by` relation still points from Patient to Clinician, with “answered for by” as the fallback label. The origin is a single Core relation (§15).
- **Narrowing only.** A package relation's From must lie within its origin's From, and its To within the origin's To — swapped when reversed. A package adds precision and never widens, as a domain facet only adds to its Core origin. `TreatedBy` above: From `Persona` lies within `responsible-for`'s To (any but Result), and To `Persona` within its From (Persona, Organisation). Violations are `RELATION_ORIGIN_WIDENED`.
- **No cardinality, symmetry or transitivity flags.** See §15.
- **Naming.** PascalCase in the heading; reversible kebab-case in models (`treated-by`), the rule of §4.12. Reserved: the kebab form of any Core verb, derived inverse, extension verb or inverse (`exposes`, `exposed-by`, `navigates`, `navigated-from`, `accesses`, `accessed-by`), and any Core relation name. `Relation` and `Relations` join §4.12's reserved facet names.
- **Collisions.** One name in two loaded packages is `PACKAGE_RELATION_COLLISION`, resolved by `aliases:` (§16), as for facets.
- **`origins:`.** `AGENTS.md` may map relation names to their origins for offline fallback, as for facets: `origins: { TreatedBy: responsible-for reversed }` (§8).

---

## 7. The row level

**Worked out.** On a reference field of a Record Schema, the modifier `relation(<name>)` carries a relation between rows:

```schema
seenBy: ref(clinic#StaffMember.id) required relation(seen-by)
```

- **Two statements in one line.** The field states the relation between the two Records. Each link written in that field states it between two rows ("enc-0412 seen by Dr. Meier").
- **Where it may stand.** Once per `ref(...)` field or reference list to a Record, in the Schema of a Record or a Record-origin facet or intent. Core names are usable where their endpoints admit Records. For `related-to`, the field’s `label(...)` or name supplies the words.
- **Endpoints must agree.** From admits the holder Record type and To admits the target Record type.
- **Row-level relations.** Use a relation with Record endpoints for row links. A `StaffMember` row is data about a person (§4.0, §4.5). The clinic uses `TreatedBy` for Persona facets and declares `SeenBy` (`PatientRecord` → `Record`, origin `related-to`) for the row link.
- **Record-level statement.** The field already states the named relation between the Records. Repeating that relation in a bullet with the same endpoints and qualifying words gets `RELATION_RESTATES_LINK` (§5.7).
- **Instances and provenance.** The link line in Entries carries its own trailer (§6, `reference/entries.md`), and "Marks travel" carries it onto the drawn line:

  ```markdown
  - seenBy: [Dr. Meier](aim:clinic#Record:StaffMember[s-17]) — from: proposed by intake-assistant, 2026-12-12
  ```

  A link in stated `### Rows` is an instance too, with only its file's provenance.

---

## 8. Fallback and checks

**Worked out.**

**Core relations** need no package. Every tool checks their names, endpoints and addresses, so a Core-only model is fully checked.

**A package relation whose package cannot be loaded:**

- **With an `origins:` entry,** check against the Core origin and use its Label in fallback. If the origin is `reversed`, swap its From and To for the check and use its Inverse Label. The arrow remains Holder → Target. A view can show the written package name beside the fallback label.
- **Without one,** it reads it as `related-to` with the package name as its words.
- **Either way,** the result is `PACKAGE_FALLBACK`, never an error. A modifier also derives its field's plain `refs`.

This differs from facets on purpose. A facet with no `origins:` entry is `PACKAGE_UNAVAILABLE`, because no Core facet is a safe reading of every domain facet. `related-to` *is* a true reading of every relation, only coarser, so a missing entry costs precision and nothing else. The price: without `origins:`, the fallback picture loses the Core meaning (a responsibility is drawn as "related to: treated by").

**Undeclared names.** A name that is neither a Core relation nor declared by any loaded package, with every declared package loaded, is `UNKNOWN_RELATION`, an error. Core always offers a correct way to write any relation (`related-to` with words), so an undeclared name is a mistake, never a necessity.

| Code | Kind | What it means | What usually resolves it | § |
|---|---|---|---|---|
| `UNKNOWN_RELATION` | Error | A name that is no Core relation and is declared by no loaded package, every declared package being loaded. | A Core name, `related-to` with words, or a package declaration. | 5 |
| `DANGLING_RELATION` | Error | The target address does not resolve in an available model. | The address of an existing facet or intent. | 9 |
| `RELATION_ENDPOINT_MISMATCH` | Error | The holder's or target's facet type (or `nature`) is not admitted by the relation's From or To. | The right relation, or the right target. | 5 |
| `RELATION_MALFORMED` | Error | A `Relations` bullet holds no token or two, holds a verb, names a field, requirement or row, has two trailers, or is a `related-to` without words. | One relation token per bullet; words before `related-to`. | 3 |
| `RELATION_MISPLACED` | Error | `relation(...)` on anything other than one Record reference field or reference list. | Use one modifier on a Record reference. | 3 |
| `RELATION_DECLARATION_INVALID` | Error | In a package: Origin, Summary, From or To missing; an Origin that is no Core relation; a type that is no facet of Core or the package; a reserved name. | The form of §6 here. | 4.12 |
| `RELATION_ORIGIN_WIDENED` | Error | In a package: From or To reaches beyond the origin's (swapped if reversed). | Narrowing the endpoints, or another origin. | 4.12 |
| `PACKAGE_RELATION_COLLISION` | Error | Two loaded packages declare one name with no `aliases:`. | Disambiguating it under `aliases:`. | 4.12, 16 |
| `RELATION_RESTATES_LINK` | Note | The same explicit relation statement is written twice, with matching holder, target, declared relation name and qualifying words. | Keep one statement and preserve its provenance. | 5 |

`PACKAGE_FALLBACK` is extended to name the relations read through `origins:` or as `related-to`. Existing codes cover the rest:

- `ILLEGAL_EDGE`: a relation name used as a verb.
- `ADDRESS_TYPE_MISMATCH`: a target written with the wrong facet type.
- `MODEL_UNVERIFIABLE`: a target in a model that is not at hand.
- `PROPOSED_LINES_WAITING`: extended to proposed relation bullets.
- `ENTRY_REFERENCE_TYPE_MISMATCH`: a row link to the wrong Record.

---

## 9. The admission case

**Worked out**, with honest gaps. Relations are a new Core construct, and the Core names are part of it. They owe what §4.0 ("Admission policy") and §5 ("Language extension policy") ask: need, real-model evidence, endpoint types, inverse rule and diagnostics.

**The construct.**

- **Need.** Statements of how the world stands, outside work, have no carrier. `plays` binds roles; `refs` and `holds` join Records only. Role and Summary prose is unaddressable and cannot be confirmed line by line. A work verb in their place (`invokes` for "is accountable for") would claim work that does not exist.
- **Real-model evidence.** The prose relations quoted in §5.4, and the invented `string | ref(*)` fields in `healthcare` and `work`. The evidence is thin in one respect: these are the project's own examples and packages, not outside models.
- **Checkable relational need — only in part.** Name, endpoints, address, provenance, origin narrowing and the restating checks are mechanical. Whether a relation is true is judged. §5 asks verbs for "checkable relational need"; relations are a deliberately different kind of statement, and §5 must say so rather than stretch "checkable".
- **Inverse rule.** None derived as an edge. Inverse labels are display only. A tool may list inbound relations as backlinks (§10).
- **Diagnostics.** §8.
- **The closed taxonomy.** The 13 verbs stay closed; domain packages still add none. §5 gains the statement that Core holds two kinds: **verbs** — closed, about work, checked against the model — and **relations** — a small Core set plus package names with Core origins, about the world, validated by people. "Aliases and domain synonyms are forbidden" keeps its force for verbs. Reserved names keep the two vocabularies distinct. A shared origin gives package relations the same coarse fallback. Each package’s Summary states its own meaning.
- **A word the spec already uses.** §5 says "Declare each relation once, at its acting node" of verbs, §8 speaks of "The relation graph", and §5's policy of "relational need". Adopting *relation* as the name of the new construct means saying *edge* in those places. **Owner** decided to keep the name (§3): "Yes, keep relation".

**Each Core name.** The test it must pass:

1. It applies in every domain.
2. A person can validate it without domain knowledge.
3. It restates no verb, the tree, `### Requires`, or a Record block (`### Replaces`).
4. It has real-model evidence.

| Name | 1 | 2 | 3 | 4 | Verdict |
|---|---|---|---|---|---|
| `responsible-for` | yes | yes | yes, with Result excluded (`produces`) | three examples | admit |
| `acts-for` | yes | yes | yes; distinct actors, unlike `plays` | two examples | admit |
| `member-of` | yes | yes | yes; §4 says nesting never means membership | two examples | admit |
| `about` | yes | yes | yes; `consults` runs from work to Knowledge, `about` from Knowledge to its subject | row-level `modelref` only | admit, evidence moderate |
| `same-as` | yes | yes, with distinct roles left to `plays` | yes, it states identity | the `PROBABLE_DUPLICATE` resolution gap and Organisation identity across models | admit, evidence moderate |
| `part-of` | yes | yes | at risk: the tree, `part(...)` | none | deferred |
| `depends-on` | yes | yes | at risk: `### Requires`, `needs` | none | deferred |
| `related-to` | yes | only through its words | yes, by construction | every prose relation | admit; words required |
| `replaces` | yes | yes | no: `### Replaces` at row level; §14 for the model | none at facet level | not admitted |

---

## 10. Context and the picture

**Worked out.** Of a node’s relations, its *What it names* context includes only confirmed outbound statements. Pending proposals stay visible in review. Inbound relations can be read as backlinks.

**Draw only what is written.** Each relation line comes from an explicit `Relations` bullet, a Schema field carrying `relation(...)`, or a written row link in that field. Its arrow runs **Holder → Target**, including in fallback. An inverse label can describe the same line from the target’s point of view (§6).

**Non-normative.** A picture can use distinct styles for verbs and relations and mark proposed lines so people can review them. A package relation can show its own label, and `related-to` can show the words that state its meaning. The examples below illustrate one such style.

---

## 11. NASA work and responsibility

**Checked example.** The [NASA directorate model](../examples/nasa/aim/nasa/esdmd/nasa.esdmd.aim) already said the directorate performs the Artemis III key decision. It now also states that the directorate is responsible for that decision. Both arrows point to the same Operation.

```mermaid
flowchart LR
    A["NASA directorate<br/>ESDMD"]
    B["Artemis III<br/>Key decision point"]
    A ==>|"invokes · work edge"| B
    A -->|"responsible-for · relation"| B
```

```markdown
## Access
- Decides a key decision point — [invokes](aim:nasa.esdmd.artemis3.lifecycle#Operation:KeyDecisionPoint)

## Relations
- [responsible-for](aim:nasa.esdmd.artemis3)
- [responsible-for](aim:nasa.esdmd.artemis3.lifecycle#Operation:KeyDecisionPoint)
```

The checker accepted both kinds of link. Repeating the written responsibility statement raised `RELATION_RESTATES_LINK`.

### Other illustrative relations

**Worked out.** These snippets illustrate Core relation names on facets in the NASA model.

```markdown
## Persona: MissionManager
### Relations
- [responsible-for](aim:nasa.esdmd.artemis3)

## Persona: FlightDirector
### Relations
- Trained and certified by — [related-to](aim:nasa.jsc#Organisation:FlightOperationsDirectorate)
```

In `nasa.jpl`, with Caltech added as `## Organisation: Caltech` in `nasa`:

```markdown
## Relations
- [member-of](aim:nasa) — from: proposed by modelling-assistant, 2026-12-12
```

and on `Caltech`: `- [acts-for](aim:nasa)` and `- [responsible-for](aim:nasa.jpl)`.

The `member-of` suggestion illustrates what a reviewer can reject. JPL’s Summary describes it as a separate organisation, so a placement under `nasa` in the tree is insufficient evidence of organisational membership.

---

## 12. Worked example: `healthcare`

**Worked out.** Uses the facets `packages/healthcare.aim` declares: `CareCase` (Subject), `PatientRecord` (Record), `ClinicalGuideline` (Knowledge), `CarePathway` (Process), `ClinicalReport` (Result). Patient and Clinician are Core Personas, as the package's text says.

**Package additions**, beside `TreatedBy` of §6:

| Relation | Origin | From → To | Inverse label |
|---|---|---|---|
| `ReferredTo` | `related-to` | `PatientRecord \| CareCase` → `Organisation` | receives referrals of |
| `DescribedIn` | `about` reversed | `Record` → `ClinicalGuideline` | describes |
| `SeenBy` | `related-to` | `PatientRecord` → `Record` | saw |

`ReferredTo` takes `related-to` honestly. A referral is neither responsibility, agency, membership nor aboutness, and forcing one would teach the fallback a wrong meaning. `DescribedIn` reverses `about`: the guideline is about the condition. Its endpoints check: From `Record` lies within `about`'s To (any), and To `ClinicalGuideline` (origin Knowledge) within `about`'s From.

**Model fragment** (`clinic/clinic.aim`, `nature: subject`):

````markdown
## Persona: Patient
### Relations
- [treated-by](aim:clinic#Persona:Clinician)

## Record: Condition
### Summary
Conditions the clinic diagnoses, by ICD-10 code.
### Relations
- [described-in](aim:clinic#ClinicalGuideline:AsthmaGuideline) — from: proposed by intake-assistant, 2026-12-12

## PatientRecord: Encounter
### Summary
One visit of a patient.
### Schema
```schema
id: string required unique key
patientId: string required
seenBy: ref(clinic#StaffMember.id) required relation(seen-by)
```
### Relations
- [referred-to](aim:clinic#Organisation:CantonalHospital)

## CarePathway: AsthmaCare
### Steps
1. Assess severity — [consults](aim:clinic#ClinicalGuideline:AsthmaGuideline)
````

`AsthmaCare` consults the guideline while performing work. The proposed `described-in` line records where the condition is described. The same guideline can be the target of both statements.

**Fallback without `healthcare`,** with `origins: { TreatedBy: responsible-for reversed, DescribedIn: about reversed }` and no entries for the other two:

- Patient → Clinician uses “answered for by” from the origin’s Inverse Label, with `treated-by` still available as the written name.
- Condition → AsthmaGuideline uses “described in” from the origin’s Inverse Label.
- `referred-to` and `seen-by` are read as `related-to` with their names as words.
- One `PACKAGE_FALLBACK` note; no error.

**Drawn**, with the package:

```text
World    Patient ───────treated by───────▶ Clinician
         Encounter ─────referred to──────▶ CantonalHospital
         Condition ┄┄┄┄┄described in┄┄┄┄▶ AsthmaGuideline   proposed: intake-assistant  [yes] [no]
Work     AsthmaCare ════consults═════════▶ AsthmaGuideline
Rows     enc-0412 ┄┄┄┄┄┄seen by┄┄┄┄┄┄┄┄┄▶ s-17 Dr. Meier    proposed: intake-assistant  [yes] [no]
```

---

## 13. Legal reading an exhibit and filing it

**Checked excerpt.** The [lease dispute model](../examples/legal/aim/matter_41/matter_41.aim) already records that the Reply Brief reads the Exhibit. The relation points back from the Exhibit to the Reply Brief. It uses Core `related-to` with the words “Filed in as an annex” and remains proposed.

```mermaid
flowchart LR
    A["Reply Brief"]
    B["Exhibit"]
    A ==>|"reads · work edge"| B
    B -.->|"filed in as an annex · proposed relation"| A
```

```markdown
## Evidence: Exhibit
### Relations
- Filed in as an annex — [related-to](aim:matter_41#Filing:ReplyBrief) — from: proposed by Codex, 2026-12-12
```

**For the reviewer.** Was the exhibit filed as an annex to this reply brief? Confirm that statement if the filing supports it, or reject it. Reading or citing the exhibit does not establish that it was attached.

The matter file passed the relation check. The full legal example still reports a pre-existing checker error on the [Exhibit Entries header](../examples/legal/aim/matter_41/matter_41.Exhibit.entries.aim). The legal result here covers the relation in the matter file.

### Possible package terms

**Worked out.** These illustrate how a `legal` package could name relations when models call for them.

| Relation | Origin | From → To |
|---|---|---|
| `Represents` | `acts-for` | `Persona` → `Persona \| Organisation` |
| `Contradicts` | `related-to` | `Evidence` → `Evidence` |
| `FiledIn` | `related-to` (would be `part-of` if admitted) | `Evidence` → `Filing` |
| `SameLeaseAs` | `related-to` | `Matter` → `Matter` |

`SameLeaseAs` relates two different matters about one lease. `FiledIn` is an illustrative package name for the annex statement shown above.

````markdown
## Relations
- [same-lease-as](aim:matter_38)

## Persona: Counsel
### Relations
- [represents](aim:matter_41#Persona:Tenant)

## Evidence: Exhibit
### Schema
```schema
...
contradicts: list(matter_41#Exhibit) relation(contradicts)
```
### Relations
- [filed-in](aim:matter_41#Filing:ReplyBrief)
````

In this sketch, the Role sentence "Represents tenant Anna Müller" becomes a node (`Persona: Tenant`) and a line a person can confirm. Without `legal`, `represents` can still be read as `acts-for` through `origins:`. A separate illustration uses a Record reference to link two explicit exhibit entries:

```markdown
## Exhibit: ex-03 — from: proposed by drafting-assistant, 2026-12-12

- contradicts:
  - [Termination notice](aim:matter_41#Evidence:Exhibit[ex-02]) — from: proposed by drafting-assistant, 2026-12-12
```

Drawn: `ex-03 ┄┄contradicts┄┄▶ ex-02`, proposed, waiting for counsel. With no package at all, the same statement could be written `- Contradicts — [related-to](…)` on a facet, or the field could carry `relation(related-to)`, its name `contradicts` serving as the words.

---

## 14. What changes in the specification

**Worked out.** These are the first-version changes incorporated into the specification.

- **§1.** The question table gains "How do things stand to each other? — Relations". The checked/judged invariant names relations.
- **§3.** Source trailers allowed on `Relations` bullets. Schema properties gain the modifier `relation(<name>)`.
- **§4.0.** `Relations` joins `Label` and `Bindings` as a universal sub-block, promoted as `## Relations`, and accepts promoted intent addresses.
- **§4.1.** Subject: "holds and receives relations". **§4.2.** Record: a reference field or reference list may carry a relation. **§4.8.** State's allowed sub-blocks gain `Relations`.
- **§4.12.** *Package relations* (`## Relation: <Name>`) per §6 here: Origin (with `reversed`), narrowing, reserved names, `aliases:`, `origins:` for relations.
- **§5.** A new subsection, *Relations*: verbs and relations as two kinds; the Core relation table of §5.4 here; the `related-to` words rule; "Intents as endpoints" restricted to edges; "relation" reworded to "edge" where it means an edge (Owner, §3).
- **§6.** A link in a field carrying a relation is an instance of it.
- **§8.** Derived sets gain relations and their backlinks. **§9.** Relations resolve like edges and stay outside traceability. **§10.** *What it names* includes only confirmed outbound relations. Each drawn relation comes from a written statement.
- **§13, `reference/diagnostic-codes.md`, `reference/diagnostics.md`.** The codes of §8 here. `PACKAGE_FALLBACK` and `PROPOSED_LINES_WAITING` are extended.
- **§16.** `origins:` and `aliases:` cover relation names.
- **`reference/values-and-checks.md`.** The relation modifier on Record references.
- **`reference/resolution-and-context.md`.** "Relationships that are no edges" gains relations.
- **Package declarations.** A package may declare a named relation with a Core origin (§4.12). The legal trial uses Core `related-to` with the words “Filed in as an annex”.

**Validation.** The NASA model and five existing examples passed the [reference checker](../examples/check.py). Its self-test passed all 22 existing checks and 14 relation checks, including duplicate detection, package fallback, confirmation, arrow direction, and the absence of inferred membership. The legal matter file passed the focused relation check in §13.

## 15. What this deliberately does not do

**Worked out.**

- **No inference.**
  - A `reversed` origin is a reading of meaning for fallback and display, not a second statement or a derived edge.
  - No transitivity, even for `member-of` or `part-of`.
  - `same-as` is read both ways and never chained or merged.
  - Nothing is derived from edges, and nothing between the facet and row levels (§7).
- **No chains.** An origin is always a Core relation; no package relation specialises another.
- **No new verbs.** The verb taxonomy and its gate are unchanged. A relation never stands in a verb's position.
- **No work.** A relation commits no performer, write, State or deadline, and joins no traceability.
- **Duplicate notes** apply to repeated written statements (§5.7).
- **No cardinality syntax.** At row level the field states it.

Core and packages provide the vocabulary of types, relation names, and allowed endpoints. The checker validates the form of a written statement and the reviewer judges its truth. With “Mira is a member of Junior Team” and “Junior Team is a member of Riverside Club” written, the picture has those two lines. A direct Mira → Riverside Club membership requires its own written statement.

---

## 16. First-version decisions and deferrals

*All items below are approved by the owner as v1 defaults (§3).*

- **Core.** The six relations in §5.4 are admitted. `same-as` includes Organisation endpoints across models (owner's decision, §3).
- **Approval.** The model owner or an existing authorised approver confirms the source trailer. Schema lines and stated Rows keep their current provenance.
- **Fallback.** A cached origin supplies the Core reading. With the package and a cached origin unavailable, use “related to — <name>” and report `PACKAGE_FALLBACK`.
- **Record references.** `relation(...)` applies only to Record references in v1. Cross-package endpoint types, changes to `modelref`, and readings of Core work verbs are deferred.

---

## Appendix — things this draft had to work around

- `open-facets.md` lists the `healthcare` facets as `Patient`, `ClinicalRecord`, `Procedure`, `Guideline`, `ClinicalOrder`; `packages/healthcare.aim` declares `CareCase`, `PatientRecord`, `ClinicalGuideline`, `CarePathway`, `ClinicalReport`. This draft uses the package. (`open-facets.md` also differs from §4 on Persona, Event, State and Trigger sub-blocks.)
- `healthcare` and `work` require fields of type `` `string | ref(*)` ``. Neither a `|` union nor `ref(*)` exists in §3, `values-and-checks.md` or the Requires form of §4.12.
- §5's table says `refs` runs "record field → record field", while §4.3 and §4.6 put `ref(...)` in Input and Payload fields. The row-level modifier is allowed in Record Schemas only, so it does not depend on which is right.
- The spec already uses "relation" for edges (§5 "Declare each relation once", §8 "The relation graph", §5 "relational need"). Decided by the owner: keep *relation* and reword those to *edge* (§3). The last one, the extension policy's "checkable relational need", now reads "checkable edge need".
- §4.0's admission policy asks a new Core facet to prove "uncheckable need", while §5 asks a verb for "checkable relational need". One of the two wordings is probably a slip. §9 here answers both.
- "One verb, one meaning" is AIM 5.9 wording; the 8.0 text keeps the rule but not the phrase or its allowance for domain readings.
- `examples/nasa/` places JPL as a child of `nasa` while its Summary says it is "an organisation that is not NASA". This is consistent with §4 (nesting is not membership) and explains why a reviewer would reject the illustrative `member-of` in §11.
