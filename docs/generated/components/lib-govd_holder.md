# govd_holder

> govd_holder — the privileged state-holder daemon `aef-govd` (arc-013 / T-2430).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/govd_holder.py`

## What It Does

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [govd_envelope](/docs/generated/lib-govd_envelope) | calls | govd_envelope — the authority-broker decision evaluator (arc-013 / T-2430). |
| [govd](/docs/generated/agents-govd-govd) | calls | Privileged state-holder agent (arc-013/T-2430). Agent-safe subcommands emit specs and evaluate who-commits decisions with no side effects (evaluate/propose/emit-install). The cage/daemon INSTALL (aef-gov uid, RO bind-mounts, systemd unit) is Lock-1 human/root — never run by the agent. |
| [authority-envelope](/docs/generated/policy-authority-envelope) | reads | Sovereign-authored authority envelope (arc-013/T-2430): the trust partition deciding which agent actions may be committed autonomously vs queued to the human. RO to the agent in a deployed cage — the agent commits within the envelope but cannot change it. |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [govd](/docs/generated/agents-govd-govd) | called_by | Privileged state-holder agent (arc-013/T-2430). Agent-safe subcommands emit specs and evaluate who-commits decisions with no side effects (evaluate/propose/emit-install). The cage/daemon INSTALL (aef-gov uid, RO bind-mounts, systemd unit) is Lock-1 human/root — never run by the agent. |
| [govd_relay](/docs/generated/lib-govd_relay) | called_by | govd_relay — the governance mediation relay / proxy brain (arc-013 / T-2431). |
| [govd_relay](/docs/generated/lib-govd_relay) | imported_by | govd_relay — the governance mediation relay / proxy brain (arc-013 / T-2431). |

---
*Auto-generated from Component Fabric. Card: `lib-govd_holder.yaml`*
*Last verified: 2026-06-20*
