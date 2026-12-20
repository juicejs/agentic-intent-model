# Example: Lease Dispute — Müller vs. Berg AG (AIM 8.1 + `legal` package)

This fictional lease dispute uses AIM 8.1 and the [legal package](../../packages/legal.aim). The three [sample files](./files/) contain the exhibit descriptions only. Their SHA-256 fingerprints cover the exact bytes of those text samples. They establish no facts about real documents.

Run `python3 examples/check.py examples/legal` from the repository root to verify the entries and fingerprints offline.

## What it showcases

- **Domain names.** `Matter` (`Origin: Subject`), `Evidence` (`Origin: Record`), `Regulation` (`Origin: Knowledge`), `Filing` (`Origin: Result`), and `CourtDeadline` (`Origin: Trigger`).
- **Separate actors and records.** `Persona: Counsel` and `Organisation: DistrictCourt` stay pure actors; documentary proof lives in `Evidence: Exhibit`.
- **Explicit schema fields for safe fallback:** `Evidence: Exhibit` writes its `file` and `fingerprint(document)` fields explicitly in `### Schema`, so a tool with cached origins can apply Core checks to each entry in `matter_41.Exhibit.entries.aim`.
- **Entries with provenance:** `matter_41.Exhibit.entries.aim` keeps received exhibits with their fingerprints and origin marks.

## Files

- [`AGENTS.md`](./AGENTS.md) — declares `aim_version: 8.1`, the `legal` package, and offline `origins:` fallback.
- [`aim/matter_41/matter_41.aim`](./aim/matter_41/matter_41.aim) — the matter intent (`nature: matter`), actors, regulation, exhibit schema, reply brief filing, operations, events, and statutory deadline.
- [`aim/matter_41/matter_41.Exhibit.entries.aim`](./aim/matter_41/matter_41.Exhibit.entries.aim) — documentary exhibits recorded as entries.
