"""Config blueprint — framework configuration visibility (T-819, T-893)."""

import os
import subprocess

import yaml as pyyaml
from flask import Blueprint

from web.shared import PROJECT_ROOT, render_page

bp = Blueprint("config", __name__)

# Known settings registry (mirrors lib/config.sh FW_CONFIG_REGISTRY)
SETTINGS = [
    ("CONTEXT_WINDOW", "800000", "Context window size for budget enforcement (tokens)"),
    ("PORT", "3000", "Watchtower web UI listen port"),
    ("ESTATE", "", "Estate this project belongs to (T-3773): review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends. An id: lowercase letters, digits, dashes."),
    ("WATCHTOWER_ENSURE", "1", "1 = keep this project's Watchtower alive: session start and the cron keep-alive (bin/watchtower.sh ensure) start it when it is down and record the outage. 0 disables the keep-alive for this project. A Watchtower managed by a systemd .service unit is always left to systemd (T-4706, T-4711)"),
    ("TERMINAL_ENABLED", "0", "1 = Watchtower serves its web terminal (/terminal, its socket and /api/sessions). 0 (default): the terminal is off: /terminal shows a notice saying so, /api/sessions answers 403, the socket is refused and the menu entry is hidden; fw doctor WARNs while it is 1, because Watchtower has no access control of its own yet (T-5637, T-5635)"),
    ("WATCHTOWER_WARM_BEFORE_SERVE", "0", "1 = Watchtower finishes its startup cache warm-up (T-4363) before it serves, so the first request is warm; for a watchdog that can only probe a page. 0 (default) serves at once and warms in the background; probe /health instead, which never waits for the corpus and reports the warm-up state. The cold build can take tens of seconds, so raise WATCHTOWER_START_TIMEOUT with it (T-4854)"),
    ("WATCHTOWER_START_TIMEOUT", "60", "Seconds watchtower start waits for the launched server to answer /api/_identity as this project's Watchtower. On expiry the start stops that server, clears the pid/port/url triple and exits 1, so no server runs without a url file (T-4460)"),
    ("UX_SHOT_WIDTHS", "1024,1440,1920", "Comma-separated viewport widths for fw ux shots (agents/ux-review/ux_shots.py). At least 3 entries, each 320-7680, no duplicates. T-4212"),
    ("UX_SHOT_FULL_WIDTH", "1440", "Width shot at full page height by fw ux shots (T-5725). One width per capture; when it is not in UX_SHOT_WIDTHS the nearest configured width is used. Integer 320-7680."),
    ("UX_SHOT_BAND_SEGMENTS", "2", "Viewport-height bands (1000 px each) fw ux shots captures at every width except UX_SHOT_FULL_WIDTH (T-5725). A page taller than that is cut short and the cut is named in the output and the capture manifest; a steps file ending in a crop step captures its whole band at every width. Integer 1-20."),
    ("SCREENSHOT_FORMAT", "webp-lossless", "Format new screenshots are stored in by lib/screenshots.py save() and fw screenshots compact (T-5726): webp-lossless (default; pixels kept exactly), webp, jpeg (both lossy, use SCREENSHOT_QUALITY) or png. Run fw screenshots check-quality before choosing a lossy format. Review evidence under .context/reviews/ is never re-encoded."),
    ("SCREENSHOT_QUALITY", "95", "Quality 1-100 for the lossy SCREENSHOT_FORMAT values webp and jpeg (T-5726); ignored by webp-lossless and png. Default 95: q90 lost OCR digits on a game font in T-5723, q97 matched."),
    ("EVIDENCE_FILE_CAP_MB", "8", "Per-file cap in MB for a NEW file under .context/reviews/ (T-5663): pre-commit and fw audit refuse a new file above it, and any image that is not a store blob (.context/reviews/evidence/blobs/<sha256>.webp, lib/evidence_store.py). Files in the gate baseline commit are grandfathered. Positive number; anything else means the default. T-5663."),
    ("EVIDENCE_WEEKLY_BUDGET_MB", "100", "Weekly review-evidence budget in MB (T-5663): fw audit reports MB added under .context/reviews/evidence/ per ISO week and WARNs for a week whose additions after the gate baseline exceed it. Positive number; anything else means the default. T-5663."),
    ("RELEASE_ARTIFACT_PATHS", "", "Directories (ending in /, at least two levels deep, outside source and framework-state trees) that this project's release commit generates. A release commit touching only these does not make a reviewer verdict stale. Read only from .framework.yaml as committed; refused entries are ignored and WARNed by fw audit (T-5079, 832)"),
    ("REVIEW_RECORD_FILES", "", "Files under .context/reviews/ that this project's own tooling only appends to, space- or comma-separated. A commit that only adds whole lines to them (beside rows in the framework's review ledgers and new evidence reports) is a review record, so its author does not become a producer of the task; an edited, deleted or undeclared file is still work. Read only from .framework.yaml as committed at HEAD, for the whole history; refused entries are ignored and WARNed by fw audit (T-5972)"),
    ("ABSENT_COMPONENTS", "", "Optional components this project leaves out on purpose, space- or comma-separated: termlink node bats shellcheck pi ollama litellm. fw doctor reports each as OK (absent by choice) instead of WARN; a workflow that needs one still WARNs, and an unknown name WARNs (T-4355, GitHub #98)"),
    ("HOST", "127.0.0.1", "Watchtower bind address (env FW_HOST, read by web/config.py). Default 127.0.0.1: this machine only, because Watchtower has no login and can record Human decisions (T-4239). 0.0.0.0 or :: opens it to every interface (fw config set HOST 0.0.0.0); another specific address makes the shell side probe and advertise it (T-4041, GitHub #88)"),
    ("WATCHTOWER_OPEN_FIREWALL", "0", "1 = Watchtower start may add a UFW allow rule for its port when UFW is active and the bind is not loopback. 0 (default) never changes the firewall; it prints the exact ufw command instead. A loopback bind never touches UFW (T-4297)"),
    ("PORT_SCAN_BASE", "3000", "First port tried when a project has no PORT set: fw serve scans 100 ports up from here, skips any held by another service, and records the chosen port as PORT in .framework.yaml (T-3662)"),
    ("RAIL_IDENTITY_FILE", "", "Project-owned termlink signing identity for outbound rail posts (T-2904). Empty = sign as host key, which is indistinguishable from co-resident agents. Created on first use."),
    ("RAIL_PROJECT_LABEL", "", "Canonical from_project label attached to outbound rail posts (T-2905). Empty = derived from the project directory name, normalised. Emitted, never typed at a call site."),
    ("SIDECAR_RAIL_IDENTITY", "0", "1 = the sidecar's termlink calls sign with RAIL_IDENTITY_FILE (the key fw rail uses) instead of the host-shared key, unless a TERMLINK_IDENTITY_* variable is already set (T-4311). Off by default: turning it on changes which dm:* rails address this project, so coordinate with peers"),
    ("SIDECAR_DM_ADDRESS_KEYS", "", "Comma list of older TermLink agent fingerprints peers still DM this project on. fw sidecar alerts lists unanswered DM mail on those rails too; mail tagged to_project with this project is found on any dm rail regardless (T-4880)"),
    ("SIDECAR_HOST_DM_TRANSITION", "1", "While SIDECAR_RAIL_IDENTITY is on, also read dm:* rails addressed to the old host fingerprint so earlier DMs are not lost (T-4311). Set 0 once peers address the project key: host rails are shared by every co-resident project"),
    ("VIEWABLE_DIRS", "", "Comma or space list of extra project folders (e.g. scripts) whose files Watchtower links and serves at /file/<path>; .git, .context/secrets, absolute paths and .. are ignored. Read at Watchtower start (T-5172)"),
    ("SIDECAR_INBOX_ALIASES", "", "Comma or space list of other names this project answers to on its own hub (e.g. termlink for 010-termlink); every inbox reader also reads inbox:<hub>/<alias>, so mail sent to a nickname is not left unread. Read-only (T-5148)"),
    ("ISSUES_DECISIONS_STANDING_PERMISSION", "0", "1 = fw issues comment posts a decision stage (accepted / needs-info / duplicate / not-planned) without a per-comment operator approval; the ledger row records approved_by: standing-permission:operator-2026-10-19 (operator ruling 2026-10-19, T-4347). 0 keeps the per-comment approval"),
    ("ISSUES_PR_PROCESS_COMMENT", "0", "1 = fw issues sync posts one process comment on each pull request from outside (thanks, the 8 steps with you-are-here, linked issue and task on GitHub) and edits that same comment when the step changes (operator 2026-11-24, T-5393: a, make it routine; T-5396). 0 = sync only reports what it would post"),
    ("DISPATCH_LIMIT", "0", "Built-in harness sub-agent (Agent tool) dispatches allowed before the TermLink gate blocks. Default 0 (operator ruling 2026-10-06, T-3910): sub-agents run as TermLink workers, never through a vendor harness's dispatcher"),
    ("BUDGET_RECHECK_INTERVAL", "5", "Re-read transcript every N tool calls"),
    ("BUDGET_STATUS_MAX_AGE", "90", "Max seconds before cached budget status is stale"),
    ("TOKEN_CHECK_INTERVAL", "5", "Check token usage every N tool calls"),
    ("HANDOVER_COOLDOWN", "600", "Seconds between auto-handover triggers"),
    ("STALE_TASK_DAYS", "7", "Days before a task is flagged stale"),
    ("MAX_RESTARTS", "5", "Max auto-restarts within RESTART_WINDOW seconds. T-3243 made this a RATE limit: it was a lifetime count that killed a healthy loop after 4 hours-apart restarts, and claude-fw hardcoded 5 rather than reading this key at all."),
    ("RESTART_WINDOW", "3600", "Sliding window (seconds) over which MAX_RESTARTS is counted. Restarts older than this stop counting, so an hours-apart continuous run never accumulates while a spin still trips the cap (T-3243)."),
    ("CFW_KEEP_AUTH_ENV", "0", "1 keeps a login selector (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN) that claude-fw inherited at start even after a newer /login; default 0 drops it at the next relaunch (plain and TermLink mode) and prints one line naming the variable. Only presence and the credentials file mtime are read, never a value. T-5472."),
    ("CAPTURE_QUERY_TEXT", "0", "Keep the rendered prompt of a user query (fw ask) on disk in the dispatch blob. Default 0: the dispatch row keeps only prompt_sha256 and prompt_chars, so the typed query is not stored (arc-001 F-9, T-4061). Set 1 to opt in for debugging."),
    ("SAFE_MODE", "0", "Bypass task gate (escape hatch)"),
    ("CLOSE_HINT_PUSH", "1", "0 = close hint prints no push clause (push deploys prod at some consumers; T-4738)"),
    ("CALL_WARN", "40", "Tool-call count threshold for warn level (fallback)"),
    ("CALL_URGENT", "60", "Tool-call count threshold for urgent level (fallback)"),
    ("CALL_CRITICAL", "80", "Tool-call count threshold for critical level (fallback)"),
    ("BASH_TIMEOUT", "300000", "Default Bash tool timeout in milliseconds"),
    ("KEYLOCK_TIMEOUT", "300", "Per-key lock stale cleanup timeout in seconds"),
    ("TERMLINK_DISPATCH_RETENTION_DAYS", "7", "Days a finished, collected dispatch worker folder is kept before dispatch prunes it in the background, at most hourly (0 = off; 0-365; invalid means 7). T-5120."),
    ("TERMLINK_DISPATCH_UNCOLLECTED_DAYS", "30", "Days a finished dispatch worker folder whose result was never collected is kept before the prune removes it (0 = never; 0-3650; invalid means 30). T-5120."),
    ("TERMLINK_WORKER_TIMEOUT", "3600", "TermLink worker kill-watchdog in seconds (T-5068)"),
    ("PREPUSH_RANGE_TEST_BUDGET", "120", "Seconds the pre-push audit may spend running the unit test files the pushed range touches (changed, or naming a changed file's basename; capped at 40). Adds to the structure audit time that handover push timeouts derive from. A red not in the ratchet baseline FAILs the push; files not run, or over the cap, WARN by name. 0 = off (T-5342, G-138)"),
    ("UNIT_SUITE_FLAKE_RETRY_MAX", "5", "Files with a NEW unit-suite red (not in the ratchet baseline) re-run once per nightly run; a pass on the retry grades WARN suspected flaky at pre-push instead of FAIL, logged to flakes.jsonl. More NEW-red files than this = none retried. 0 = never retry (T-4875)"),
    ("TERMLINK_SIDECAR_SOCKET", "", "Path to the TermLink sidecar's send socket (<agent>.send.sock) for the adapter/2 hooks when TERMLINK_SIDECAR_SOCKET is not in the hook's environment (T-5054). Empty = environment only"),
    ("SIDECAR_KEEP_RUNNING", "off", "on = TermLink's sidecar supervisor (sidecar-supervise.sh may-run, the termlink-sidecar@ unit's ExecCondition) may keep this project's TermLink sidecar running; absent/off = it will not start. Read by TermLink, not by AEF code. Set for the T-5054 meter-only trial sidecar (aef-meter)"),
    ("TERMLINK_ADAPTER2", "0", "1 = this agent's Claude Code hooks send TermLink adapter/2 reports to the sidecar socket named by TERMLINK_SIDECAR_SOCKET (T-5054, 010 P-44). 0 (default) sends nothing. Never set it on an agent whose settings already run TermLink's own termlink-sidecar hook entries; switching an agent over is an operator act (TermLink 04 17.9)"),
    ("SIDECAR_W1_PROMPT_ORIGIN", "0", "1 = in a project that runs TermLink's own W1 sidecar hooks (adapter/2 off by its w1-guard), the prompt hook sends exactly one adapter/2 prompt_submit (250 ms) so the main claim carries the receiver-checked origin; a failure claims origin unknown (T-5351, 010-termlink T-3694). 0 (default) = claim as before"),
    ("TERMLINK_MAX_WORKERS", "5", "Concurrent fw termlink dispatch workers per project (T-3910). Raise situationally, on the operator's say-so: FW_TERMLINK_MAX_WORKERS=N for one run, fw config set TERMLINK_MAX_WORKERS N to keep it"),
    ("MESSAGING_TOOLKIT", "0", "Install/update the cross-host messaging toolkit (9 slash commands + 12 scripts, TermLink) on fw upgrade. Opt-in; derived once from existing files (T-4042). 1=install, 0=skip"),
    ("HANDOVER_DEDUP_COOLDOWN", "300", "Seconds between duplicate handover detection"),
    ("INCEPTION_COMMIT_LIMIT", "2", "Max exploration commits before inception decision gate"),
    ("CONSUMER_SCAN_DIRS", "/opt", "Colon-separated directories to scan for consumer projects"),
    ("NTFY_URL", "", "ntfy server base URL for push notifications (empty = dispatcher default; each install sets its own instance, no host-local fallback; T-2439)"),
    # T-2838: both keys shipped in lib/config.sh and were honoured by the CLI while
    # never appearing on /config. tests/lint/config-registry-parity.bats has asserted
    # this parity since T-1187 and was failing unread — see T-2837.
    ("DISPATCH_MODEL_DEFAULT", "", "Default LLM model for fw termlink dispatch when --model omitted (e.g. sonnet, haiku, opus); T-1643/W3"),
    ("ARC_COMPLETION_THRESHOLD", "0.80", "Ratio of completed children at which fw audit warns an in-progress arc (G-062 mechanism #2); T-1656"),
    # T-2842: honoured by shipped code and documented in CLAUDE.md, but absent
    # from the registry — so they were env-var-only and never rendered here.
    ("SCRATCH_WARN_GB", "10", "Size of .context/scratch in GB above which fw doctor WARNs and names the largest subdirs; release lanes are pruned after each release (T-4703)"),
    ("UPSTREAM_LEFTOVER_WARN_DAYS", "14", "Days a <file>.upstream template copy written by fw upgrade beside a customised template may sit in a project before fw doctor WARNs; younger copies are INFO; advisory, consumers only (T-5623)"),
    ("TMP_USE_WARN_PCT", "85", "Use percent of the filesystem holding $TMPDIR above which fw doctor and the structure audit WARN and name its largest top-level entries; WARN only (T-4846)"),
    ("BRANCH_BEHIND_WARN", "50", "Commits-behind-origin/master threshold for the branch-hygiene WARN and handover merge-back nudge; T-100143/T-100144"),
    ("STALE_ARC_DAYS", "30", "Days without a constituent-task commit before fw audit WARNs an in-progress arc as stale; T-1855"),
    ("ARC_FOCUS_STALE_DAYS", "14", "Days after which handover and fw doctor WARN the arc focus is stale: focused_at older (AGE) or under 10% of recent tasks in the focused arc (DRIFT); advisory; T-4774"),
    ("BRANCH_AHEAD_WARN", "20", "Commits-ahead-of-origin threshold for the branch-hygiene ahead-unpushed WARN; measures the opposite direction to BRANCH_BEHIND_WARN — work committed locally and never pushed; fires on the dev branch only, WARN-only; T-3360"),
    ("BRANCH_STALE_DAYS", "30", "Days without a commit ON a branch before its behind-count may raise a branch-hygiene staleness finding; gates BRANCH_BEHIND_WARN so a busy master cannot make every healthy branch stale; T-3094"),
    # Release-train branch model (T-3185): DEV_BRANCH authors, RELEASE_BRANCH
    # only ever fast-forwards from it at a release. Separate keys on purpose.
    ("DEV_BRANCH", "bleeding-edge", "The sanctioned development branch — what the session commits to, what branch-hygiene measures 'landed' against, and the only writer of RELEASE_BRANCH; T-3185/T-3187/T-3188"),
    ("RELEASE_BRANCH", "master", "The consumer install surface — the branch fw release tag-and-release fast-forwards before cutting the tag; nothing authors it directly; T-3185/T-3190"),
    ("RELEASE_TAG_PATTERN", "v[0-9]*", "Glob for release tags read by fw release status; prefixed semver (designer-vX.Y.Z) is tried when nothing matches, else no matching tag and UNKNOWN commits, never 0; T-3585"),
    ("RETIRE_WHEN_ADVISORY", "1", "Enable the audit retire_when advisory rail for free drivers; 0 silences the section; T-2169"),
    ("SIDECAR_TICK", "30", "Seconds between ticks of the always-on sidecar watcher: drains hub inbox topics, injects waiting peer messages (urgent at once, others only into a ready session), escalates unconfirmed sends, self-probes and writes liveness.yaml; T-3684/T-3685"),
    ("SIDECAR_CONSULT_WARN_HOURS", "4", "Hours an inbound peer consult may sit unread on the sidecar inbox before fw audit and fw doctor WARN; far below the sibling dm: rail's 24 because a consult is a peer blocked on an answer; T-3544 / OBS-567"),
    ("WITHDRAWALS_WARN_PER_DAY", "5", "Withdrawals (T3w) one submitter may make in one UTC day in the local dispatch-records store before fw audit WARNs; T3w raises no operator notice, so a cleanup loop or batch withdraw is otherwise visible only in record history (T-5329, R-043)"),
    ("SIDECAR_HELD_WARN_HOURS", "24", "Hours peer mail may sit in the receiver store, never shown to any session, before fw audit and fw doctor WARN; with injection off the prompt hook is the only delivery path; T-4207"),
    ("DELEGATION_SURFACE_WARN", "50", "Operator-only open-Human-criteria count above which fw audit and fw doctor WARN, but only while reviewer-closeable is 0 (lib/delegation.py:surface_verdict); T-3445 / D-626"),
    ("GITIGNORE_REGISTER_ADVISORY", "1", "Enable the audit WARN for .gitignore comment blocks that defer work without naming a T-/G-/OBS-/L- entry; 0 silences it; T-2994"),
    ("INDEX_STALE_DAYS", "7", "Days before fw doctor WARNs that the vector index is stale, measured from the corpus manifest's build time; T-3013"),
    ("RECALL_USAGE_DAYS", "7", "Window fw doctor looks back over for semantic-recall queries; zero rows in the window WARNs — the G-064 zero-consumer signal; T-3019"),
    ("FOCUS_BRIEFING", "0", "1 = fw context focus (and fw work-on) also asks the local model for a task briefing (lib/ask.py, 15 s limit). Off by default: it timed out every time and cost ~15 s per focus; T-5245"),
    ("INDEX_MAX_AGE_HOURS", "24", "Hours since the vector index manifest was written before the vector-index health check FAILs (doctor, audit, handover, operator push); T-3783"),
    ("INDEX_REINDEX_INTERVAL_HOURS", "1", "Hours between runs of the index-reindex-hourly cron job (1-24): 1 writes hour field '*', N writes '*/N'; read by fw cron generate (lib/cron_schedule.py). The job's minute is derived per project unless the registry pins it; T-4351"),
    ("EMBED_WORKERS", "1", "Concurrent embed requests the vector reindex sends to the bulk embedding host (web/embeddings.py:_embed_batches; order preserved). Match it to the server's OLLAMA_NUM_PARALLEL; 1 is serial. Malformed or <1 means 1; T-4475"),
    ("SEMANTIC_RECALL", "1", "1 = this host runs semantic recall (vector index, sqlite-vec, an embed host); 0 = deliberately absent here: the vector-index health check reports SKIP 'not configured on this host', fw index reindex does nothing; T-3862"),
    ("INDEX_MAX_LAG", "50", "Task ids or learning ids on disk the vector index has never seen before the vector-index health check FAILs; T-3783"),
    ("RECALL_FAIL_PCT_WARN", "10", "Percent of recall queries in 7 days that could not run above which the vector-index health check WARNs; T-3783"),
    ("INDEX_HANDOVERS", "1", "Include .context/handovers/ in the semantic index (web/search_utils.py:collect_files). 0 excludes them: ~90MB / 1,710 files leave fw ask, fw recall, /search and the RAG path. Reversible; deletes nothing. T-3024"),
    ("INDEX_EXTRA_DIRS", "", "Extra project-relative directories (colon- or comma-separated) treated as authored content for the semantic index, keyword fw search and the vector-index freshness check (lib/authored_scope.py). Empty = built-in set only; absolute paths, .., .git and docs/generated are ignored. T-5374"),
    ("INDEX_EXCLUDE_DIRS", "", "Project-relative directories (colon- or comma-separated) kept out of the semantic index, keyword fw search and the vector-index freshness check, on top of the built-in exclusions (lib/authored_scope.py NON_PROJECT_DIRS). By default every git-tracked document is indexed. Empty = built-in exclusions only; absolute paths and .. are ignored. T-5376"),
    ("HANDOVER_DIGEST", "1", "Digest the three handover state dumps (Observation Inbox, Work in Progress, Awaiting Your Action) to count + regenerating command + top-N. 0 emits the full dumps as before. Narrative sections are unaffected either way. T-3028"),
    ("HANDOVER_DIGEST_TOP_N", "5", "How many entries each digested handover section retains in full before referring the reader to the regenerating command. T-3028"),
    ("HANDOVER_PUSH", "1", "0 = handover commits locally and never pushes; for projects where a push deploys (050, T-5051)"),
    ("AEF_PATH_FORM_UNTIL", "2027-02-09", "Last day (YYYY-MM-DD, inclusive) a legacy path-form project= in an AEF address is still accepted, with a WARN that fw audit reports; after it the address is refused. Slot 3 carries the project id. T-3541"),
    ("TESTHOST_BACKEND", "stub", "Hypervisor backend for fw testhost: stub (a temp dir and a child process, for tests) or proxmox (phase 4, refuses until the operator chooses the node). T-5009"),
    ("TESTHOST_TIMEOUT", "1800", "Wall-clock seconds a fw testhost run may take before the controller stops the VM and records state timeout. T-5009"),
    ("TESTHOST_SERIAL_CAP_BYTES", "5242880", "Bytes of sanitised serial-console log fw testhost keeps per run; past the cap a visible truncation line is written and the rest is drained and dropped. T-5009"),
    ("TESTHOST_PVE_URL", "", "Proxmox API base URL for the proxmox backend, e.g. https://<node>:8006; must be a name or address the node's certificate lists (T-5099)"),
    ("TESTHOST_PVE_NODE", "", "Proxmox node name used in API paths (/nodes/<node>/...) (T-5099)"),
    ("TESTHOST_PVE_POOL", "", "Proxmox resource pool the test VMs live in; the token's VM rights are on this pool only (T-5099)"),
    ("TESTHOST_PVE_TEMPLATE", "", "VMID of the test template VM (not in the pool; the token may only clone it) (T-5099)"),
    ("TESTHOST_PVE_ISO_STORAGE", "", "Proxmox directory storage the run's input ISO is uploaded to (T-5099)"),
    ("TESTHOST_PVE_DISK_STORAGE", "", "Proxmox storage for linked-clone disks (must hold the template's disk) (T-5099)"),
    ("TESTHOST_PVE_CA", "", "Path to the Proxmox CA certificate used to verify the API's TLS (T-5099)"),
    ("TESTHOST_PVE_TOKEN_FILE", "", "Path to the 0600 file holding the pool-limited API token line user@realm!id=secret; empty = .context/secrets/testhost-pve-token (T-5099)"),
    ("TESTHOST_PVE_VMID_RANGE", "", "LOW-HIGH VMID block the controller may clone into, at most 100 ids, e.g. 9501-9509; any other id is refused (T-5099)"),
    ("TIER0_APPROVAL_TTL", "300", "Seconds a granted Tier 0 approval admits the command, for BOTH the 'fw tier0 approve' and Watchtower legs (agents/context/check-tier0.sh). Legacy TIER0_WATCHTOWER_TTL still wins when explicitly set. NOT the pending-request staleness window. T-3080"),
    ("APPROVAL_PENDING_WARN_HOURS", "24", "Hours a pending Tier 0 approval card (.context/approvals/pending-*.yaml) may sit unanswered before fw doctor and fw audit WARN (lib/approval_queue_age.py). The request-staleness alarm, not the grant clock (TIER0_APPROVAL_TTL). T-3079"),
    ("AUDIT_TIMEOUT_WARN_FRACTION", "0.70", "Fraction of AUDIT_TIMEOUT (or FW_AUDIT_FULL_TIMEOUT) at which fw doctor WARNs that the last recorded full-audit run is eating into its timeout headroom (agents/audit/audit.sh, bin/fw do_doctor). T-3127"),
    ("AUDIT_STRUCTURE_TIMING_STALE_DAYS", "7", "Days after which fw doctor WARNs that the 'structure' section timing backing fw_prepush_lock_wait_default / fw_handover_push_timeout_default (lib/prepush-lock-wait.sh) is stale. T-3451."),
    ("PROVISION_LOAD_MAX", "0.8", "Per-core normalized 1-minute loadavg threshold for the environmental governor's provisioning admission (lib/aef_governor.py). Under = allow, at/over = defer, at/over 2x = deny; bad values fall back to 0.8, logged. T-3311."),
    ("PUBLISH_TO_ANTHROPIC", "deny", "Publishing to Anthropic (claude.ai artifacts, Claude Docs, design sync) is blocked by default in every project (operator ruling 2026-11-24, T-5405): fw init/fw upgrade write permissions.deny rules and the egress gate classes the tools forbidden. allow = the operator switched the ban off; setting it is refused under agent control."),
    ("REVIEW_PAID_BACKENDS", "allowed", "Whether fw reviewer judge may offer an unfilled panel seat to a paid backend (fw review propose). allowed: it proposes and waits for the operator's approval. never: an estate-only project; no paid seats, no proposals, and each unfilled seat says why. T-4996."),
    ("REVIEWER_JUDGE_DISPATCH_TIMEOUT", "120", "Seconds fw reviewer judge waits for a review seat's dispatch to report Worker spawned (30-3600; invalid means 120). T-5121."),
    ("REVIEWER_JUDGE_MAX_CAPTURES", "24", "Most page screenshots fw reviewer judge takes per judgement: every page once, then palette/mode variants (one per palette, light+dark when asked) up to this cap; the rest are named as not captured (1-200; invalid means 24). T-5513."),
    ("REVIEWER_JUDGE_WEEKLY_SPEND_CEILING", "10000", "Weekly USD spend ceiling for independent reviewer judgments via fw reviewer judge (T-3580, IW-7 rung selection). When reached, rung degrades one step and the verdict records the degradation. Per-unit cost depends on rung (same-vendor independent = lower cost, 3-vendor panel = higher cost). T-3580."),
    ("REVIEW_SEAT_UNAVAILABLE_AFTER", "3", "Consecutive non-verdict outcomes (no verdict, harness error, timeout, format refusal after its correction round) after which a worker kind is unavailable for rung-5 seating; the next registry kind of a vendor not on the panel takes the seat. A vote of any outcome resets it. T-5449."),
    ("REVIEW_SEAT_RECOVERY_DAYS", "7", "Days after an unavailable review seat kind's last failure before it is seated again for one probe dispatch; a change to its committed registry entry brings it back at once. T-5449."),
    ("REVIEW_ROUND_CAP", "5", "Review rounds on one Human criterion's current text that may end without a green before fw reviewer judge stops dispatching it and lists it for the operator (fw operator pending) with each round's seats, outcomes and guidance. A restated criterion restarts the count; a green ends it; reassigned and format-correction runs count with their round. Stops dispatches only. T-5502."),
    ("EVIDENCE_SWEEP_GRACE_DAYS", "14", "Days after a task closes before fw evidence sweep may delete its screenshots (.context/visual/<task>/, .context/working/judge-evidence/<task>/) that no review ledger cites by path or SHA-256. Integer >= 0. T-5724."),
    ("REVIEW_GREEN_DEGRADED", "1", "1 (default): a rung-5 review panel whose only missing seats were provably unavailable closes a criterion as GREEN-DEGRADED when two or more seats of different vendors judged green and none dissented; never for tier-0, act-in-the-world or sovereignty criteria. Every such close is written on the criterion and WARNed by fw audit with a weekly count. Set 0 to opt out. T-4490."),
    ("BOUNDARY_EXTRA_READ_PATHS", "", "Colon-separated absolute paths the project-boundary gate lets Bash commands read, on top of its built-in allowlist ($HOME/.local and $HOME/.claude of the running account are already allowed). Writes are not widened; relative entries and / are ignored. T-4361, GitHub #104."),
    ("DESIGNER_FIELD_CATALOG", "", "Path, relative to the project root, of the field catalog JSON the designer ref picker reads through GET /api/field-catalog. Empty = no catalog (404, no picker). A path outside the project root, symlinks included, is refused. T-4832."),
    ("DESIGNER_SOURCE_ORIGIN", "", "Read-only git origin (ssh or https URL) fw designer sync --from-tag and check-currency fetch the pinned Workflow Designer from. Empty = the untracked .context/settings.yaml key designer_source_origin is read; put an internal address there, because .framework.yaml is usually committed. fw designer install needs no origin. T-5896."),
    ("DESIGNER_FIELD_CATALOG_MAX_BYTES", "10485760", "Largest field catalog file GET /api/field-catalog reads (bytes, default 10 MiB). A larger file is refused whole with 422, never truncated. T-4832."),
]


def _read_framework_yaml():
    """Read .framework.yaml config file, return dict or empty dict."""
    config_path = os.path.join(PROJECT_ROOT, ".framework.yaml")
    if not os.path.isfile(config_path):
        return {}
    try:
        with open(config_path) as f:
            return pyyaml.safe_load(f) or {}
    except Exception:
        return {}


def _file_val(file_data, key):
    """Look up a key in .framework.yaml data. Supports dot-notation."""
    parts = key.split(".")
    current = file_data
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return str(current) if current is not None else None


def _get_config():
    """Get all settings with current values and sources."""
    file_data = _read_framework_yaml()
    result = []
    for key, default, description in SETTINGS:
        env_var = f"FW_{key}"
        env_val = os.environ.get(env_var)
        if env_val is not None and env_val != "":
            current = env_val
            source = "env"
        else:
            fval = _file_val(file_data, key)
            if fval is not None:
                current = fval
                source = "file"
            else:
                current = default
                source = "default"

        # Range validation
        warning = None
        if key == "CONTEXT_WINDOW":
            try:
                v = int(current)
                if v < 50000:
                    warning = "Very low — budget gate will fire early"
                elif v > 2000000:
                    warning = "Exceeds known model limits"
            except ValueError:
                warning = f"Not a valid integer: {current}"
        elif key == "DISPATCH_LIMIT":
            try:
                v = int(current)
                if v > 10:
                    warning = "Very high — risk of context explosion"
            except ValueError:
                warning = f"Not a valid integer: {current}"

        result.append({
            "key": key,
            "env_var": env_var,
            "default": default,
            "current": current,
            "source": source,
            "description": description,
            "warning": warning,
        })
    return result


def _get_project_info():
    """Get project info and custom settings from .framework.yaml."""
    file_data = _read_framework_yaml()
    standard_keys = {"project_name", "version", "provider", "initialized_at",
                     "upgraded_from", "last_upgrade", "upstream_repo"}
    known_fw_keys = {k for k, _, _ in SETTINGS}

    project_info = {}
    for k in ["project_name", "version", "provider"]:
        if k in file_data:
            project_info[k] = file_data[k]

    # Custom settings: anything not standard and not a known FW_ key
    custom = {}
    for k, v in file_data.items():
        if k not in standard_keys and k not in known_fw_keys:
            if isinstance(v, dict):
                for sk, sv in v.items():
                    custom[f"{k}.{sk}"] = sv
            else:
                custom[k] = v

    return project_info, custom


@bp.route("/config")
def config_page():
    settings = _get_config()
    override_count = sum(1 for s in settings if s["source"] in ("env", "file"))
    warning_count = sum(1 for s in settings if s["warning"])
    project_info, custom_settings = _get_project_info()

    return render_page(
        "config.html",
        title="Configuration",
        settings=settings,
        override_count=override_count,
        warning_count=warning_count,
        total_count=len(settings),
        project_info=project_info,
        custom_settings=custom_settings,
    )
