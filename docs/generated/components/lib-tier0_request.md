# tier0_request

> One Tier 0 request, one answer, one run: the approval lock and the request cards (T-5930).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/tier0_request.py`

## What It Does

Upper bound for the hook's shared deadline, whatever TIER0_LOCK_TIMEOUT says. The hook
has no timeout of its own in the settings; 60 s is the lowest default Claude Code has had,
and a hook stopped by its timeout does not block.

---
*Auto-generated from Component Fabric. Card: `lib-tier0_request.yaml`*
*Last verified: 2026-12-26*
