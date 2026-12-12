# t3773_estate_vendor

> T-3773 (operator ruling 2026-12-11, Option 1): a consumer's vendor sync ships no estate-bound review backend.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t3773_estate_vendor.bats`

## What It Does

T-3773 (operator ruling 2026-12-11, Option 1): a consumer's vendor sync ships no estate-bound
review backend. This estate's subscriptions live in the framework repo's committed
.context/estate/review-backends.yaml, which no vendored path covers; the vendored
policy/review-backends.yaml carries only the generic entries and the openrouter pin.
Fixture: an empty git project vendored from this framework tree (fw vendor --target), then the
vendored copy is read the way a consumer reads it (PROJECT_ROOT = consumer,
FRAMEWORK_ROOT = consumer/.agentic-framework).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t3773_estate_vendor.yaml`*
*Last verified: 2026-12-11*
