# One expense claim, two deadlines

How does a decision on day four go from on time to late? Change one rule, run a fictional claim and inspect the evidence. The walkthrough uses the [claims example](../claims/) and the [AIM 8.2 specification](../../specification.md). It leaves the original 8.1 model untouched.

From the repository root, run the following command with Python 3.9 or later and open [the local walkthrough](http://127.0.0.1:8792/).

```sh
python3 -B -m examples.claims_demo.server
```

## Try it

1. Choose **Create AIM draft**. Check the chart and approve the five-day process. **View AIM** shows the source at any point.
2. Select **Run a claim** and submit it. Choose day four, approve the claim with complete receipts and record the payment. The review should find a timely decision. File the case.
3. Enter “Decide within three working days.” Select **Preview change**. The proposed chart shows three days. Withdrawing leaves the five-day rule in force.
4. Approve the change and run a new claim with the same day-four decision. Finance now escalates on day three. The decision still misses the deadline. **See rule** links each finding to the model for that claim.
5. Open **History**. The earlier claim keeps its five-day assessment. Try returning a claim with a missing receipt to see why payment is unavailable.

## What the walkthrough does

The offline authoring assistant recognizes a limited set of English requests about the existing expense policy. It accepts a deadline of one to ten working days. It asks for clarification on unsupported requests. There is no built-in language model or network service.

To try an AI-assisted change, type your request and open **Work with an AI agent**. **Download request** includes the instructions and starting model. Give the file to your agent, then use **Import AIM** to load its complete response. Preview the proposal and decide whether to approve it. The walkthrough accepts only the example policy with a consistent deadline. It rejects changes to roles or permissions.

The approved model lives in `build/claims-demo/aim/claims/claims.aim`. Each simulated case uses a copy of the active model at submission. This is a choice for the example. AIM leaves the timing of policy changes to each project. The working-day clock starts at zero and the decision can arrive through the end of the last allowed day. The case history shows the ten latest filed claims. Earlier snapshots and events stay on disk. Use `--data-dir` with a new empty directory for a fresh walkthrough.

## Recheck the evidence independently

Choose **Download evidence** in a case review. The JSON file contains the model used for that case and the ordered events. A separate read-only program recomputes the four checks without the server or its saved verdicts.

```sh
python3 -B examples/claims_demo/review.py /path/to/CLM-001-evidence.json
```

The checks cover the deadline, escalation, separation of submitter and approver, and payment after approval. They cannot authenticate the recorded identities, establish that money moved or verify the entire claims policy. Use fictional data only.
