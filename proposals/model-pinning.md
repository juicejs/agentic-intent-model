# Proposal — pinning a loaded model to its version

Status: **Draft for the owner's review** · Would touch: §16 (`models:` and `packages:` in `AGENTS.md`), `reference/diagnostic-codes.md` · Additive: no existing model breaks

## Owner

> "think in direction like package managers like npm or similar, so with AIs can literally load skill from there (safe)"

> "yes agree we need versioning thats fine - but hey AIM supports that already anyway"

> "isn't a fingerprint only on the package level ok? this is too much detail" (2026-12-13)

## Worked out

AIM already loads other models and packages by name from a location (`models:`, `packages:`) and already has versions and fingerprints. One thing is missing: the loading model cannot say what it expects to get.

A `models:` or `packages:` entry may name a location, as today, or pin a published version with its fingerprint:

```yaml
models:
  tdd:
    url: https://intentmodel.org/intentmodel/tdd@1.0.0
    fingerprint: sha256:1ced29…
```

- One fingerprint per published version, covering the whole version: its files as published.
- If what arrives does not fit the fingerprint, it is not loaded, and the new error `MODEL_FINGERPRINT_MISMATCH` says so.
- A published version never changes. A change is a new version with a new fingerprint.

The owner who adds the line pins what they checked, so it does not matter where the model is served from.
