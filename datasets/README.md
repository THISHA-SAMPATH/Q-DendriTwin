# datasets/

**This directory is intentionally almost empty and is excluded from Git.**

Raw datasets, processed derivatives, model checkpoints and experiment outputs all
live outside the repository, on the `D:` drive:

```
D:\qdt\datasets\   raw and processed datasets
D:\qdt\runs\       experiment outputs
D:\qdt\models\     exported .onnx artefacts
```

The reason is disk space: `C:` has 14.8 GB free, `D:` has 139 GB. See ADR-0003 in
`docs/DECISIONS.md`.

The location is configurable through the `QDT_DATA_ROOT` environment variable,
which defaults to `D:\qdt`, so another machine can relocate it without code
changes.

## Before downloading anything

Read `docs/DATA_PROVENANCE.md` first. The policy there is:

1. Verify the licence from the authoritative source **before** downloading.
2. Estimate the size and inspect the structure before pulling everything.
3. Download only the subset the current milestone needs.
4. Record source, licence, retrieval date, size and SHA-256 in
   `docs/DATA_PROVENANCE.md`.
5. Never modify raw downloads in place.

Where a dataset requires accepting terms of use, the project owner accepts them
in person. No automated tooling accepts dataset terms on the owner's behalf.

## Current state

Nothing downloaded. `D:\qdt\datasets\` is empty.

The first dataset will be BUSI (Breast Ultrasound Images), in Milestone 3. Its
planned entry, including the known duplicate-image problem that must be handled
before splitting, is already written up in `docs/DATA_PROVENANCE.md`.
