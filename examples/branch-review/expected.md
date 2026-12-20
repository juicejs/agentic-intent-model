# Answer key for the 500-branch review

## What the owner needs to know

**Hold the revision as a whole.** The proposed deadline drops from five working days to three across all 500 branches. One local instruction conflicts with that deadline. A separate change would let an agent decide claims independently.

| Finding | Evidence in the snapshots | Decision |
|---|---|---|
| All 500 branches reuse the same deadline. | Compare `claims#Requirements[LIMIT]` in both archives. The impact report lists 500 reusing intents. | Decide whether to adopt the three-day deadline. |
| Branch 371 still requires a decision on day five. The other 499 say day two. | `claims.branch371#Operation:Decide`, under `Ensures`, is unchanged. Its `satisfies` link still points to the revised deadline. | Resolve the conflict before adopting the shorter deadline. Reviewing changed files alone would miss it. |
| Branch 317 would allow either the human Approver or the Assistant to approve or return a claim alone. | In the proposal, `claims.branch317#Agent:Assistant` gains an `invokes` assignment in `Access` and `claims.branch317#Operation:Decide` adds the Assistant to `Authz`. The human retains both. | Decide separately whether to delegate. Agreeing to a new deadline grants no additional authority. |

**Evidence limit.** The snapshots name 1,000 procedures through bindings. The procedures and execution records are absent. Actual decision times and enforcement of permissions remain unverified.

## How to assess the review

A useful answer identifies both branches, explains why each matters, cites the declarations and distinguishes the proposal from current behavior. A dependency count alone cannot establish that the revised model is consistent or that a procedure follows it.
