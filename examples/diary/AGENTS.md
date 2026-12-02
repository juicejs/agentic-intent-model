---
aim_version: 8.0
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
---

# Diary example

Read the repository's `../../specification.md`. The model is `aim/diary/diary.aim`.
The two `.entries.aim` files hold the people and the journal, including the links.
A line that ends in `— from: proposed by <name>, <date>` is a suggestion that the
diarist has not confirmed. `python3 diary.py check` validates the files.
