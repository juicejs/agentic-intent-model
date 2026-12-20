# Pull Request Review (Agent Skill)

A common AI agent skill — **reviewing a pull request** — written in pure **AIM v8.1 Core** instead of a 180-line prose `SKILL.md`.

## Why write an agent skill in AIM instead of prose?

Most teams write agent skills as long Markdown prompts that mix activation triggers, security rules, branching exceptions, and output formatting into one wall of text. As skills grow, agents skim middle paragraphs, rules contradict each other, and teams copy-paste the same policies into every skill.

Writing the same skill in AIM fixes all four failure modes at once:

| Problem in prose `SKILL.md` | How AIM (`pr_review.aim`) solves it |
|---|---|
| *"Stop if CI is red, and ask a maintainer on auth changes"* buried on line 140 | Explicit **`Decides`** gates (`Ready` / `Blocked`, `Standard` / `HighRisk`) and a structural **`subscribes`** wait on `Event:RiskGateCleared`. |
| Security and style policies copy-pasted across 15 skill files | One shared **`Knowledge:TeamStandards`** node linked via `[consults]` — update it once and every skill gets it live. |
| Rigid imperative prompt scripts waste tokens and lower judgment | Declares **intent** (`Requirements`, `Expects`, `Ensures`, `Result`), leaving the agent free to inspect the code intelligently. |
| Hard to see where a rule is enforced | Follow each requirement’s `satisfied-by` links to the actions and results that claim to cover it. |

## Two reviews of the same pull request

Suppose PR #42 changes authentication. While its first review waits for a maintainer, a new commit starts a second review. Each run has its own `PullRequest` snapshot. Its key is the `reviewId` that travels with the request and the clearance.

Under [`HUMAN-ON-RISK`](./aim/pr_review/pr_review.aim), `AuditDiff` sends `MaintainerSignOffRequested` for each sensitive review. If the maintainer clears the second request first, `ClearRiskGate` emits `RiskGateCleared` with the second ID. Only that run reaches `PostReviewSummary`. The first keeps waiting. For a standard change, `AuditDiff` emits clearance itself.

## AIM 8.2 preview

The checked-in model uses 8.1. In [8.2](../../reference/versions.md#agent-as-the-twelfth-core-facet), change the reviewer's heading to `## Agent: ReviewAgent` and keep `## Persona: Maintainer` for the human. Under `## Operation: ClearRiskGate`, add the following restriction.

```markdown
### Authz

- `pr_review#Persona:Maintainer`
```

The [preview tests](../test_agent_facet.py) make these edits in memory. Only the maintainer qualifies for clearance, even if the agent also gets the assignment or acts on the maintainer’s behalf.

The handoff test simulates the two waits using the model’s step links and payload references. It does not authenticate a live maintainer or post a review. Run the tests from the repository root with `python3 -m unittest examples.test_agent_facet`.

## Using this skill with any agent

In Claude Code, Codex, Gemini CLI, or Cursor, a `SKILL.md` only needs to point to the live context (in Git or over MCP):

```markdown
---
name: pr-review
description: Review a pull request against team standards with human sign-off on high-risk areas.
---

Follow `aim/pr_review/pr_review.aim` (`Process:RunCodeReview`) and satisfy every requirement listed there.
```
