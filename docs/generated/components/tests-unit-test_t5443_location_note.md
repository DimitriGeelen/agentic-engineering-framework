# test_t5443_location_note

> T-5293 — the mechanical checker of a verdict/1 vote (lib/vote_checker.py).

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_t5443_location_note.py`

## What It Does

T-5443: a seat may annotate a `<path>:<line>` Location with a trailing note
(`(note)` or `— note`). The note is stripped; the bare path:line is kept and checked
exactly as strictly as before (150-skills-manager msg 028d73f6, mistral-vibe seat).

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_t5443_location_note.yaml`*
*Last verified: 2026-11-28*
