# be-throwaway-run

> lib/be-throwaway-run.sh — the one credential-free throwaway run of a be-tag (T-5595).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/be-throwaway-run.sh`

## What It Does

lib/be-throwaway-run.sh — the one credential-free throwaway run of a be-tag (T-5595).
Operator ruling 2026-12-05 (T-5577 decision 2): a be-tag that carries a merged outside change
to protected files is upgraded and tested once in a disposable environment with no credentials
and no reach to anything that matters, before peers are asked to field-test it.
Same container shape as tests/demo/arc016_capture.sh (fresh `--rm` container, a --no-local clone
of THIS repo as the only source), tightened for code nobody has run yet:
--network none      nothing beyond the clone, which is mounted read-only
no -e, no env-file  the host environment never enters; HOME is an empty tmpfs directory
no credential mount only the clone (ro), the step script (ro) and an output directory
--cap-drop ALL, no-new-privileges, an unprivileged user

---
*Auto-generated from Component Fabric. Card: `lib-be-throwaway-run.yaml`*
*Last verified: 2026-12-07*
