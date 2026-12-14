# sandbox-profile

> sandbox-profile.yaml — the OS cage's SOURCE (arc-013 / T-2433, design §7a).

**Type:** config | **Subsystem:** governance | **Location:** `policy/sandbox-profile.yaml`

## What It Does

sandbox-profile.yaml — the OS cage's SOURCE (arc-013 / T-2433, design §7a).
Sovereign-authored, agent-reviewable. `fw sandbox emit-profile` derives the
tier-independent STATIC FLOOR from this file plus the repo layout:
- a systemd unit    (uid demotion S5 + RO substrate S4)   → policy/sandbox-profile.d/aef-agent.service
- an nftables ruleset (egress pinned to the proxy S3)     → policy/sandbox-profile.d/aef-agent-egress.nft
- the resolved manifest (absolute paths, uid, egress)      → policy/sandbox-profile.d/sandbox-profile.resolved.yaml
`sudo fw sandbox install` deploys them (human/root only, Lock-1 Part 1 — refuses
under the agent). `fw sandbox status` reports two drift classes: source edited but
not re-emitted (stale), and emitted but not installed (drift).
This is the FLOOR only. The active per-operation mediation tier (microVM +

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

---
*Auto-generated from Component Fabric. Card: `policy-sandbox-profile.yaml`*
*Last verified: 2026-09-20*
