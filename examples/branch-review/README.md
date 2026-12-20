# One decision across 500 branches

Can an owner assess a revision without reading 500 branch files? In this AIM 8.2 draft exercise, a reviewer compares two synthetic claims models and gives the owner a short recommendation. The owner can follow each finding back to the relevant rule.

## Run a blind review

From the repository root, choose a new output folder outside the checkout. Python 3.9 or later is sufficient. The generator runs offline.

```sh
python3 examples/branch-review/generate.py ../aim-branch-review
```

1. Give a fresh reviewer **only the generated folder**. Ask them to follow `REVIEW.md`. A person or an agent can do the exercise.
2. Save their recommendation before opening the [answer key](./expected.md).
3. Compare the findings, cited locations and limits of the review with the key. Different wording is fine.

The folder contains the [review prompt](./REVIEW.md), a copy of the Core specification, two ZIP archives and the [example checker’s](../check.py) summary and detailed impact reports. Each archive holds an `AGENTS.md` declaring AIM 8.2, one shared intent and 500 child intents. The generator checks both snapshots before writing them. It leaves existing folders untouched.

## What this demonstrates

The impact reports show which parts of the model depend on a shared requirement. The reviewer must assess the whole proposal and explain its consequences. This exercises [one intent, many presentations](../../specification.md#1-the-picture) and [review after a change](../../specification.md#12-bindings-and-review).

Run `python3 -m unittest discover -s examples -p 'test_branch_review.py'` to check the generated inputs and reports. The same checkout produces the same files. The test runs without an AI service. A reviewer’s judgment can vary between runs.
