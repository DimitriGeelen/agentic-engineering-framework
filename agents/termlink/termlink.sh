#!/bin/bash
# termlink.sh — Framework wrapper for TermLink cross-terminal communication
#
# Thin wrapper around the `termlink` binary. Adds framework concerns
# (task-tagging, budget checks, cleanup tracking) but delegates all
# real work to the binary. Adapted from tl-dispatch.sh (T-143, tested
# with 3 parallel workers).
#
# TermLink repo: https://onedev.docker.ring20.geelenandcompany.com/termlink
# Install: cargo install --path crates/termlink-cli
#
# Part of: Agentic Engineering Framework (T-503, from T-502 inception)
# shellcheck disable=SC2015 # A && B || true pattern is idiomatic for set -e safety
# shellcheck disable=SC2009 # ps|grep is used for process inspection with context

set -euo pipefail

# Resolve paths for config
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/config.sh"
# T-2917: fw_worker_git_identity_env — default git identity for direct
# `fw termlink dispatch` (see cmd_dispatch below).
source "$FRAMEWORK_ROOT/lib/git-identity.sh"
# T-5948: _emit_user_command, the printed-command builder (T-5304); functions are
# not inherited from bin/fw, so the cleanup KEPT line and the update hint need it.
declare -F _emit_user_command >/dev/null 2>&1 || source "$FRAMEWORK_ROOT/lib/fw-command.sh" 2>/dev/null || true

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BOLD='\033[1m'
NC='\033[0m'

# T-3595: FW_DISPATCH_DIR overrides the worker root (same name lib/dispatch_tokens.py reads),
# so tests can point cleanup at a sandbox instead of the dir live workers keep state in.
# T-4675: a tmpfs mounted over /tmp hid every /tmp/tl-dispatch/<worker> dir from the by-path
# lookups below. Workers now live under the dispatching project (.context/dispatch, gitignored);
# the old /tmp root stays a READ fallback for workers already running there. A pinned
# FW_DISPATCH_DIR is the single root, as before.
LEGACY_DISPATCH_DIR="${FW_DISPATCH_LEGACY_DIR:-/tmp/tl-dispatch}"
if [ -n "${FW_DISPATCH_DIR:-}" ]; then
    DISPATCH_DIR="$FW_DISPATCH_DIR"
    DISPATCH_ROOTS=("$DISPATCH_DIR")
else
    DISPATCH_DIR="${PROJECT_ROOT:-$(pwd)}/.context/dispatch"
    DISPATCH_ROOTS=("$DISPATCH_DIR")
    [ "$LEGACY_DISPATCH_DIR" = "$DISPATCH_DIR" ] || DISPATCH_ROOTS+=("$LEGACY_DISPATCH_DIR")
fi

# T-4675: the worker dir for <name> — the first root that holds it, else where a new one goes.
_wdir_of() {
    local r
    for r in "${DISPATCH_ROOTS[@]}"; do
        [ -d "$r/$1" ] && { printf '%s\n' "$r/$1"; return 0; }
    done
    printf '%s\n' "$DISPATCH_DIR/$1"
}

# T-4675: every worker dir across the roots (trailing slash, as the old globs gave), one per
# line; a name in an earlier root shadows the same name in a later one.
# T-5105: linear and fork-free. The old version kept every name in one string and matched the
# whole string per dir, plus two `basename` forks per dir: with ~6,800 old worker dirs a
# dispatch's worker-cap check took minutes and review seats timed out before registering.
_all_wdirs() {
    local r w n
    local -A seen=()
    for r in "${DISPATCH_ROOTS[@]}"; do
        [ -d "$r" ] || continue
        for w in "$r"/*/; do
            [ -d "$w" ] || continue
            n="${w%/}"; n="${n##*/}"
            [ -n "${seen[$n]+x}" ] && continue
            seen[$n]=1
            printf '%s\n' "$w"
        done
    done
}
TERMLINK_WORKER_TIMEOUT=$(fw_config_int "TERMLINK_WORKER_TIMEOUT" 3600)   # T-5068: 600 killed 23% of real runs

die() { echo -e "${RED}ERROR:${NC} $1" >&2; exit 1; }

# --- Orchestrator-substrate awareness (T-1643, T-1669) ---

# T-1669 — route_cache.json path (matches /opt/termlink runtime_dir resolution).
_route_cache_path() {
    if [ -n "${TERMLINK_RUNTIME_DIR:-}" ]; then
        echo "${TERMLINK_RUNTIME_DIR}/route-cache.json"
    elif [ -n "${XDG_RUNTIME_DIR:-}" ]; then
        echo "${XDG_RUNTIME_DIR}/termlink/route-cache.json"
    else
        echo "/var/lib/termlink/route-cache.json"
    fi
}

# T-1669 Step 1 — query route_cache for best model for a task_type.
# Echoes "<model>" if a stat exists (highest success_rate, ties broken by
# total volume) or empty when no data / file missing / parse failure.
# Never errors. Pure read; the cache file is JSON written by /opt/termlink hub.
_route_cache_query_best_model() {
    local task_type="$1"
    [ -n "$task_type" ] || return 0
    local cache_file
    cache_file=$(_route_cache_path)
    [ -f "$cache_file" ] || return 0
    python3 - "$cache_file" "$task_type" <<'PY' 2>/dev/null || true
import json, sys
try:
    cache = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(0)
tt = sys.argv[2]
stats = cache.get("model_stats") or {}
best = None
for s in stats.values():
    if s.get("task_type") != tt:
        continue
    succ = s.get("successes", 0)
    fail = s.get("failures", 0)
    total = succ + fail
    if total <= 0:
        continue
    rate = succ / total
    cand = (rate, total, s.get("model"))
    if best is None or cand > best:
        best = cand
if best:
    print(best[2])
PY
}

# _derive_task_type — workflow_type of the dispatched task ($1), else of the focused task.
# Echoes the derived value (e.g. "build", "inception") or empty if no focus
# or the focused task file cannot be read. Never errors — failures are silent
# (caller treats empty as "no derivation").
_derive_task_type() {
    # T-5407: $1 = the dispatched task (--task). It decides the type; focus.yaml is only
    # the fallback when no task was given. Reading focus first mislabelled a build
    # dispatch as 'inception' when focus sat on another task (w-t5405, 2026-11-24).
    local project_root="${PROJECT_ROOT:-$FRAMEWORK_ROOT}"
    local current_task="${1:-}"
    if [ -z "$current_task" ]; then
        local focus_file="$project_root/.context/working/focus.yaml"
        [ -f "$focus_file" ] || return 0
        current_task=$(awk -F': ' '/^current_task:/ {print $2; exit}' "$focus_file" 2>/dev/null | tr -d ' "')
    fi
    [ -n "$current_task" ] && [ "$current_task" != "null" ] || return 0
    local task_file
    task_file=$({ ls "$project_root"/.tasks/{active,completed}/"$current_task"-*.md 2>/dev/null || true; } | head -1)
    [ -n "$task_file" ] && [ -f "$task_file" ] || return 0
    awk -F': ' '/^workflow_type:/ {print $2; exit}' "$task_file" 2>/dev/null | tr -d ' "'
    return 0
}

# _resolve_dispatch_model — when --model not passed, fall back to
# DISPATCH_MODEL_FOR_<TASK_TYPE> then DISPATCH_MODEL_DEFAULT (W3).
# Echoes a single line for backward-compat (model only).
_resolve_dispatch_model() {
    local explicit="$1" task_type="$2"
    if [ -n "$explicit" ]; then
        echo "$explicit"
        return 0
    fi
    if [ -n "$task_type" ]; then
        local key="DISPATCH_MODEL_FOR_$(echo "$task_type" | tr '[:lower:]' '[:upper:]')"
        local v
        v=$(fw_config "$key" "" 2>/dev/null || true)
        if [ -n "$v" ]; then
            echo "$v"
            return 0
        fi
    fi
    fw_config "DISPATCH_MODEL_DEFAULT" "" 2>/dev/null || true
    return 0
}

# _resolve_dispatch_model_and_fallback — returns "<model>|<fallback_used>|<source>".
# Resolution order (T-1669 closes T-1641):
#   1. --model explicit                   → source: "explicit",      fallback_used: false
#   2. route_cache.best_model_for(tt)     → source: "route_cache",   fallback_used: true
#   3. FW_DISPATCH_MODEL_FOR_<TYPE> env   → source: "env-per-type",  fallback_used: true
#   4. FW_DISPATCH_MODEL_DEFAULT env      → source: "env-default",   fallback_used: true
#   5. (none)                             → source: "none",          fallback_used: false  → "||none"
#
# Pre-T-1669 the framework dispatch path did 3+4 only — env-var lookup, no
# learned routing. T-1669 inserts step 2: read route-cache.json (written by
# /opt/termlink hub + this framework's own outcome reports) and pick the
# model with best historical success_rate for the task_type.
# T-1669 Step 2 — record dispatch outcome into route_cache.
# Atomic JSON update (file lock + tmpfile rename) so concurrent dispatches
# from this framework and /opt/termlink hub don't lose updates. Silent on
# permission errors / missing python3 — recording is best-effort, never
# fatal to the dispatch itself.
#
# Key shape mirrors /opt/termlink RouteCache (route_cache.rs):
#   model_stats["<model>:<task_type>"] = {model, task_type, successes,
#                                          failures, last_used}
#
# T-3440: a 4th arg carries the dispatch's close_state ("incomplete" | "closed" |
# "n/a"). An incomplete close is NOT a success — the worker exited 0 with its task
# still started-work — so it lands in `failures`, and exit 0 alone no longer buys a
# success. The literal `incomplete` value is recorded in an append-only sidecar
# (dispatch-close-states.jsonl) rather than as a new ModelStats key: route-cache.json
# is shared with the TermLink hub's Rust RouteCache and its field set is pinned by
# tests/fixtures/termlink-route-cache-schema.json (T-1650). New file, no reader broken.
_route_cache_record_outcome() {
    local model="$1" task_type="$2" exit_code="$3" close_state="${4:-}" task="${5:-}"
    [ -n "$model" ] && [ -n "$task_type" ] && [ -n "$exit_code" ] || return 0
    command -v python3 >/dev/null 2>&1 || return 0
    local cache_file
    cache_file=$(_route_cache_path)
    local cache_dir
    cache_dir=$(dirname "$cache_file")
    mkdir -p "$cache_dir" 2>/dev/null || return 0
    [ -w "$cache_dir" ] || return 0
    python3 - "$cache_file" "$model" "$task_type" "$exit_code" "$close_state" "$task" <<'PY' 2>/dev/null || true
import fcntl, json, os, sys, tempfile
from datetime import datetime, timezone

cache_file, model, task_type, exit_code = (
    sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
)
close_state = sys.argv[5] if len(sys.argv) > 5 else ""
task = sys.argv[6] if len(sys.argv) > 6 else ""
key = f"{model}:{task_type}"
incomplete = (close_state == "incomplete")
# T-4844: a review seat that exited 0 with no verdict did not succeed either.
ok = (exit_code == "0") and not incomplete and close_state != "no-verdict"

# T-3440 sidecar: the outcome VALUE, uncollapsed, in a file only we read.
if close_state:
    try:
        side = os.path.join(os.path.dirname(cache_file) or ".",
                            "dispatch-close-states.jsonl")
        with open(side, "a") as f:
            f.write(json.dumps({
                "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "model": model, "task_type": task_type, "task": task,
                "exit_code": exit_code, "close_state": close_state,
                "outcome": ("incomplete" if incomplete
                            else ("success" if ok else "failure")),
            }) + "\n")
    except Exception:
        pass

lock_path = cache_file + ".lock"
lock_fd = open(lock_path, "w")
try:
    fcntl.flock(lock_fd, fcntl.LOCK_EX)
    cache = {"entries": {}, "model_stats": {}}
    if os.path.exists(cache_file):
        try:
            with open(cache_file) as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                cache = loaded
        except Exception:
            pass  # corrupt → reset
    if not isinstance(cache.get("model_stats"), dict):
        cache["model_stats"] = {}
    if not isinstance(cache.get("entries"), dict):
        cache["entries"] = {}
    stat = cache["model_stats"].get(key)
    if not isinstance(stat, dict):
        stat = {
            "model": model, "task_type": task_type,
            "successes": 0, "failures": 0, "last_used": None,
        }
    if ok:
        stat["successes"] = int(stat.get("successes", 0) or 0) + 1
    else:
        stat["failures"] = int(stat.get("failures", 0) or 0) + 1
    stat["model"] = model
    stat["task_type"] = task_type
    stat["last_used"] = datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    cache["model_stats"][key] = stat

    cache_dir = os.path.dirname(cache_file) or "."
    fd, tmp = tempfile.mkstemp(dir=cache_dir, prefix=".route-cache-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(cache, f, indent=2)
        os.replace(tmp, cache_file)
    except Exception:
        try: os.unlink(tmp)
        except Exception: pass
        raise
finally:
    try: fcntl.flock(lock_fd, fcntl.LOCK_UN)
    except Exception: pass
    lock_fd.close()
PY
}

# T-3709: build-class work never takes its model from the route cache. The cache ranks
# by close-gate outcomes a worker can satisfy with its own tests, so it steered build
# dispatches to the weakest model (haiku, 2026-10-02). These types resolve from config,
# then the strongest model.
_DISPATCH_BUILD_CLASS_TYPES="build design specification refactor"
_DISPATCH_STRONGEST_MODEL="opus"

_resolve_dispatch_model_and_fallback() {
    local explicit="$1" task_type="$2"
    if [ -n "$explicit" ]; then
        echo "${explicit}|false|explicit"
        return 0
    fi
    local build_class=false
    case " $_DISPATCH_BUILD_CLASS_TYPES " in
        *" $task_type "*) [ -n "$task_type" ] && build_class=true ;;
    esac
    if [ -n "$task_type" ]; then
        local cached=""
        if [ "$build_class" = false ]; then
            cached=$(_route_cache_query_best_model "$task_type" 2>/dev/null || true)
        fi
        if [ -n "$cached" ]; then
            echo "${cached}|true|route_cache"
            return 0
        fi
        local key="DISPATCH_MODEL_FOR_$(echo "$task_type" | tr '[:lower:]' '[:upper:]')"
        local v
        v=$(fw_config "$key" "" 2>/dev/null || true)
        if [ -n "$v" ]; then
            echo "${v}|true|env-per-type"
            return 0
        fi
    fi
    local d
    d=$(fw_config "DISPATCH_MODEL_DEFAULT" "" 2>/dev/null || true)
    if [ -n "$d" ]; then
        echo "${d}|true|env-default"
    elif [ "$build_class" = true ]; then
        echo "${_DISPATCH_STRONGEST_MODEL}|true|strongest-default"
    else
        echo "||none"
    fi
    return 0
}

# --- Prerequisite check ---

ensure_termlink() {
    command -v termlink >/dev/null 2>&1 || die "termlink not found on PATH
  Install: git clone https://onedev.docker.ring20.geelenandcompany.com/termlink && cd termlink && cargo install --path crates/termlink-cli"
    _tl_resolve_runtime_dir
}

# T-4722 (after T-3779): with TERMLINK_RUNTIME_DIR unset and no hub in the
# default dir, spawn/dispatch would register where no hub listens. Export the
# hub's dir on a `supplied` verdict and say once which source it came from.
_tl_resolve_runtime_dir() {
    [ -n "${TERMLINK_RUNTIME_DIR:-}" ] && return 0
    [ -f "$FRAMEWORK_ROOT/lib/termlink-runtime.sh" ] || return 0
    # shellcheck source=/dev/null
    . "$FRAMEWORK_ROOT/lib/termlink-runtime.sh"
    local v
    v=$(fw_termlink_runtime_resolve)
    case "$v" in
        supplied\ *)
            v=${v#supplied }
            export TERMLINK_RUNTIME_DIR="${v%% *}"
            echo "fw termlink: TERMLINK_RUNTIME_DIR was unset; using the hub's runtime dir $TERMLINK_RUNTIME_DIR (${v##*; }) (T-4722)" >&2 ;;
        ambiguous\ *)
            echo "fw termlink: WARNING: TermLink runtime: ${v#* } (T-4722)" >&2 ;;
    esac
    return 0
}

# --- Platform detection ---

is_macos() { [[ "$(uname -s)" == "Darwin" ]]; }

# --- Subcommands ---

# T-3424: hub-store parity. Two stores can coexist on one host (the systemd
# hub's /var/lib/termlink and `termlink mcp serve`'s default /tmp/termlink-0)
# and a post into the wrong one returns an offset and reads straight back —
# indistinguishable from delivery. Counts do not discriminate (the /tmp store
# is BUSY with session events; 1409-sprind measured 118 event topics there vs
# 43 on the fleet hub). MEMBERSHIP does: a known fleet channel exists only on
# the canonical store. So: (1) the MCP config must name the runtime dir the
# running hub uses; (2) the CLI's store must resolve agent-chat-arc.
_check_hub_store_parity() {
    local project_root="${PROJECT_ROOT:-$(pwd)}"
    local mcp="$project_root/.mcp.json"
    # Initialised, not merely declared: this function runs under `set -u`, and
    # hub_dir/cfg_dir are only assigned inside conditionals that do not fire when
    # no hub process is found or its environ is unreadable. A bare `local x` leaves
    # x UNSET, so the first `[ -n "$hub_dir" ]` below aborted the whole check —
    # exactly when there is no reachable hub, which is when this command is run to
    # find out why (T-5123).
    local hub_pid="" hub_dir="" cfg_dir=""
    hub_pid=$(pgrep -f "termlink hub start" 2>/dev/null | head -1)
    if [ -n "$hub_pid" ] && [ -r "/proc/$hub_pid/environ" ]; then
        hub_dir=$(tr '\0' '\n' < "/proc/$hub_pid/environ" 2>/dev/null | sed -n 's/^TERMLINK_RUNTIME_DIR=//p' | head -1)
    fi
    if [ -f "$mcp" ]; then
        cfg_dir=$(python3 -c "import json,sys; c=json.load(open(sys.argv[1])); print((c.get('mcpServers',{}).get('termlink',{}).get('env') or {}).get('TERMLINK_RUNTIME_DIR',''))" "$mcp" 2>/dev/null)
        if [ -z "$cfg_dir" ]; then
            echo -e "${YELLOW}WARN${NC}  .mcp.json termlink server sets no TERMLINK_RUNTIME_DIR — MCP channel tools default to /tmp/termlink-0, a store the fleet does not read (T-3424)"
            [ -n "$hub_dir" ] && echo "  Running hub (pid $hub_pid) uses: $hub_dir — set that in .mcp.json env"
        elif [ -n "$hub_dir" ] && [ "$cfg_dir" != "$hub_dir" ]; then
            echo -e "${YELLOW}WARN${NC}  .mcp.json TERMLINK_RUNTIME_DIR=$cfg_dir but the running hub (pid $hub_pid) uses $hub_dir — MCP posts land in a different store (T-3424)"
        else
            echo "  Hub store: ${cfg_dir}${hub_dir:+ (matches running hub pid $hub_pid)}"
        fi
    fi
    # Membership, not count: the fleet channel must resolve on the CLI's store.
    if termlink channel list 2>/dev/null | grep -q "agent-chat-arc"; then
        echo "  Fleet channel agent-chat-arc: present on the CLI's store"
    else
        echo -e "${YELLOW}WARN${NC}  agent-chat-arc is NOT on the store the CLI resolves — posts from here will not reach the fleet (T-3424)"
    fi
}

cmd_check() {
    if command -v termlink >/dev/null 2>&1; then
        local version
        # T-4641: a termlink that is on PATH but does not run must be reported, not
        # abort the script under set -e with no output.
        if ! version=$(termlink --version 2>/dev/null | head -1) || [ -z "$version" ]; then
            echo -e "${YELLOW}WARN${NC}  TermLink found at $(command -v termlink) but 'termlink --version' failed"
            echo "  Repo: https://onedev.docker.ring20.geelenandcompany.com/termlink"
            return 1
        fi
        echo -e "${GREEN}OK${NC}  TermLink installed: $version"
        echo "  Path: $(command -v termlink)"
        echo "  Repo: https://onedev.docker.ring20.geelenandcompany.com/termlink"
        _check_hub_store_parity
        return 0
    else
        echo -e "${YELLOW}WARN${NC}  TermLink not installed"
        echo "  Repo: https://onedev.docker.ring20.geelenandcompany.com/termlink"
        echo "  Install: git clone <repo> && cd termlink && cargo install --path crates/termlink-cli"
        return 1
    fi
}

cmd_spawn() {
    local task="" name="" task_type="" identity_file="" project_dir="${PROJECT_ROOT:-$(pwd)}"

    # T-4730: --help is parsed before ensure_termlink, so usage works without the binary.
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --task) task="$2"; shift 2 ;;
            --name) name="$2"; shift 2 ;;
            --task-type) task_type="$2"; shift 2 ;;
            --identity-file) identity_file="$2"; shift 2 ;;
            --project) project_dir="$2"; shift 2 ;;
            -h|--help)
                cat <<'USAGE'
Usage: fw termlink spawn [--task T-XXX] [--name N] [--task-type TYPE] [--identity-file KEY] [--project DIR]

Open a tagged TermLink terminal session.
  --task T-XXX       task the session works under (tagged task:T-XXX)
  --name N           session name (default worker-<epoch>)
  --task-type TYPE   workflow type tag (default: the task's workflow_type)
  --identity-file K  TermLink key the session registers and signs with (created if missing)
  --project DIR      project whose id the session publishes as pid=<id> (default: this project)
  -h, --help         this text
USAGE
                return 0 ;;
            *) die "Unknown option: $1 (try --help)" ;;
        esac
    done
    ensure_termlink

    [ -z "$name" ] && name="worker-$(date +%s)"

    # T-1643/W2: derive task_type from active-task workflow_type when omitted.
    if [ -z "$task_type" ]; then
        task_type=$(_derive_task_type "$task")
    fi

    local wdir
    wdir=$(_wdir_of "$name")   # T-4675: the dir cmd_dispatch made, in whichever root
    mkdir -p "$wdir"
    [ -n "$task" ] && echo "$task" > "$wdir/task"

    # Delegate to termlink spawn — it handles platform detection, shell init
    # timing, and wait-for-registration natively. (GH #9: the old code
    # reimplemented these primitives and introduced two bugs.)
    local spawn_args=(--name "$name" --wait --wait-timeout 30)
    # T-1654: canonical tag prefix is `task:` (colon), per
    # tests/fixtures/termlink-list-schema.json + T-1649 audit. Older code
    # produced `task=` (equals) which trips the orchestrator-arc tag-format
    # drift warning the framework emits against itself.
    local tags=""
    [ -n "$task" ] && tags="task:$task"
    if [ -n "$task_type" ]; then
        [ -n "$tags" ] && tags="$tags,task-type:$task_type" || tags="task-type:$task_type"
    fi
    # T-5952: the immutable project id, so the hub learns it from the registration itself. No
    # fw-project= here: that tag marks a session the sidecar may type peer mail into.
    local pid_tag=""
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/project_identity.sh"
    pid_tag=$(fw_project_pid_tag "$project_dir") || pid_tag=""
    [ -n "$pid_tag" ] && tags="${tags:+$tags,}$pid_tag"
    [ -n "$tags" ] && spawn_args+=(--tags "$tags")
    # T-5951: the session registers under its own key. --env, because the tmux server the session
    # starts on does not inherit this process's environment (T-4811).
    [ -n "$identity_file" ] && spawn_args+=(--env "TERMLINK_IDENTITY_FILE=$identity_file")
    spawn_args+=(--shell)

    # T-4222: also TASKS_DIR/CONTEXT_DIR (inherited ones steered fw writes into another project).
    # T-4217 (G-116): `termlink spawn` starts the host's default tmux server when none runs, and
    # that server's GLOBAL env is the env it was started with. Strip fw's path variables so a
    # first spawn cannot make another project's PROJECT_ROOT/FRAMEWORK_ROOT the server's global
    # env. The worker's run.sh exports its own paths (see the RUNEOF heredoc in cmd_dispatch).
    # T-4636 (T-4635 RCA): run the spawn in its own systemd scope under agentic.slice, so a tmux
    # server it starts — and every worker inside it — is outside the caller's login session and
    # survives that session's forced teardown. Empty prefix (logged once) where systemd can't.
    FW_AGENT_SCOPE_CMD=()
    if [ -f "$FRAMEWORK_ROOT/lib/agent-scope.sh" ]; then
        # shellcheck source=/dev/null
        source "$FRAMEWORK_ROOT/lib/agent-scope.sh"
        fw_agent_scope_prefix "termlink spawn $name"
    fi
    # T-4647 (SEV-1 T-4635): an ALLOW-LIST, not the name list above — any variable not on
    # lib/spawn-env.sh's list (every FW_*, CONTEXT_DIR, TASKS_DIR, …) never reaches the spawn.
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/spawn-env.sh"
    fw_spawn_env
    # T-4682: run the termlink the CALLER resolved (TERMLINK_BIN, allow-listed by T-4665, wins),
    # by absolute path. The constructed PATH (T-4666) puts claude's dir — which usually holds a
    # termlink too — ahead of the caller's, so a bare `termlink` here ran a different binary than
    # ensure_termlink checked: test stubs on PATH were bypassed and real sessions leaked.
    local tl_bin="${TERMLINK_BIN:-$(command -v termlink)}"
    env -i "${FW_SPAWN_ENV[@]}" \
        ${FW_AGENT_SCOPE_CMD[@]+"${FW_AGENT_SCOPE_CMD[@]}"} "$tl_bin" spawn "${spawn_args[@]}"
    echo -e "${GREEN}OK${NC}  Session '$name' registered"
    # T-4067: `if`, not `[ ] && echo` — as the function's last statement a false
    # test became its return status and aborted `fw termlink dispatch` under set -e.
    if [ -n "$task" ]; then echo "  Tagged: $task"; fi
    if [ -n "$task_type" ]; then echo "  Task-type: $task_type"; fi
}

cmd_exec() {
    ensure_termlink
    local session="${1:-}"
    shift || true
    local command_str="$*"

    [ -z "$session" ] && die "Usage: fw termlink exec <session> <command>"
    [ -z "$command_str" ] && die "Usage: fw termlink exec <session> <command>"

    # Delegate to termlink interact --json (the star primitive)
    termlink interact "$session" "$command_str" --json 2>/dev/null \
        || die "Failed to execute command in session '$session'"
}

# T-3910: names of this project's dispatch workers that are still running — a
# worker dir with no exit_code whose TermLink session is still listed (a dead
# worker that never wrote exit_code must not hold a slot forever), and whose
# meta.json names this project (DISPATCH_DIR is shared by every project here).
_running_workers() {
    local project_dir="$1" listed wdir n proj real
    listed=$(termlink list 2>/dev/null || true)
    real=$(readlink -f "$project_dir" 2>/dev/null || echo "$project_dir")
    local _wds; mapfile -t _wds < <(_all_wdirs)   # T-4675: project root, then legacy /tmp
    for wdir in ${_wds[@]+"${_wds[@]}"}; do
        [ -d "$wdir" ] || continue
        [ -f "$wdir/exit_code" ] && continue
        n=$(basename "$wdir")
        printf '%s\n' "$listed" | grep -qw -- "$n" || continue
        _worker_in_project "$wdir" "$real" || continue
        printf '%s\n' "$n"
    done
}

# T-4558: true when <wdir>/meta.json names the project whose resolved path is <real>.
# A dir with no meta.json, or naming another project, is not this project's worker.
_worker_in_project() {
    local wdir="$1" real="$2" proj
    # T-4675: a dir under this project's own root was dispatched from here (--project may
    # have pointed the worker elsewhere), so it is this project's to count and clean.
    case "$(readlink -f "$wdir" 2>/dev/null)/" in "$real/.context/dispatch/"*) return 0 ;; esac
    proj=$(sed -n 's/^  "project": "\(.*\)",$/\1/p' "$wdir/meta.json" 2>/dev/null | head -1)
    [ -n "$proj" ] || return 1
    [ "$(readlink -f "$proj" 2>/dev/null || echo "$proj")" = "$real" ]
}

# T-4558: the ERE that marks a process as a live worker, derived from DISPATCH_WORKER_KINDS
# so a new kind is covered by default. A kind whose process is not named after it maps here.
_active_worker_re() {
    local k re=""
    for k in $DISPATCH_WORKER_KINDS; do
        case "$k" in
            ollama-loop) k='ollama-tool-loop' ;;       # tools/ollama-tool-loop.py
            antigravity) k='antigravity|/agy( |$)' ;;  # binary is .../bin/agy (policy/review-backends.yaml)
        esac
        re="${re:+$re|}$k"
    done
    printf '%s' "$re"
}

# T-3910 (operator ruling 2026-10-06): at most TERMLINK_MAX_WORKERS (default 5)
# concurrent workers per project. Raising it is situational and the operator's
# call — the refusal says how, and tells the agent to ask rather than raise it.
_enforce_worker_cap() {
    local project_dir="$1" name="$2" max running count
    max=$(fw_config_int "TERMLINK_MAX_WORKERS" 5)
    running=$(_running_workers "$project_dir")
    count=$(printf '%s' "$running" | grep -c . || true)
    [ "${count:-0}" -lt "$max" ] && return 0
    echo -e "${RED}REFUSED${NC}  dispatch '$name': $count of $max concurrent TermLink workers already running for this project:" >&2
    printf '%s\n' "$running" | sed 's/^/    /' >&2
    echo "  Wait for one to finish (fw termlink status / fw termlink wait), or — if more parallel" >&2
    echo "  work is genuinely needed — ASK THE OPERATOR for a higher cap (10, 15, 20 …). Do not raise it yourself." >&2
    echo "  With their yes: FW_TERMLINK_MAX_WORKERS=N for this run, or fw config set TERMLINK_MAX_WORKERS N." >&2
    exit 1
}

# T-4637 (T-4635 RCA): a worker SIGKILLed with its slice never writes exit_code, so
# "no exit_code" alone reads as running forever and the parent's monitor never fires.
# VANISHED = no exit_code, no run.sh or other process naming the dir, and its output
# (result.jsonl, else the dir itself) unchanged for <minutes>. A dir still being set
# up by cmd_dispatch is fresh, so it is not reported.
_worker_vanished() {
    local wdir="${1%/}" minutes="$2" out procs
    [ -f "$wdir/exit_code" ] && return 1
    _runtime_alive "$wdir" && return 1
    # Capture first: in `ps | grep "$wdir/"` the grep's own argv would match.
    procs=$(ps -eo args= 2>/dev/null) || procs=""
    grep -qF -- "$wdir/" <<< "$procs" && return 1
    out="$wdir"
    [ -f "$wdir/result.jsonl" ] && out="$wdir/result.jsonl"
    [ -n "$(find "$out" -maxdepth 0 -mmin "+$minutes" 2>/dev/null)" ]
}

cmd_vanished() {
    local minutes json=false wdir n proj found=0 real
    minutes=$(fw_config_int "TERMLINK_VANISHED_MINUTES" 10)
    while [ $# -gt 0 ]; do
        case "$1" in
            --minutes) minutes="$2"; shift 2 ;;
            --json) json=true; shift ;;
            -h|--help)
                cat <<'USAGE'
Usage: fw termlink vanished [--minutes N] [--json]

List dispatch workers that VANISHED: no exit_code, no live process, and output
(result.jsonl, else the worker dir) unchanged for N minutes (default
TERMLINK_VANISHED_MINUTES, 10). Such a worker was killed without finishing (T-4635);
waiting on it never returns. Exit 1 when any vanished, 0 when none.
  -h, --help    this text
USAGE
                return 0 ;;
            *) die "Unknown option: $1" ;;
        esac
    done
    [[ "$minutes" =~ ^[0-9]+$ ]] || die "--minutes must be a non-negative integer"
    $json && echo "["
    local _wds; mapfile -t _wds < <(_all_wdirs)   # T-4675: project root, then legacy /tmp
    for wdir in ${_wds[@]+"${_wds[@]}"}; do
        [ -d "$wdir" ] || continue
        _worker_vanished "$wdir" "$minutes" || continue
        n=$(basename "$wdir")
        proj=$(sed -n 's/^  "project": "\(.*\)",$/\1/p' "$wdir/meta.json" 2>/dev/null | head -1)
        if $json; then
            [ "$found" -gt 0 ] && echo ","
            printf '  {"name": "%s", "dir": "%s", "project": "%s", "task": "%s"}' \
                "$n" "${wdir%/}" "$proj" "$(cat "$wdir/task" 2>/dev/null)"
        else
            echo -e "${RED}VANISHED${NC}  $n  (${proj:-unknown project}) — no exit_code, no process, output quiet > ${minutes}m"
        fi
        found=$((found + 1))
    done
    if $json; then echo ""; echo "]"; fi
    if [ "$found" -gt 0 ] && ! $json; then
        echo "  The worker was killed before it could finish (T-4635). Read what it left (fw termlink result <name>), then re-dispatch." >&2
    fi
    [ "$found" -eq 0 ]
}

cmd_status() {
    ensure_termlink

    echo -e "${BOLD}=== TermLink Sessions ===${NC}"

    # Show dispatch workers with status (adapted from tl-dispatch.sh cmd_status)
    if [ -n "$(_all_wdirs)" ]; then
        local vanished_min
        vanished_min=$(fw_config_int "TERMLINK_VANISHED_MINUTES" 10)
        local _wds; mapfile -t _wds < <(_all_wdirs)   # T-4675: project root, then legacy /tmp
        # T-5105: one `termlink list` for the whole loop, not one per worker dir (~6,800 here).
        local _tl_listed; _tl_listed=$(termlink list 2>/dev/null || true)
        for wdir in ${_wds[@]+"${_wds[@]}"}; do
            [ -d "$wdir" ] || continue
            local name
            name="${wdir%/}"; name="${name##*/}"
            local status="running"
            if [ -f "$wdir/exit_code" ]; then
                local ec
                ec=$(cat "$wdir/exit_code")
                [ "$ec" = "0" ] && status="complete" || status="failed (exit: $ec)"
            elif _worker_vanished "$wdir" "$vanished_min"; then
                status="VANISHED"   # T-4637: killed without exit_code
            fi
            local session_alive="no"
            grep -q -- "$name" <<<"$_tl_listed" && session_alive="yes" || true
            local task_tag=""
            [ -f "$wdir/task" ] && task_tag=" [$(cat "$wdir/task")]"
            # T-3440: exit 0 is not the whole story — surface whether the task
            # the worker was dispatched for actually reached a close.
            local close_tag=""
            if [ -f "$wdir/close_state" ]; then
                local cs
                cs=$(cat "$wdir/close_state" 2>/dev/null)
                [ "$cs" = "n/a" ] || close_tag="  close: $cs"
                [ "$cs" = "timeout" ] && close_tag="  close: TIMEOUT (killed by watchdog; fw termlink result $name)"   # T-5068
            fi
            printf "  %-20s  status: %-20s  session: %s%s%s\n" "$name" "$status" "$session_alive" "$task_tag" "$close_tag"
        done
        echo ""
    fi

    # Show all TermLink sessions
    echo "All TermLink sessions:"
    termlink list 2>/dev/null || echo "  None"
}

cmd_cleanup() {
    local orphan_count=0 removed_count=0 kept_count=0
    local dry_run=false assume_yes=false

    # T-3651: parse arguments BEFORE touching anything. This function used to ignore its
    # arguments, so `--help` and `--dry-run` ran the full destructive cleanup.
    while [ $# -gt 0 ]; do
        case "$1" in
            -h|--help)
                cat <<'USAGE'
Usage: fw termlink cleanup [--dry-run|-n] [--yes|-y]

Remove finished dispatch workers' directories and terminate orphaned worker processes.
Stop the TermLink endpoint a finished worker left registered (T-4152: workers dispatched
before the exec fix kept their shell at its prompt, 'ready' forever) — only when the worker
dir holds a run.sh, its exit_code is final (review workers: finalised) and run.sh is no
longer running; never any session that is not such a dispatch worker.
Active workers, unfinalised review workers and uncollected results are never removed.
Only this project's workers (meta.json "project" = PROJECT_ROOT) are considered (T-4558).

  --dry-run, -n   print the plan (dirs to remove, PIDs to signal, endpoints to stop, uncollected
                  results); change nothing
  --yes, -y       consent to the removal/termination without a prompt
  --help, -h      this text

A result is "collected" once `fw termlink result <worker>` has printed it. Without --yes the
removal needs an interactive confirmation; with no tty it refuses (exit 3) and removes nothing.
Exit codes: 0 ok, 2 unknown option, 3 consent required.
USAGE
                return 0 ;;
            -n|--dry-run) dry_run=true ;;
            -y|--yes) assume_yes=true ;;
            *) echo "fw termlink cleanup: unknown option '$1' (try --help)" >&2; return 2 ;;
        esac
        shift
    done

    [ -n "$(_all_wdirs)" ] || {   # T-4675: across every root
        echo "No dispatch workers to clean up."
        [ "$dry_run" = true ] || { command -v termlink >/dev/null 2>&1 && termlink clean 2>/dev/null || true; }
        return 0
    }

    # T-3595: decide per worker, delete per worker. This used to end in
    # `rm -rf "$DISPATCH_DIR"`, which took the dirs of the ACTIVE workers it had just
    # skipped (result, exit_code, meta, completion signing). Only dirs listed in
    # $remove are ever deleted: finished (exit_code present) or orphaned-and-terminated.
    local remove=() uncollected=() orphan_plan=() endpoint_plan=()
    # T-4152: one snapshot of the registered sessions, for the leaked-endpoint check below.
    local tl_json=""
    command -v termlink >/dev/null 2>&1 && tl_json=$(termlink list --json 2>/dev/null || true)
    # T-4558: DISPATCH_DIR is shared by every project on the host — act only on this project's
    # workers (meta.json "project"), the same scope _running_workers applies to the cap.
    local project_dir="${PROJECT_ROOT:-$(pwd)}" real_project other_count=0
    real_project=$(readlink -f "$project_dir" 2>/dev/null || echo "$project_dir")
    local active_re
    active_re=$(_active_worker_re)
    local _wds; mapfile -t _wds < <(_all_wdirs)   # T-4675: project root, then legacy /tmp
    for wdir in ${_wds[@]+"${_wds[@]}"}; do
        [ -d "$wdir" ] || continue
        local wname
        wname=$(basename "$wdir")
        if ! _worker_in_project "$wdir" "$real_project"; then
            other_count=$((other_count + 1))
            continue
        fi

        # Finished workers. T-3580 round 7 (codex MEDIUM-3): a REVIEW worker is finished only
        # once its runtime has finalised it — `exit_code` is written BEFORE the completion is
        # signed, so deleting in that window destroyed the result and the signing. Same test
        # `_worker_done` applies for `fw termlink wait`.
        if [ -f "$wdir/exit_code" ]; then
            if _worker_done "$wdir"; then
                # T-4152: a finished dispatch worker whose session is still registered leaked
                # its endpoint. Stop it only when this dir is provably a dispatch worker's
                # (cmd_dispatch wrote run.sh) and its run.sh is no longer running.
                if [ -f "$wdir/run.sh" ] && ! _runtime_alive "$wdir"; then
                    local sid
                    sid=$(_dispatch_session_id "$tl_json" "$wname")
                    [ -z "$sid" ] || endpoint_plan+=("$wname|$sid")
                fi
                # T-3651/T-4558: a result nobody has read is never removed — the dir is kept
                # (its endpoint above is still stopped) until `fw termlink result` collects it.
                if [ ! -f "$wdir/collected" ] && { [ -s "$wdir/result.md" ] || [ -s "$wdir/result.jsonl" ]; }; then
                    uncollected+=("$wdir")
                    echo -e "${YELLOW}KEPT${NC}    Worker '$wname' has an uncollected result — collect it with: $(_emit_user_command "termlink result $wname")"
                    kept_count=$((kept_count + 1))
                else
                    remove+=("$wdir")
                fi
            else
                echo -e "${YELLOW}KEPT${NC}    Worker '$wname' exited but its review completion is not finalised yet — not removed"
                kept_count=$((kept_count + 1))
            fi
            continue
        fi

        # T-577: Detect and kill orphaned dispatch processes
        # An orphan = dispatch worker dir exists, no exit_code file, but process may still run
        # This catches processes left behind by termlink run timeout (upstream bug) or crashes
        local worker_pids=""
        worker_pids=$(ps aux 2>/dev/null | grep -F "$wdir" | grep -v grep | awk '{print $2}' || true)

        if [ -z "$worker_pids" ]; then
            # No exit_code and no process: crashed, or still being set up by cmd_dispatch.
            # Not provably finished, so it is kept (T-3595).
            echo -e "${YELLOW}KEPT${NC}    Worker '$wname' has no exit_code and no process — not removed"
            kept_count=$((kept_count + 1))
            continue
        fi

        # T-843/T-972: Check if a worker process is actively running — if so, skip (not orphaned)
        # Must check BOTH the matched PIDs AND their child processes, because
        # run.sh (matched by grep $wdir) spawns claude -p as a child process
        # whose args don't contain $wdir. T-3595/T-4558: every dispatch worker kind counts —
        # $active_re is derived from DISPATCH_WORKER_KINDS (_active_worker_re), above the loop.
        local has_worker=false
        for pid in $worker_pids; do
            local cmd_line
            cmd_line=$(ps -p "$pid" -o args= 2>/dev/null || echo "")
            if echo "$cmd_line" | grep -qE "$active_re"; then
                has_worker=true
                break
            fi
            # T-972: Also check child processes of this PID
            local child_pids
            child_pids=$(ps --ppid "$pid" -o pid= 2>/dev/null || true)
            for cpid in $child_pids; do
                local child_cmd
                child_cmd=$(ps -p "$cpid" -o args= 2>/dev/null || echo "")
                if echo "$child_cmd" | grep -qE "$active_re"; then
                    has_worker=true
                    break 2
                fi
            done
        done

        if [ "$has_worker" = true ]; then
            echo -e "${GREEN}ACTIVE${NC}  Worker '$wname' has running worker process — skipping"
            kept_count=$((kept_count + 1))
            continue
        fi

        # T-3651: the scan only PLANS. Signalling happens after the consent gate below.
        orphan_plan+=("$wdir|$(echo $worker_pids)")
        orphan_count=$((orphan_count + 1))
        remove+=("$wdir")
    done

    # ---- plan ----
    local d
    for d in "${remove[@]}"; do
        echo "PLAN    remove $(basename "$d")"
    done
    local entry
    for entry in "${orphan_plan[@]}"; do
        echo -e "${YELLOW}ORPHAN${NC}  Worker '$(basename "${entry%%|*}")': would SIGTERM PID(s) ${entry#*|}"
    done
    for entry in "${endpoint_plan[@]}"; do
        echo "PLAN    stop endpoint ${entry%%|*} (${entry#*|}) — worker finished, session still registered"
    done
    echo "Plan: remove ${#remove[@]} dir(s), terminate ${orphan_count} orphan(s), stop ${#endpoint_plan[@]} leaked endpoint(s), keep $kept_count (${#uncollected[@]} with uncollected results); ${other_count} other project(s)' worker dir(s) not touched."

    if [ "$dry_run" = true ]; then
        echo "Dry run — nothing changed."
        return 0
    fi

    # ---- consent gate ----
    if [ $(( ${#remove[@]} + ${#endpoint_plan[@]} )) -gt 0 ] && [ "$assume_yes" != true ]; then
        if [ -t 0 ] && [ -t 1 ]; then
            local reply=""
            read -r -p "Proceed? [y/N] " reply || true
            case "$reply" in
                y|Y|yes|YES) ;;
                *) echo "Aborted — nothing changed."; return 1 ;;
            esac
        else
            echo "fw termlink cleanup: refusing — removal needs consent and there is no tty. Re-run with --yes (or --dry-run to inspect). Nothing was removed or signalled." >&2
            return 3
        fi
    fi

    # ---- act ----
    for entry in "${orphan_plan[@]}"; do
        echo -e "${YELLOW}ORPHAN${NC}  Worker '$(basename "${entry%%|*}")' has running processes without TermLink session"
        local pid
        for pid in ${entry#*|}; do
            echo "  PID $pid: $(ps -p "$pid" -o args= 2>/dev/null || echo unknown)"
            kill "$pid" 2>/dev/null && echo "  -> Sent SIGTERM to $pid" || true
        done
    done

    [ "$orphan_count" -gt 0 ] && echo -e "${YELLOW}Cleaned $orphan_count orphaned worker(s)${NC}"

    # T-4152: stop leaked endpoints. SIGHUP ends the idle interactive shell (it ignores
    # SIGTERM), its session deregisters; `termlink clean` below sweeps any dead remainder.
    local stopped_count=0
    for entry in "${endpoint_plan[@]}"; do
        if termlink signal "${entry#*|}" HUP >/dev/null 2>&1; then
            echo "STOPPED endpoint ${entry%%|*} (${entry#*|})"
            stopped_count=$((stopped_count + 1))
        else
            echo -e "${YELLOW}WARN${NC}    could not signal endpoint ${entry%%|*} (${entry#*|})"
        fi
    done
    [ "$stopped_count" -eq 0 ] || sleep 1

    # Collect tracked window IDs (macOS only) — of removed workers only: phase 1 below
    # kill -9's everything on the window's TTY, which would take an active worker with it.
    local window_ids=""
    local wdir
    for wdir in "${remove[@]}"; do
        [ -f "$wdir/window_id" ] && window_ids="${window_ids:+$window_ids }$(cat "$wdir/window_id")"
    done

    # Deregister stale TermLink sessions
    command -v termlink >/dev/null 2>&1 && termlink clean 2>/dev/null || true

    # 3-phase Terminal cleanup (T-074/T-143 — NEVER close directly)
    if is_macos && [ -n "$window_ids" ]; then
        # Phase 1: Kill child processes via TTY (spare login/shell PID)
        for wid in $window_ids; do
            local tty
            tty=$(osascript -e "tell application \"Terminal\" to try
                return tty of tab 1 of window id $wid
            end try" 2>/dev/null || true)
            if [ -n "$tty" ]; then
                ps -t "${tty#/dev/}" -o pid=,comm= 2>/dev/null \
                    | grep -v -E '(login|-zsh|-bash)' \
                    | awk '{print $1}' | xargs kill -9 2>/dev/null || true
            fi
        done
        sleep 2

        # Phase 2: Exit shells gracefully
        for wid in $window_ids; do
            osascript -e "tell application \"Terminal\" to try
                do script \"exit\" in window id $wid
            end try" 2>/dev/null || true
        done
        sleep 2

        # Phase 3: Close remaining windows by tracked reference
        if [ -n "$window_ids" ]; then
            local id_list=""
            for wid in $window_ids; do
                id_list="${id_list:+$id_list, }$wid"
            done
            osascript -e "tell application \"Terminal\"
                set targetIds to {$id_list}
                repeat with w in (reverse of (windows as list))
                    try
                        if (id of w) is in targetIds then close w
                    end try
                end repeat
            end tell" 2>/dev/null || true
        fi
    fi

    for wdir in "${remove[@]}"; do
        rm -rf "$wdir" && removed_count=$((removed_count + 1))
    done
    # The top-level dir goes only when nothing is left in it.
    local _root
    for _root in "${DISPATCH_ROOTS[@]}"; do rmdir "$_root" 2>/dev/null || true; done

    local summary="Cleaned up $removed_count worker(s)"
    [ "$orphan_count" -gt 0 ] && summary="$summary ($orphan_count orphan(s) terminated)"
    [ "$stopped_count" -gt 0 ] && summary="$summary; stopped $stopped_count leaked endpoint(s)"
    [ "$kept_count" -gt 0 ] && summary="$summary; kept $kept_count"
    echo "$summary."
}

# T-5120 (010 T-3777): retention for FINISHED worker dirs. cleanup needs consent and also
# signals processes; prune is the narrow, unattended part: it only deletes dirs that are
# provably done, read and old. A dir is removed only when ALL hold:
#   - it is this project's (_worker_in_project; a legacy /tmp dir needs meta.json for that)
#   - exit_code exists, older than the age cut, and _worker_done (review: finalised)
#   - no run.sh of it is in the process table
#   - it has no uncollected result (result.md / result.jsonl without `collected`)
# It never signals a process, stops an endpoint or runs `termlink clean`.
_retention_days() {
    local d
    d=$(fw_config "TERMLINK_DISPATCH_RETENTION_DAYS" 7 2>/dev/null || echo 7)
    if [[ "$d" =~ ^[0-9]+$ ]] && [ "$d" -le 365 ]; then echo "$d"; else echo 7; fi
}

# T-5120 (operator ruling 2026-11-13, option "after 30 days"): only `fw termlink result` marks a
# result collected, and most readers (wait, the review judge) never call it, so "uncollected" is
# the normal state of a read result. An uncollected result goes after this many days instead.
# 0 = never remove an uncollected result.
_uncollected_days() {
    local d
    d=$(fw_config "TERMLINK_DISPATCH_UNCOLLECTED_DAYS" 30 2>/dev/null || echo 30)
    if [[ "$d" =~ ^[0-9]+$ ]] && [ "$d" -le 3650 ]; then echo "$d"; else echo 30; fi
}

cmd_prune() {
    local days="" udays="" dry_run=false quiet=false
    while [ $# -gt 0 ]; do
        case "$1" in
            -h|--help)
                cat <<'USAGE'
Usage: fw termlink prune [--older-than DAYS] [--uncollected-older-than UDAYS] [--dry-run|-n]
                         [--quiet|-q] [--help|-h]

  --quiet, -q   print nothing on success (the hourly background run from dispatch uses it)
  --help, -h    this text

Remove this project's FINISHED dispatch worker dirs whose exit_code is older than DAYS
(default: TERMLINK_DISPATCH_RETENTION_DAYS, 7). A dir whose result was never collected
(`fw termlink result`) waits UDAYS instead (TERMLINK_DISPATCH_UNCOLLECTED_DAYS, 30; 0 = never).
Kept, always: running or unfinalised workers, other projects' dirs, and /tmp dirs with no
meta.json. Signals nothing. Removals are logged to <dispatch root>/retention.jsonl.
`fw termlink dispatch` runs this in the background at most once an hour;
TERMLINK_DISPATCH_RETENTION_DAYS=0 turns that off.
USAGE
                return 0 ;;
            --older-than) days="${2:-}"; shift ;;
            --uncollected-older-than) udays="${2:-}"; shift ;;
            -n|--dry-run) dry_run=true ;;
            -q|--quiet) quiet=true ;;
            *) echo "fw termlink prune: unknown option '$1' (try --help)" >&2; return 2 ;;
        esac
        shift
    done
    [ -n "$days" ] || days=$(_retention_days)
    if ! [[ "$days" =~ ^[0-9]+$ ]] || [ "$days" -lt 1 ]; then
        echo "fw termlink prune: --older-than needs a whole number of days, at least 1" >&2
        return 2
    fi
    [ -n "$udays" ] || udays=$(_uncollected_days)
    if ! [[ "$udays" =~ ^[0-9]+$ ]]; then
        echo "fw termlink prune: --uncollected-older-than needs a whole number of days (0 = never)" >&2
        return 2
    fi
    [ "$udays" -eq 0 ] || [ "$udays" -ge "$days" ] || udays="$days"   # never sooner than collected ones

    local real_project ref uref="" procs
    real_project=$(readlink -f "${PROJECT_ROOT:-$(pwd)}" 2>/dev/null || echo "${PROJECT_ROOT:-$(pwd)}")
    # One reference file per cut, so the age test is the builtin -ot (no fork per dir).
    ref=$(mktemp "${TMPDIR:-/tmp}/fw-prune-ref.XXXXXX") || return 1
    touch -d "@$(( $(date +%s) - days * 86400 ))" "$ref"
    if [ "$udays" -gt 0 ]; then
        uref=$(mktemp "${TMPDIR:-/tmp}/fw-prune-uref.XXXXXX") || { rm -f "$ref"; return 1; }
        touch -d "@$(( $(date +%s) - udays * 86400 ))" "$uref"
    fi
    procs=$(ps -eo args= 2>/dev/null || true)

    # Speed (measured 59 s over 7,453 foreign dirs in the shared /tmp root): one grep finds the
    # foreign-root dirs whose meta.json names this project; every other foreign-root dir is
    # skipped without a fork. Candidates still go through the exact _worker_in_project.
    local -A maybe_ours=()
    local r m
    for r in "${DISPATCH_ROOTS[@]}"; do
        [ "$r" = "$DISPATCH_DIR" ] && continue
        [ -d "$r" ] || continue
        while IFS= read -r m; do
            [ -n "$m" ] && maybe_ours["${m%/meta.json}"]=1
        done < <(find "$r" -mindepth 2 -maxdepth 2 -name meta.json -exec grep -lF \
                    -e "\"project\": \"$real_project\"" -e "\"project\": \"${PROJECT_ROOT:-$(pwd)}\"" {} + 2>/dev/null)
    done

    local -a removed=() removed_unc=()
    local young=0 running=0 uncollected=0 other=0 unfinished=0 w n
    local _wds; mapfile -t _wds < <(_all_wdirs)
    for w in ${_wds[@]+"${_wds[@]}"}; do
        w="${w%/}"; n="${w##*/}"
        if [ "${w%/*}" != "$DISPATCH_DIR" ] && [ -z "${maybe_ours[$w]+x}" ]; then
            other=$((other + 1)); continue
        fi
        if ! _worker_in_project "$w" "$real_project"; then other=$((other + 1)); continue; fi
        if [ ! -f "$w/exit_code" ]; then unfinished=$((unfinished + 1)); continue; fi
        if ! [ "$w/exit_code" -ot "$ref" ]; then young=$((young + 1)); continue; fi
        case "$procs" in *"$w/run.sh"*) running=$((running + 1)); continue ;; esac
        if ! _worker_done "$w"; then unfinished=$((unfinished + 1)); continue; fi
        if [ ! -f "$w/collected" ] && { [ -s "$w/result.md" ] || [ -s "$w/result.jsonl" ]; }; then
            if [ -z "$uref" ] || ! [ "$w/exit_code" -ot "$uref" ]; then
                uncollected=$((uncollected + 1)); continue
            fi
            if [ "$dry_run" = true ] || rm -rf -- "$w"; then removed_unc+=("$n"); fi
            continue
        fi
        if [ "$dry_run" = true ]; then
            removed+=("$n")
        elif rm -rf -- "$w"; then
            removed+=("$n")
        fi
    done
    rm -f "$ref" ${uref:+"$uref"}

    local verb="Removed"; [ "$dry_run" = true ] && verb="Would remove"
    local ulabel="never"; [ "$udays" -gt 0 ] && ulabel="${udays}d"
    [ "$quiet" = true ] || {
        local x; for x in ${removed[@]+"${removed[@]}"}; do echo "  $x"; done
        for x in ${removed_unc[@]+"${removed_unc[@]}"}; do echo "  $x (uncollected)"; done
        echo "$verb ${#removed[@]} finished worker dir(s) older than ${days}d and ${#removed_unc[@]} with an uncollected result older than $ulabel; kept: $young younger, $uncollected uncollected, $unfinished unfinished, $running running; $other other project(s)' dir(s) not touched."
    }
    if [ "$dry_run" != true ] && [ $(( ${#removed[@]} + ${#removed_unc[@]} )) -gt 0 ]; then
        mkdir -p "$DISPATCH_DIR" 2>/dev/null || true
        # argv: days udays young uncollected unfinished running other n_removed removed... removed_unc...
        python3 -c 'import json,sys,datetime
a=sys.argv; k=int(a[8]); rest=a[9:]
print(json.dumps({"ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
  "older_than_days": int(a[1]), "uncollected_older_than_days": int(a[2]),
  "removed": rest[:k], "removed_uncollected": rest[k:],
  "kept": {"younger": int(a[3]), "uncollected": int(a[4]), "unfinished": int(a[5]), "running": int(a[6])},
  "other_projects": int(a[7])}))' "$days" "$udays" "$young" "$uncollected" "$unfinished" "$running" "$other" \
            "${#removed[@]}" ${removed[@]+"${removed[@]}"} ${removed_unc[@]+"${removed_unc[@]}"} \
            >> "$DISPATCH_DIR/retention.jsonl" 2>/dev/null || true
    fi
    return 0
}

# T-5120: called by cmd_dispatch. At most once an hour (stamp in the dispatch root), detached,
# all output dropped; whatever happens here, the dispatch carries on.
_retention_kick() {
    local days stamp
    days=$(_retention_days)
    [ "$days" -gt 0 ] 2>/dev/null || return 0
    mkdir -p "$DISPATCH_DIR" 2>/dev/null || return 0
    stamp="$DISPATCH_DIR/.retention-stamp"
    if [ -f "$stamp" ] && [ -n "$(find "$stamp" -mmin -60 2>/dev/null)" ]; then
        return 0
    fi
    touch "$stamp" 2>/dev/null || return 0
    ( cmd_prune --older-than "$days" --quiet </dev/null >/dev/null 2>&1 & ) 2>/dev/null || true
    return 0
}

# T-3580 round 3: the worker kinds `dispatch --worker-kind` accepts, printed by
# `fw termlink worker-kinds` so a caller (fw reviewer judge) learns what can actually be
# dispatched instead of hardcoding it. Must match the case statement in cmd_dispatch
# (pinned by tests/unit/t3580_round3_test.py).
# T-3582: codex (openai), opencode (zai), antigravity (google) and vibe (mistral, T-5370) are HARNESS kinds — review-only,
# run read-only in a `git archive` export of the reviewed revision, launched by the binary and
# model policy/review-backends.yaml commits, their printed verdict recorded by the runtime
# (lib/verdict_ledger.py HARNESS_KINDS, record-for-worker). See docs/harnesses.md.
DISPATCH_WORKER_KINDS="claude ollama-loop codex opencode antigravity vibe"

# T-3580 round 7 (Claude F2): the ONLY caller --env keys a REVIEW dispatch accepts — deny by
# default. Round 8 (Claude N7): none. A reviewer needs nothing from its caller's environment:
# its git identity, sidecar id, focus scope and revision are all set by the dispatcher.
# Mirrors REVIEW_ENV_ALLOW in lib/verdict_ledger.py (pinned equal by t3580_round7/8 tests).
REVIEW_ENV_ALLOW=""

# T-5951 (T-3287 D1): every dispatched worker signs with its OWN key, one per dispatch, never the
# project key or the host key. It lives in the worker's dispatch dir and is named after the worker:
# <wdir>/<name>$WORKER_KEY_SUFFIX. That dir is git-ignored, inside the project, unique to the run
# and removed with it. lib/sidecar/identity.py recognises the suffix (WORKER_KEY_SUFFIX, pinned
# equal by t5951 bats) to drop a worker key that leaked into a process of the project.
WORKER_KEY_SUFFIX=".worker-identity.key"

# _mint_worker_identity <key-file> — create the worker's keypair and print its fingerprint; prints
# nothing when termlink cannot say (termlink then creates the key itself on first use).
_mint_worker_identity() {
    # shellcheck source=/dev/null
    ( umask 077; source "$FRAMEWORK_ROOT/lib/rail-identity.sh" >/dev/null 2>&1 \
        && rail_identity_fingerprint "$1" < /dev/null 2>/dev/null ) || true
}

# _record_worker_identity <name> <task> <task-type> <fingerprint> — one line per dispatch in
# <dispatch root>/identities.jsonl, which outlives the worker dir (prune removes dirs only), so a
# ledger row naming the dispatch id can be joined to the key that signed. Best-effort.
_record_worker_identity() {
    mkdir -p "$DISPATCH_DIR" 2>/dev/null || true
    python3 -c 'import json,sys,datetime
print(json.dumps({"ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
  "dispatch_id": sys.argv[1], "task": sys.argv[2], "task_type": sys.argv[3],
  "identity_fingerprint": sys.argv[4] or None}))' "$1" "$2" "$3" "$4" \
        >> "$DISPATCH_DIR/identities.jsonl" 2>/dev/null \
        || echo "  WARNING: worker identity of '$1' not recorded in $DISPATCH_DIR/identities.jsonl" >&2
}

# T-3580 round 5: the VENDOR each worker kind runs comes from ONE mapping — `worker_kind` +
# `vendor` in policy/review-backends.yaml, read through lib/verdict_ledger.py kind-vendors. The
# ledger derives every review dispatch's vendor from the same mapping; this is only a printer.
_worker_vendor() {
    local k="${1:-claude}"
    python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" kind-vendors 2>/dev/null \
        | awk -v k="$k" '$1 == k { print $2; exit }'
}

cmd_worker_kinds() {
    local k
    if [ "${1:-}" = "--vendors" ]; then
        for k in $DISPATCH_WORKER_KINDS; do printf '%s %s\n' "$k" "$(_worker_vendor "$k")"; done
        return 0
    fi
    printf '%s\n' $DISPATCH_WORKER_KINDS
}

# T-3580 round 4: a review dispatch is finished only when the runtime has FINALISED it (signed its
# completion, or recorded that it could not), not when exit_code appears — run.sh writes
# exit_code first and signs after. Non-review dispatches carry no finalise_required marker.
# Round 5: `finalised` is VERIFIED, not trusted — the worker can write into its wdir too. It must
# read `signed:<sig>` with <sig> the sig in completion.json, or `unsigned:<reason>`; and run.sh
# (the worker's parent) must no longer be running, so a worker that writes it early is ignored.
_worker_done() {
    local w="${1%/}" f sig
    [ -f "$w/exit_code" ] || return 1
    [ -f "$w/finalise_required" ] || return 0
    [ -f "$w/finalised" ] || return 1
    f=$(head -1 "$w/finalised" 2>/dev/null)
    case "$f" in
        signed:?*)
            sig="${f#signed:}"
            python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get("sig") == sys.argv[2] else 1)' \
                "$w/completion.json" "$sig" 2>/dev/null || return 1 ;;
        unsigned:?*) ;;
        *) return 1 ;;
    esac
    ! _runtime_alive "$w"
}

# T-4152: the id of the ONE registered session named exactly <name>, from a `termlink list
# --json` snapshot; empty when none, when the name is ambiguous, or when it is a non-worker
# session (claude-master-*, fleet-*) whatever its directory says.
_dispatch_session_id() {
    local json="$1" name="$2"
    [ -n "$json" ] && [ -n "$name" ] || return 0
    case "$name" in claude-master-*|fleet-*) return 0 ;; esac
    printf '%s' "$json" | python3 -c '
import json, sys
try:
    s = json.load(sys.stdin).get("sessions") or []
except ValueError:
    sys.exit(0)
m = [x.get("id") for x in s if isinstance(x, dict) and x.get("display_name") == sys.argv[1] and x.get("id")]
if len(m) == 1:
    print(m[0])
' "$name" 2>/dev/null || true
}

# True while a `run.sh` for this worker directory is still running.
_runtime_alive() {
    command -v pgrep >/dev/null 2>&1 || return 1
    pgrep -f -- "${1%/}/run.sh" >/dev/null 2>&1
}

# T-4561: a dispatch into an existing worker dir must not inherit the previous run's
# state. Re-dispatching w4523 rewrote meta.json/prompt.md/run.sh but left exit_code,
# finished_at and close_state, so watchers saw the live worker as already finished.
# Refuse while the previous run is live, unfinalised, or holds an uncollected result;
# otherwise move every top-level file of it into prev-<timestamp>/.
_clear_reused_wdir() {
    local wdir="$1" name="$2" f prev moved=0
    [ -d "$wdir" ] || return 0
    if _runtime_alive "$wdir"; then
        die "dispatch '$name': the previous run's run.sh in $wdir is still running. Wait for it (fw termlink wait $name) or pick another --name."
    fi
    if [ ! -f "$wdir/exit_code" ]; then
        if { termlink list 2>/dev/null || true; } | grep -qw -- "$name"; then
            die "dispatch '$name': a worker of that name is still running ($wdir has no exit_code). Wait for it (fw termlink wait $name) or pick another --name."
        fi
    elif ! _worker_done "$wdir"; then
        die "dispatch '$name': the previous review run in $wdir exited but is not finalised yet. Wait for it (fw termlink wait $name) or pick another --name."
    fi
    if [ ! -f "$wdir/collected" ] && { [ -s "$wdir/result.md" ] || [ -s "$wdir/result.jsonl" ]; }; then
        die "dispatch '$name': $wdir holds an uncollected result from the previous run. Collect it first: fw termlink result $name (or pick another --name)."
    fi
    prev="$wdir/prev-$(date -u +%Y%m%dT%H%M%SZ)-$$"
    for f in "$wdir"/* "$wdir"/.[!.]*; do
        [ -e "$f" ] || [ -L "$f" ] || continue
        case "$(basename "$f")" in prev-*) continue ;; esac
        [ "$moved" -eq 1 ] || { mkdir -p "$prev" || die "dispatch '$name': cannot create $prev"; moved=1; }
        mv -- "$f" "$prev/" || die "dispatch '$name': cannot move $f aside into $prev"
    done
    [ "$moved" -eq 0 ] || echo "Previous run of '$name' moved aside: $prev" >&2
}

# T-4730: every option the cmd_dispatch parser accepts. Pinned against the parser by
# tests/unit/t4730_termlink_subcommand_help.bats — a new flag needs a line here.
_dispatch_usage() {
    cat <<'USAGE'
Usage: fw termlink dispatch --task T-XXX --name N (--prompt P | --prompt-file F) [options]

Spawn a worker (claude -p by default) in its own TermLink session.
  --task T-XXX              task the worker runs under
  --name N                  worker/session name
  --prompt P                prompt text
  --prompt-file F           read the prompt from file F
  --project DIR             project the worker runs in (default: this project)
  --timeout S               kill watchdog in seconds (default TERMLINK_WORKER_TIMEOUT)
  --model M                 model for the worker
  --task-type TYPE          workflow type (default: the task's workflow_type)
  --worker-kind KIND        worker implementation (see: fw termlink worker-kinds)
  --env KEY=VAL             export KEY=VAL into the worker (repeatable)
  --tools LIST              restrict the tool catalogue (claude -p --tools)
  --allowed-tools LIST      pre-approve tools for the non-interactive worker
  --permission-mode MODE    claude -p permission mode (e.g. acceptEdits)
  --mcp-config PATH         MCP server config for the worker
  --strict-mcp-config       refuse MCP servers outside --mcp-config
  --review-revision SHA     review dispatch: the commit under review
  --review-run ID           review dispatch: the signed review run
  --review-seat SEAT        review dispatch: the seat in that run
  -h, --help                this text

Example:
  fw termlink dispatch --task T-042 --name worker-1 --prompt 'Analyze auth module'
USAGE
}

# T-5820: on WSL, PATH usually carries the Windows npm install under /mnt/<drive>/. That claude
# sees the repo as \\wsl.localhost\... and git refuses it ("dubious ownership"), so a seat that
# runs it never gives a verdict. Assigned here, never read from the environment: a test
# overrides it after sourcing, a dispatch caller cannot.
_WIN_MOUNT_RE='^/mnt/[a-z]/'

# True when the path itself, or the file it resolves to, is on a Windows mount.
_on_windows_mount() {
    [[ "$1" =~ $_WIN_MOUNT_RE ]] || [[ "$(readlink -f "$1" 2>/dev/null || true)" =~ $_WIN_MOUNT_RE ]]
}

# Print the claude a review worker runs: the first one on PATH that is not on a Windows mount,
# then ~/.local/bin/claude. Prints nothing when there is no claude at all (the caller's own
# "cannot resolve" refusal covers that); dies when every candidate is a Windows one.
_resolve_claude_bin() {
    local cand rejected=""
    while IFS= read -r cand; do
        [ -n "$cand" ] && [ -x "$cand" ] || continue
        if _on_windows_mount "$cand"; then
            [ -n "$rejected" ] || rejected="$cand"
            continue
        fi
        printf '%s\n' "$cand"
        return 0
    done < <(type -ap claude 2>/dev/null || true; [ -z "${HOME:-}" ] || printf '%s\n' "$HOME/.local/bin/claude")
    [ -z "$rejected" ] || die "review dispatch: the only claude found is the Windows install $rejected, which cannot work in this repo (git 'dubious ownership'). Install the Linux claude inside WSL (it goes to ~/.local/bin/claude), or put the Linux one on PATH, then dispatch again."
}

cmd_dispatch() {
    local task="" name="" prompt="" prompt_file="" project_dir="" timeout="$TERMLINK_WORKER_TIMEOUT" model="" task_type="" tools="" worker_kind="" permission_mode="" mcp_config="" strict_mcp="" allowed_tools="" review_revision="" review_run="" review_seat=""
    # T-1700: workflow `env:` plumb-through. Repeatable --env KEY=VAL pairs are
    # injected into the spawned worker's shell so `claude -p` honors per-workflow
    # overrides like ANTHROPIC_BASE_URL=http://localhost:4000 (litellm proxy)
    # without requiring caller to set them in parent env first.
    # T-1703: --tools plumbs the workflow `allowed_tools:` field through to
    # claude -p's --tools flag, restricting the catalogue presented to the model.
    local -a envs=()

    while [[ $# -gt 0 ]]; do
        case "$1" in
            --task) task="$2"; shift 2 ;;
            --name) name="$2"; shift 2 ;;
            --prompt) prompt="$2"; shift 2 ;;
            --prompt-file) prompt_file="$2"; shift 2 ;;
            --project) project_dir="$2"; shift 2 ;;
            --timeout) timeout="$2"; shift 2 ;;
            --model) model="$2"; shift 2 ;;
            --task-type) task_type="$2"; shift 2 ;;
            --review-revision)
                # T-3580 round 3: the commit a review worker is asked to review, captured by
                # the caller BEFORE dispatch. Registered with the dispatch; the verdict ledger
                # binds every verdict to it instead of HEAD at record time.
                review_revision="$2"; shift 2 ;;
            --review-run|--review-seat)
                # T-3580 round 6: the signed review run (and seat in it) this dispatch is
                # authorised under. Registered WITH the dispatch, before the worker launches;
                # the ledger reads the rung the run authorised, never one the worker types.
                [ "$1" = "--review-run" ] && review_run="$2" || review_seat="$2"; shift 2 ;;
            --env)
                # Validate KEY=VALUE shape early; KEY must match [A-Z_][A-Z0-9_]*
                if [[ ! "$2" =~ ^[A-Z_][A-Z0-9_]*= ]]; then
                    die "--env expects KEY=VALUE with KEY matching [A-Z_][A-Z0-9_]* (got: $2)"
                fi
                case "${2%%=*}" in
                    TERMLINK_IDENTITY_FILE|TERMLINK_AGENT_ID|TERMLINK_IDENTITY_DIR)
                        die "--env ${2%%=*} refused: every dispatched worker signs with its own TermLink key, set by the dispatcher (T-5951)" ;;
                esac
                envs+=("$2"); shift 2 ;;
            --tools)
                # T-1703: comma-separated tool list passed to claude -p --tools.
                # No validation here — claude -p validates against its built-in set.
                tools="$2"; shift 2 ;;
            --worker-kind)
                # T-1706: select worker implementation. Default empty → claude -p.
                # `ollama-loop` → tools/ollama-tool-loop.py (curated litellm direct).
                worker_kind="$2"; shift 2 ;;
            --permission-mode)
                # T-2282: permission-mode passthrough to claude -p. Default empty
                # → claude -p uses its own default (interactive trust dialog).
                # Non-interactive workers needing MCP servers should pass
                # `acceptEdits` so the workspace trust dialog auto-resolves and
                # MCP server tools surface in the deferred catalogue. Without
                # this, .mcp.json-wired servers stay "status":"pending" and the
                # worker can't call mcp__*__* verbs (OBS-058 + OBS-059, 2026-06-09).
                # No validation here — claude -p validates the mode string.
                permission_mode="$2"; shift 2 ;;
            --mcp-config)
                # T-2284: --mcp-config passthrough to claude -p. Default empty
                # → claude -p uses parent's permissions.allow for MCP trust,
                # which leaves servers in "status":"pending" when the parent
                # has no per-server entry (OBS-060 + OBS-061, 2026-06-09).
                # Pass an explicit .mcp.json path so the worker brings up its
                # own MCP servers regardless of parent's trust state. Pairs
                # naturally with --strict-mcp-config to refuse anything outside
                # the supplied config.
                # No validation here — claude -p validates the file at startup.
                mcp_config="$2"; shift 2 ;;
            --strict-mcp-config)
                # T-2284: refuse MCP servers not in --mcp-config. Boolean flag,
                # no value. Composes with --mcp-config above; passing strict
                # without --mcp-config still surfaces as "--strict-mcp-config"
                # to claude -p (which will use its default config lookup).
                strict_mcp=1; shift ;;
            --allowed-tools)
                # T-2288 (substrate quintet, 5th onion layer): pre-approve tools
                # for non-interactive workers. Even with --mcp-config + --strict-mcp-config
                # + --permission-mode acceptEdits (substrate quartet), claude -p
                # still emits per-tool trust prompts on first invocation of each
                # MCP tool. Non-interactive workers (claude -p) cannot answer
                # the prompt and stall. Pass a comma-or-space-separated list
                # (e.g. "mcp__fw__work_on mcp__fw__task_update Read Write Bash")
                # to pre-grant trust for exactly those tools. Origin: arc010-hma-demo-004
                # (2026-06-09T13:43Z) — substrate-quartet active, worker invoked
                # mcp__fw__work_on twice, got "Claude requested permissions"
                # response both times, gave up at turn 8.
                # No validation here — claude -p validates the tool names.
                allowed_tools="$2"; shift 2 ;;
            -h|--help) _dispatch_usage; return 0 ;;
            *) die "Unknown option: $1 (try --help)" ;;
        esac
    done
    ensure_termlink

    case "$worker_kind" in
        ""|claude|ollama-loop|codex|opencode|antigravity|vibe) : ;;
        *) die "Unknown --worker-kind: $worker_kind (allowed: $DISPATCH_WORKER_KINDS)" ;;
    esac

    [ -z "$name" ] && die "Missing --name"
    if [ "$task_type" = "review" ]; then
        # T-3580 round 7: a review worker's program and model are not the caller's to choose.
        local _kv _k
        for _kv in "${envs[@]}"; do
            _k="${_kv%%=*}"
            case " $REVIEW_ENV_ALLOW " in
                *" $_k "*) : ;;
                *) die "--env $_k refused for a review dispatch: a review worker takes no environment from its caller. Its git identity, sidecar id, focus scope and reviewed revision are set by the dispatcher; a key that chooses its program, model or endpoint is never accepted. Drop --env for review dispatches (fw reviewer judge passes none)." ;;
            esac
        done
        # Round 8 (Claude N2): nor are its tools, permission mode or MCP servers — an MCP config
        # runs a program of the caller's choosing inside the reviewer. None is taken from the
        # caller; a kind that ever needs one gets it from committed config, not a flag.
        [ -n "$mcp_config" ] && die "--mcp-config refused for a review dispatch: a review worker runs no MCP server its caller chooses"
        [ -n "$strict_mcp" ] && die "--strict-mcp-config refused for a review dispatch: a review worker takes no MCP flags from its caller"
        [ -n "$allowed_tools" ] && die "--allowed-tools refused for a review dispatch: a review worker's tool trust is not its caller's to grant"
        [ -n "$tools" ] && die "--tools refused for a review dispatch: a review worker's tool catalogue is not its caller's to choose"
        [ -n "$permission_mode" ] && die "--permission-mode refused for a review dispatch: a review worker's permission mode is not its caller's to choose"
    fi
    # T-3581: a review dispatch id is registered once and must not be guessable (task+role).
    [ "$task_type" = "review" ] && name="${name}-$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"
    [ -z "$task" ] && die "Missing --task — TermLink workers require a task reference for governance (T-652, T-630)"
    [ -z "$prompt" ] && [ -z "$prompt_file" ] && die "Missing --prompt or --prompt-file"

    if [ -n "$prompt_file" ]; then
        [ -f "$prompt_file" ] || die "Prompt file not found: $prompt_file"
        prompt=$(cat "$prompt_file")
    fi
    # T-3720: an empty prompt still launches a worker — the sidecar preamble alone reaches
    # the model, with no task in it. Refuse before anything is spawned.
    if [ -z "${prompt//[[:space:]]/}" ]; then
        die "Dispatch refused: prompt is empty${prompt_file:+ (--prompt-file $prompt_file)}. Nothing was spawned — check that the prompt was written before dispatching."
    fi

    # T-1643/W1: auto-derive task_type from focus.yaml when omitted.
    if [ -z "$task_type" ]; then
        task_type=$(_derive_task_type "$task")
    fi
    # T-3582: a harness kind is a review worker only — run.sh has no build/test path for it.
    case "$worker_kind" in
        codex|opencode|antigravity|vibe)
            [ "$task_type" = "review" ] || die "--worker-kind $worker_kind runs only as a review dispatch (--task-type review); got task type '${task_type:-none}'" ;;
    esac

    # T-1643/W3 + T-1664 + T-1669: resolve model.
    # Pre-T-1669: env-var lookup only.
    # T-1669: route_cache.best_model_for(task_type) consulted FIRST, env-var as fallback.
    # Returns "<model>|<fallback_used>|<source>".
    local _resolved resolution_source
    if [ "$task_type" = "review" ]; then
        # T-3580 round 8 (Claude N2): a review worker's model is the one the backend registry,
        # as committed at the reviewed revision, pins for its kind ('' = the worker's default).
        # Never the route cache, DISPATCH_MODEL_* config or a caller --model; the ledger signs
        # it into the registration and start checks run.sh was given exactly it.
        [ -n "$review_revision" ] || review_revision=$(git -C "${project_dir:-$(pwd)}" rev-parse -q --verify HEAD 2>/dev/null || true)
        # T-3773: a backend bound to another estate is refused before anything is pinned.
        local _estate_err
        _estate_err=$(PROJECT_ROOT="${project_dir:-$(pwd)}" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" python3 \
            "$FRAMEWORK_ROOT/lib/review_cost.py" estate-check --kind "${worker_kind:-claude}" 2>&1 >/dev/null) \
            || die "review dispatch refused: ${_estate_err#ERROR: }"
        local _pinned
        _pinned=$(PROJECT_ROOT="${project_dir:-$(pwd)}" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" \
            kind-model --kind "${worker_kind:-claude}" --revision "$review_revision") \
            || die "review dispatch: no valid committed policy/review-backends.yaml to pin the worker model"
        if [ -n "$model" ] && [ "$model" != "$_pinned" ]; then
            die "--model refused for a review dispatch: the ${worker_kind:-claude} review worker runs '${_pinned:-its default model}' (policy/review-backends.yaml, committed); a caller cannot choose another"
        fi
        model="$_pinned"; fallback_used="false"; resolution_source="review-registry"
    else
        _resolved=$(_resolve_dispatch_model_and_fallback "$model" "$task_type")
        IFS='|' read -r model fallback_used resolution_source <<< "$_resolved"
    fi
    # T-3709: the model choice is visible at dispatch, not only in meta.json.
    echo "Model: ${model:-worker default} (source: ${resolution_source:-none}, task type: ${task_type:-none})" >&2
    # JSON-safe: empty resolution → null (not the string "null"); non-empty model → quoted string.
    local model_used_json
    if [ -n "$model" ]; then
        model_used_json="\"$model\""
    else
        model_used_json="null"
    fi
    local fallback_used_json
    case "$fallback_used" in
        true|false) fallback_used_json="$fallback_used" ;;
        *)          fallback_used_json="null" ;;
    esac

    project_dir="${project_dir:-$(pwd)}"
    _enforce_worker_cap "$project_dir" "$name"
    _retention_kick   # T-5120: background, at most hourly, never fails the dispatch
    # T-4675: the worker dir lives under the project. Exception: a harness review seat runs as
    # another user, who must read its export and cannot traverse the root-owned project, so it
    # keeps the /tmp root (scratch for a run the ledger re-verifies, not a result store).
    local wdir="$DISPATCH_DIR/$name" prev_wdir
    case "$worker_kind" in
        codex|opencode|antigravity|vibe)
            [ "${#DISPATCH_ROOTS[@]}" -gt 1 ] && wdir="$LEGACY_DISPATCH_DIR/$name" ;;
    esac
    prev_wdir=$(_wdir_of "$name")
    # T-4683: _wdir_of falls back to the default root for a name no root holds, so only an
    # existing dir of that name elsewhere is a shadow; a first harness-seat dispatch is not.
    if [ "$prev_wdir" != "$wdir" ] && [ -d "$prev_wdir" ]; then
        _clear_reused_wdir "$prev_wdir" "$name"
        # A /tmp seat dir would be shadowed by the project dir of the same name in every lookup.
        [ "$wdir" = "$DISPATCH_DIR/$name" ] || \
            die "dispatch '$name': $prev_wdir already holds a run of that name and would shadow the new one. Pick another --name."
    fi
    _clear_reused_wdir "$wdir" "$name"
    mkdir -p "$wdir"

    # T-5951: this run's own signing key. A reused name gets a new one (the old run's files were
    # just moved aside): the identity is the instance's, not the role's (T-3287 D1).
    local identity_file="$wdir/$name$WORKER_KEY_SUFFIX" identity_fp identity_fp_json="null"
    identity_fp=$(_mint_worker_identity "$identity_file")
    if [[ "$identity_fp" =~ ^[0-9a-f]+$ ]]; then
        identity_fp_json="\"$identity_fp\""
    else
        identity_fp=""
        echo "  WARNING: cannot read the worker's TermLink fingerprint — recorded as unknown; the worker still gets its own key" >&2
    fi

    # T-3580 round 7: a review worker runs the binary resolved HERE, by absolute path (run.sh
    # never looks it up on PATH), and the caller's brief is kept verbatim in brief.md so the
    # ledger can check it is the one the review run registered for the seat.
    local worker_bin=""
    if [ "$task_type" = "review" ]; then
        if [ "${worker_kind:-claude}" = "ollama-loop" ]; then
            local _cand
            for _cand in "$FRAMEWORK_ROOT/tools/ollama-tool-loop.py" "$project_dir/tools/ollama-tool-loop.py"; do
                [ -x "$_cand" ] && { worker_bin="$_cand"; break; }
            done
        elif [ "${worker_kind:-claude}" != "claude" ]; then
            # T-3582: a harness kind's binary is the one the registry commits at the reviewed
            # revision — never PATH, never the caller. The ledger re-checks it at registration.
            worker_bin=$(PROJECT_ROOT="$project_dir" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" \
                kind-binary --kind "$worker_kind" --revision "$review_revision") \
                || die "review dispatch: no valid committed policy/review-backends.yaml to pin the $worker_kind binary"
            [ -n "$worker_bin" ] || die "review dispatch: policy/review-backends.yaml (committed at ${review_revision:0:9}) pins no binary for worker kind $worker_kind"
        else
            worker_bin=$(_resolve_claude_bin) || exit 1   # T-5820: never a Windows-mount claude
        fi
        [ -n "$worker_bin" ] && worker_bin=$(readlink -f "$worker_bin" 2>/dev/null || true)
        case "$worker_bin" in
            /*) [ -x "$worker_bin" ] || die "review dispatch: worker binary $worker_bin is not executable" ;;
            *) die "review dispatch: cannot resolve the ${worker_kind:-claude} worker binary to an absolute path" ;;
        esac
        printf '%s\n' "$worker_bin" > "$wdir/worker_bin"
        printf '%s\n' "$prompt" > "$wdir/brief.md"
    fi

    # T-3407 / arc-011 slice 5: every dispatched worker is addressable by its
    # --name and is told, once, how a peer consult reaches it. (Workers are NOT
    # launched --bare: run.sh passes no such flag, so CLAUDE.md, project hooks and
    # settings do load — round 8 corrected the old "--bare" claim here.) Kept
    # short: an empty inbox costs the worker one command.
    # T-3580 round 8 (Claude N1): NOT for a review dispatch. The stanza told every reviewer to
    # read and obey its inbox, which is a channel the task's producer can write to; a review
    # worker's prompt is exactly the ledger's fixed review preamble plus the brief, and the
    # ledger checks that equality at registration and at start.
    if [ "$task_type" != "review" ]; then
    local _consult_stanza="[PEER CONSULTS — arc-011 sidecar, T-3407]
You are addressable as agent id '$name'. Other agents may send you a consult
while you work. At each yield point (before a Write/Edit, and before you
finish), run:  fw sidecar inbox
If it prints a consult, answer it with:
  fw sidecar send --to <from> --conversation <conversation_id> --body '<answer>'
then continue your task. An empty inbox costs nothing; do not poll in a loop.
(Plain inbox drains only your own consults; dm rails are left unread unless this
project has its own identity. To look without consuming: fw sidecar inbox --peek)"
    prompt="$_consult_stanza

$prompt"
    fi

    # Save prompt, task tag, and metadata (from tl-dispatch.sh pattern)
    if [ "$task_type" = "review" ]; then
        python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" review-prompt --brief-file "$wdir/brief.md" \
            > "$wdir/prompt.md" || die "review dispatch: cannot build the review prompt"
    else
        echo "$prompt" > "$wdir/prompt.md"
    fi
    [ -n "$task" ] && echo "$task" > "$wdir/task"

    # T-1700: workflow env: plumb-through. Write env.sh sourced by run.sh.
    # Keys validated at parse time (KEY=VAL with KEY ∈ [A-Z_][A-Z0-9_]*).
    # Values are written verbatim with shell-quoted form so spaces/specials survive.
    : > "$wdir/env.sh"
    # T-2917: default worker git identity, written FIRST so any caller-supplied
    # --env GIT_AUTHOR_*/--env GIT_COMMITTER_* (e.g. forwarded by a resolver
    # dispatch — TermLinkWorker._build_dispatch_argv turns envelope["env"]
    # into --env pairs) overrides it: env.sh is sourced top-to-bottom, later
    # `export` wins. `$name` (required, unique per dispatch) stands in for a
    # dispatch_id here — this call path has no dispatches.jsonl row to join
    # against; the TermLink worker dir at /tmp/tl-dispatch/$name is the join
    # target instead. Mechanism is fixed "termlink-dispatch": this is the
    # direct-dispatch path (CLAUDE.md §Sub-Agent Dispatch Protocol), distinct
    # from a resolver-loop worker (which arrives with mechanism already set
    # via --env and overrides these lines).
    fw_worker_git_identity_env "termlink-dispatch" "$name" >> "$wdir/env.sh"
    # T-3407: the worker's sidecar identity IS its dispatch name, so
    # `fw sidecar send --to $name` lands in this worker's inbox with no
    # second naming scheme. Written before caller --env pairs so an explicit
    # --env FW_SIDECAR_AGENT_ID=... still wins (later export overrides).
    printf 'export FW_SIDECAR_AGENT_ID=%q\n' "$name" >> "$wdir/env.sh"
    # T-3959 (1409): marks EVERY dispatched worker, whatever its task type, so
    # session-start side effects meant for an operator's session (a Watchtower)
    # are not repeated per worker. FW_REVIEW_WORKER below stays the narrower,
    # review-only marker.
    printf 'export FW_DISPATCHED_WORKER=%q\n' "1" >> "$wdir/env.sh"
    # T-3580 round 3: a review worker is told which revision it reviews (the one registered).
    if [ "$task_type" = "review" ]; then
        [ -n "$review_revision" ] || review_revision=$(git -C "$project_dir" rev-parse -q --verify HEAD 2>/dev/null || true)
        printf 'export FW_REVIEW_REVISION=%q\n' "$review_revision" >> "$wdir/env.sh"
        # Round 8 (N1): marks a review worker, so the sidecar-inbox prompt hook stays silent in it.
        printf 'export FW_REVIEW_WORKER=%q\n' "1" >> "$wdir/env.sh"
        # T-4844: opencode's plan agent refuses every path outside the export (headless `ask` =
        # reject), SEAT_TMP ($wdir/tmp, its TMPDIR) included. One allowance, that path only; the
        # ledger refuses any other value of this key.
        if [ "$worker_kind" = "opencode" ]; then
            printf 'export OPENCODE_CONFIG_CONTENT=%q\n' \
                "$(python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" opencode-seat-config --seat-tmp "$wdir/tmp")" >> "$wdir/env.sh"
        fi
    fi

    # T-3038 (OBS-291): give every dispatched worker its own focus file.
    #
    # Without this the worker's first `fw work-on` overwrites the SHARED
    # .context/working/focus.yaml — task and focus_session both — and the parent
    # session is then blocked by check-active-task.sh on every Write and every
    # Bash, read-only commands included. The parent gets locked out of its own
    # unrelated work by a worker it spawned, and re-asserting focus only holds
    # until the next worker calls work-on.
    #
    # Written BEFORE the caller's --env pairs so an explicit --env
    # FW_SESSION_SCOPED_FOCUS=0 can still opt a worker back onto the shared file
    # (same later-wins ordering the git identity block above relies on). The key
    # is $name, which dispatch already requires to be unique per worker.
    printf 'export FW_SESSION_SCOPED_FOCUS=%q\n' "1" >> "$wdir/env.sh"
    printf 'export FW_FOCUS_SESSION_KEY=%q\n' "$name" >> "$wdir/env.sh"

    # T-3422: seed that scoped file NOW, with the worker's own --task. Without
    # this the gate's read-side fallback (T-3038) hands the worker whatever task
    # the SHARED focus.yaml happens to hold until its first `fw work-on` —
    # observed as a different, unrelated, real task in four consecutive
    # SEQ-T3411 rounds (Δ8). Same resolver as the reader (lib/paths.sh), same
    # env the worker will run under, never overwrites an existing file.
    if ! declare -F fw_focus_seed >/dev/null 2>&1; then
        # shellcheck source=/dev/null
        source "$FRAMEWORK_ROOT/lib/paths.sh" 2>/dev/null || true
    fi
    if declare -F fw_focus_seed >/dev/null 2>&1; then
        local _seeded
        _seeded=$(FW_SESSION_SCOPED_FOCUS=1 FW_FOCUS_SESSION_KEY="$name" \
                  fw_focus_seed "$project_dir" "$task") && \
            echo "  Focus seeded: $(basename "$_seeded") -> $task"
    fi

    local env_keys_json="[]"
    if [ "${#envs[@]}" -gt 0 ]; then
        local _key_list=""
        for kv in "${envs[@]}"; do
            local k="${kv%%=*}"
            local v="${kv#*=}"
            # printf %q produces a shell-safe single-token; export honors it.
            printf 'export %s=%q\n' "$k" "$v" >> "$wdir/env.sh"
            _key_list+="\"$k\","
        done
        env_keys_json="[${_key_list%,}]"
    fi

    # T-3580 round 8 (codex 1): a REVIEW worker's environment is data, not shell. The env.sh
    # built above (our own %q output) is turned into env.json — later assignments win, as they
    # did when sourced — and removed. The ledger signs env.json's hash at registration, refuses
    # a review wdir holding an env.sh (T-4835: PYTHONDONTWRITEBYTECODE=1 is added for every seat so
    # Python it runs does not write .pyc into the export and trip the T-3986 fingerprint), and run.sh loads the pairs through `verdict_ledger.py
    # review-env` and exports each one literally: no value is ever evaluated by a shell.
    if [ "$task_type" = "review" ]; then
        local -a _env_keys=()
        mapfile -t _env_keys < <(sed -n 's/^export \([A-Z_][A-Z0-9_]*\)=.*/\1/p' "$wdir/env.sh" | awk '!seen[$0]++')
        env -i PATH="$PATH" bash -c 'set -e; . "$1"; shift; for k in "$@"; do printf "%s=%s\0" "$k" "${!k}"; done' \
            _ "$wdir/env.sh" "${_env_keys[@]}" \
            | python3 -c 'import json,sys; d=dict(r.split("=",1) for r in sys.stdin.read().split("\0") if r); d["PYTHONDONTWRITEBYTECODE"]="1"; json.dump(d, open(sys.argv[1],"w"), sort_keys=True)' "$wdir/env.json" \
            || die "review dispatch: cannot write the worker environment as data"
        rm -f "$wdir/env.sh"
    fi

    # T-1706: worker_kind selection. Empty/claude → claude -p. ollama-loop →
    # tools/ollama-tool-loop.py (curated litellm /v1/messages direct).
    # File presence is the routing signal in run.sh (heredoc'd, no var interp).
    if [ -n "$worker_kind" ] && [ "$worker_kind" != "claude" ]; then
        printf '%s\n' "$worker_kind" > "$wdir/worker_kind.txt"
    fi
    local worker_kind_json="null"
    [ -n "$worker_kind" ] && worker_kind_json="\"$worker_kind\""

    # T-1703: workflow allowed_tools plumb-through. Write tools.txt read by run.sh
    # to construct --tools flag. Empty when no --tools passed (claude -p default).
    local tools_json="null"
    if [ -n "$tools" ]; then
        printf '%s\n' "$tools" > "$wdir/tools.txt"
        # Convert "Read,Bash,Grep" → ["Read","Bash","Grep"] for meta.json
        tools_json="[$(printf '%s' "$tools" | awk -F, '{for(i=1;i<=NF;i++){gsub(/^[ \t]+|[ \t]+$/,"",$i); printf "%s\"%s\"",(i>1?",":""),$i}}')]"
    fi

    # T-2282: --permission-mode plumb-through. Write permission_mode.txt read by
    # run.sh to construct --permission-mode flag. Empty when no flag passed
    # (claude -p uses its default; for non-interactive workers this leaves MCP
    # servers stuck "status":"pending" — see OBS-058/OBS-059).
    local permission_mode_json="null"
    if [ -n "$permission_mode" ]; then
        printf '%s\n' "$permission_mode" > "$wdir/permission_mode.txt"
        permission_mode_json="\"$permission_mode\""
    fi

    # T-2284: --mcp-config + --strict-mcp-config plumb-through. Write
    # mcp_config.txt (path string) and strict_mcp (sentinel file, presence ==
    # true) read by run.sh to construct MCP_CONFIG_FLAG + STRICT_MCP_FLAG.
    # Empty when no flag passed → claude -p uses parent's .mcp.json + parent's
    # permissions.allow, which leaves MCP servers pending for workers whose
    # parent has no per-server trust entry (OBS-060/OBS-061).
    local mcp_config_json="null"
    if [ -n "$mcp_config" ]; then
        printf '%s\n' "$mcp_config" > "$wdir/mcp_config.txt"
        # Escape quotes in path for JSON safety (paths rarely contain quotes,
        # but be defensive — same convention as model_used_json above).
        mcp_config_json="\"${mcp_config//\"/\\\"}\""
    fi
    local strict_mcp_json="false"
    if [ -n "$strict_mcp" ]; then
        : > "$wdir/strict_mcp"   # sentinel file — presence == enabled
        strict_mcp_json="true"
    fi
    # T-2288: --allowed-tools plumb-through. Write allowed_tools.txt read by
    # run.sh to construct --allowed-tools flag. Empty when no flag passed
    # (claude -p uses parent's permissions.allow for per-tool trust — which
    # for non-interactive workers means trust prompts that cannot be answered).
    local allowed_tools_json="null"
    if [ -n "$allowed_tools" ]; then
        printf '%s\n' "$allowed_tools" > "$wdir/allowed_tools.txt"
        allowed_tools_json="\"${allowed_tools//\"/\\\"}\""
    fi

    # T-5201 (T-5190 S2): the subscription this dispatch runs on, from the operator's registry
    # (policy/subscriptions.yaml) for this worker kind on this host. A registry id, "unassigned"
    # or "unknown" — never anything else, and never a reason to refuse the dispatch.
    local subscription="" _sub_err=""
    if [ -f "$FRAMEWORK_ROOT/lib/subscriptions.py" ]; then
        subscription=$(PROJECT_ROOT="$project_dir" python3 "$FRAMEWORK_ROOT/lib/subscriptions.py" \
            record-id "${worker_kind:-claude}" 2>"$wdir/subscription.err") || subscription=""
        _sub_err=$(head -1 "$wdir/subscription.err" 2>/dev/null)
        rm -f "$wdir/subscription.err"
    fi
    if [ "$subscription" != "unassigned" ] && ! [[ "$subscription" =~ ^[a-z0-9][a-z0-9-]{0,47}$ ]]; then
        subscription="unknown"
    fi
    if [ "$subscription" = "unknown" ]; then
        echo "${_sub_err:-WARNING: subscription registry unreadable — recorded as \"unknown\"}" >&2
    fi

    # T-1643/W4 + T-1664: meta.json includes task_type, model_used, fallback_used.
    # T-1700: env_keys lists the env var names injected (values not stored — possible secrets).
    # model_used / fallback_used now populated at dispatch time when resolution succeeds;
    # remain null when no model resolves (DISPATCH_MODEL_DEFAULT unset and no per-type pin).
    cat > "$wdir/meta.json" <<METAEOF
{
  "name": "$name",
  "project": "$project_dir",
  "timeout": $timeout,
  "task": "${task:-}",
  "task_type": "${task_type:-}",
  "model": "${model:-}",
  "model_used": $model_used_json,
  "fallback_used": $fallback_used_json,
  "resolution_source": "${resolution_source:-none}",
  "env_keys": $env_keys_json,
  "tools_restricted": $tools_json,
  "permission_mode": $permission_mode_json,
  "mcp_config": $mcp_config_json,
  "strict_mcp": $strict_mcp_json,
  "allowed_tools": $allowed_tools_json,
  "subscription": "$subscription",
  "identity_fingerprint": $identity_fp_json,
  "started": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "status": "running"
}
METAEOF
    _record_worker_identity "$name" "$task" "$task_type" "$identity_fp"
    # T-5202 (T-5190 S3): run.sh starts from an env allow-list, so the machine quota ledger's
    # path (FW_QUOTA_LEDGER > XDG_STATE_HOME > ~/.local/state) is resolved HERE, in the caller's
    # environment, and handed to the runtime as a file. Best-effort: no file means no row.
    if [ -f "$FRAMEWORK_ROOT/lib/quota_ledger.py" ]; then
        python3 "$FRAMEWORK_ROOT/lib/quota_ledger.py" path > "$wdir/quota_ledger.path" 2>/dev/null \
            || rm -f "$wdir/quota_ledger.path"
    fi

    # T-3581: a review dispatch is registered (HMAC-signed) so a verdict row can prove
    # which dispatch produced it. `$name` is the dispatch id. Only task-type review is
    # registered: the verdict ledger refuses any row whose dispatch is not in this registry.
    if [ "$task_type" = "review" ] && [ -n "$task" ] && [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ]; then
        local _issuer_session
        _issuer_session=$(sed -n 's/^session_id:[[:space:]]*//p' "$project_dir/.context/working/session.yaml" 2>/dev/null | head -1)
        PROJECT_ROOT="$project_dir" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" register-dispatch \
            --dispatch-id "$name" --task "$task" --task-type review \
            --revision "$review_revision" --wdir "$wdir" \
            --worker-kind "${worker_kind:-claude}" --ttl "$((timeout + 600))" \
            --run-id "$review_run" --seat "$review_seat" --worker-bin "$worker_bin" --model "$model" \
            --issuer-session "${_issuer_session:-}" --issuer-identity "${GIT_AUTHOR_NAME:-$(git -C "$project_dir" config user.name 2>/dev/null)}" \
            >/dev/null || echo "  WARNING: review dispatch not registered — its verdicts will not count" >&2
        : > "$wdir/finalise_required"
    fi

    # Worker script runs inside the spawned terminal
    # Adapted from tl-dispatch.sh — battle-tested with 3 parallel workers
    cat > "$wdir/run.sh" <<'RUNEOF'
#!/bin/bash
# T-4647 (SEV-1 T-4635): start over from an ALLOW-LIST. The session shell carries the tmux
# server's global env — another project's CONTEXT_DIR/TASKS_DIR/FW_* when a polluted spawn
# started that server. Same list as lib/spawn-env.sh (t4647 bats pins them equal); this runtime
# is self-contained, so it is copied, not sourced. Project paths are set below from PROJECT_DIR.
if [ -z "${_FW_RUNTIME_ENV_CLEAN:-}" ]; then
    FW_SPAWN_ENV_ALLOW='^(HOME|USER|LOGNAME|SHELL|LANG|LANGUAGE|LC_[A-Z_]+|TERM|COLORTERM|TZ|TMPDIR|TMUX|TMUX_PANE|TMUX_TMPDIR|TERMLINK_RUNTIME_DIR|TERMLINK_RUNTIME_DIR_FALLBACK|TERMLINK_BIN|XDG_[A-Z_]+|DBUS_SESSION_BUS_ADDRESS|SSH_AUTH_SOCK|ANTHROPIC_[A-Z0-9_]+|CLAUDE_CONFIG_DIR|CLAUDE_CODE_OAUTH_TOKEN|http_proxy|https_proxy|no_proxy|HTTP_PROXY|HTTPS_PROXY|NO_PROXY|SSL_CERT_FILE|SSL_CERT_DIR|NODE_EXTRA_CA_CERTS)$'
    _KEEP=()
    while IFS= read -r _K; do
        [[ "$_K" =~ $FW_SPAWN_ENV_ALLOW ]] && _KEEP+=("$_K=${!_K}")
    done < <(compgen -e)
    # T-4666: PATH by construction (lib/spawn-env.sh fw_spawn_path), never the session's — a
    # foreign .agentic-framework/bin first made the worker run another project's fw. The
    # framework bin is the one the worker's own project resolves to (as FRAMEWORK_ROOT below);
    # a review's pinned worker binary adds its dir (codex is `#!/usr/bin/env node`).
    _FWB="$2/bin"
    if [ ! -f "$2/FRAMEWORK.md" ]; then
        if [ -d "$2/.agentic-framework" ]; then _FWB="$2/.agentic-framework/bin"; else _FWB="${7%/*}"; fi
    fi
    _DIRS=("$_FWB")
    for _K in claude termlink node "$(cat "$3/worker_bin" 2>/dev/null)"; do
        _K=$(command -v "$_K" 2>/dev/null) || continue
        # T-4775: same rule as fw_spawn_path — an npm claude yields to the native ~/.local/bin one.
        case "$_K" in */claude)
            case "$(readlink -f "$_K" 2>/dev/null)" in */node_modules/@anthropic-ai/claude-code/*)
                [ -n "${HOME:-}" ] && [ -x "$HOME/.local/bin/claude" ] && _DIRS+=("$HOME/.local/bin") ;;
            esac ;;
        esac
        case "$_K" in /*) _DIRS+=("${_K%/*}") ;; esac
    done
    [ -n "${HOME:-}" ] && _DIRS+=("$HOME/.local/bin" "$HOME/.cargo/bin")
    _DIRS+=(/usr/local/sbin /usr/local/bin /usr/sbin /usr/bin /sbin /bin)
    _P=""; _SEEN=":"
    for _K in "${_DIRS[@]}"; do
        case "$_K" in */.agentic-framework/bin) [ "$_K" = "$_FWB" ] || continue ;; esac
        [ -d "$_K" ] || continue
        case "$_SEEN" in *":$_K:"*) continue ;; esac
        _SEEN="$_SEEN$_K:"; _P="${_P:+$_P:}$_K"
    done
    exec env -i "${_KEEP[@]}" PATH="$_P" _FW_RUNTIME_ENV_CLEAN=1 "$BASH" "$0" "$@"
fi
unset _FW_RUNTIME_ENV_CLEAN
WORKER_NAME="$1"; PROJECT_DIR="$2"; WDIR="$3"; TIMEOUT="$4"; MODEL="$5"
TASK_TYPE="$6"; FW_BIN="$7"
cd "$PROJECT_DIR" || { echo "FATAL: cd $PROJECT_DIR failed" >> "$WDIR/stderr.log"; exit 1; }

# --- T-4776 watchdog (start)
# Kill watchdog for the worker process: TERM at TIMEOUT, then KILL after WATCHDOG_KILL_GRACE
# seconds if it is still alive. TERM alone left a claude blocked in a dialog running 28 h
# past its timeout, and `wait` with it, so exit_code was never written. Run it backgrounded:
#   ( _fw_watchdog "$PID" ) &
WATCHDOG_KILL_GRACE="${WATCHDOG_KILL_GRACE:-10}"
_fw_watchdog() {
    local pid="$1" i=0 c
    sleep "$TIMEOUT"
    # T-5008 review: record the timeout BEFORE signalling. A worker that exits at once on TERM
    # let run.sh read "no timed_out marker" first and close the run as an ordinary exit.
    kill -0 "$pid" 2>/dev/null || return 0
    : > "$WDIR/timed_out"
    echo "TIMEOUT" >> "$WDIR/stderr.log"
    # T-5008: a namespaced seat's recorded PID is `unshare`, which ignores TERM; pass the TERM to
    # its own direct child (by PID, never by pattern). The KILL below ends unshare, and
    # --kill-child then ends the whole namespace.
    if [ "${#SEAT_PIDNS[@]}" -gt 0 ]; then
        for c in $(cat "/proc/$pid/task/$pid/children" 2>/dev/null); do kill "$c" 2>/dev/null; done
    fi
    kill "$pid" 2>/dev/null || return 0
    while [ "$i" -lt "$WATCHDOG_KILL_GRACE" ]; do
        sleep 1; i=$((i + 1))
        kill -0 "$pid" 2>/dev/null || return 0
    done
    kill -KILL "$pid" 2>/dev/null && \
        echo "TIMEOUT: pid $pid still alive ${WATCHDOG_KILL_GRACE}s after SIGTERM — sent SIGKILL" >> "$WDIR/stderr.log"
    return 0
}
# --- T-4776 watchdog (end)

# --- T-5008 seat PID namespace (start)
# A harness seat runs as this user on this host, so `pkill -f …` inside it reached a live service
# with the same command line (ring20-dashboard, 2026-11-01). Each seat gets its own PID namespace:
# it sees and can signal only its own processes. Probed once per dispatch; where the host refuses
# it, the seat launches as before and the run log and meta.json say so. FW_SEAT_PIDNS=off|on
# forces either path (tests).
# T-5579: review seats read text outside contributors wrote, and every seat with a shell runs as
# this user. A seat gets no GitHub credential it can reach through gh or git: token variables
# removed, an empty GitHub CLI config dir, git's credential helpers reset to none (a config entry
# with an empty value clears the list, and environment config is read last), no credential or
# ssh-agent prompt. _fw_seat_github_probe runs lib/seat_github_credential.py in exactly that
# environment before the launch; any exit but 0 (a credential still answers, or the probe could
# not decide) means the seat is NOT launched and stderr.log says why.
_fw_seat_github_scrub() {
    unset GH_TOKEN GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN GIT_ASKPASS SSH_ASKPASS \
          SSH_AUTH_SOCK GIT_CONFIG_PARAMETERS
    # builtin test first: in a seat subshell this runs just before `exec unshare`, and a fork here
    # widens the window _fw_seat_pidns_record polls in (the probe has already made the dir).
    [ -d "$WDIR/gh-none" ] || { mkdir -p "$WDIR/gh-none" && chmod 700 "$WDIR/gh-none"; } 2>/dev/null
    export GH_CONFIG_DIR="$WDIR/gh-none" GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never
    export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0=
}
_fw_seat_github_probe() {   # $1 worker kind, $2 the directory the seat runs in
    local out rc
    out=$( _fw_seat_github_scrub; cd "$2" 2>/dev/null || exit 2
           python3 "$FRAMEWORK_ROOT/lib/seat_github_credential.py" probe --kind "$1" \
               --wdir "$WDIR" --project "$PROJECT_DIR" --cwd "$2" --dispatch-id "${WORKER_NAME:-}" 2>&1 ); rc=$?
    [ "$rc" -eq 0 ] && return 0
    echo "FATAL: the $1 review seat is not launched — GitHub credential check failed (T-5579): ${out:-probe exited $rc}" >> "$WDIR/stderr.log"
    return 1
}

SEAT_PIDNS=()
_fw_seat_pidns() {
    local why="" cmd=(unshare --pid --fork --mount-proc --kill-child)
    case "${FW_SEAT_PIDNS:-}" in
        off) why="FW_SEAT_PIDNS=off" ;;
        on) : ;;
        *)
            if ! command -v unshare >/dev/null 2>&1; then
                why="unshare not found"
            elif ! why=$("${cmd[@]}" true 2>&1 < /dev/null); then
                why=$(printf '%s' "${why:-unshare exited non-zero}" | head -1)
            else
                why=""
            fi ;;
    esac
    # T-5008 review: only DECIDE here; what is recorded is what actually started
    # (_fw_seat_pidns_record, after the launch).
    SEAT_PIDNS_WHY="$why"
    [ -z "$why" ] && SEAT_PIDNS=("${cmd[@]}")
    return 0
}

# T-5008 review: record the seat's process isolation from the LAUNCHED process. The launch is
# `( … exec unshare … ) &`, so $! is a subshell that becomes `unshare` once exec runs; wait
# briefly for that. A launch that never became unshare is recorded as not isolated.
_fw_seat_pidns_record() {
    local pid="$1" rec comm="" n=0
    if [ "${#SEAT_PIDNS[@]}" -gt 0 ]; then
        while [ "$n" -lt 30 ]; do
            comm=$(cat "/proc/$pid/comm" 2>/dev/null || true)
            [ "$comm" = "unshare" ] && break
            [ -z "$comm" ] && break      # already gone: the exit code tells the rest
            sleep 0.1; n=$((n + 1))
        done
        if [ "$comm" = "unshare" ]; then
            rec="own PID namespace"
            echo "seat process isolation: own PID namespace (T-5008)" >> "$WDIR/stderr.log"
        else
            rec="not available: the launch did not start under unshare (${comm:-process gone})"
            echo "seat process isolation not available: the launch did not start under unshare (${comm:-process gone})" >> "$WDIR/stderr.log"
        fi
    else
        rec="not available: ${SEAT_PIDNS_WHY:-not probed}"
        echo "seat process isolation not available: ${SEAT_PIDNS_WHY:-not probed}" >> "$WDIR/stderr.log"
    fi
    if command -v jq >/dev/null 2>&1 && [ -f "$WDIR/meta.json" ]; then
        jq --arg r "$rec" '.seat_pid_isolation = $r' "$WDIR/meta.json" > "$WDIR/meta.json.tmp" 2>/dev/null \
            && mv "$WDIR/meta.json.tmp" "$WDIR/meta.json" \
            || rm -f "$WDIR/meta.json.tmp"
    fi
    return 0
}
# --- T-5008 seat PID namespace (end)

# --- T-4843 worker binary record (start)
# Name the binary that actually runs and its version, for EVERY worker kind: one stderr.log line
# and the meta.json keys worker_bin / worker_version (T-4775 did claude only; a stale codex was
# invisible after the fact). $2 overrides the version (a script run by an interpreter). --version
# goes to a file, not a pipe, so a child it leaves holding stdout cannot outlast the 20 s bound;
# a failure or timeout is recorded, and this never fails the launch.
_fw_record_worker_bin() {
    local bin ver="${2:-}" out="$WDIR/worker_version.txt" rc=0
    bin=$(command -v "$1" 2>/dev/null || echo "$1")
    if [ -z "$ver" ]; then
        timeout -k 2 20 "$bin" --version > "$out" 2>&1 < /dev/null || rc=$?
        ver=$(head -1 "$out" 2>/dev/null)
        if [ "$rc" -eq 124 ] || [ "$rc" -eq 137 ]; then
            ver="version unknown: --version timed out after 20s"
        elif [ "$rc" -ne 0 ]; then
            ver="version unknown: --version exited $rc${ver:+: $ver}"
        elif [ -z "$ver" ]; then
            ver="version unknown: --version printed nothing"
        fi
    fi
    echo "worker binary: $bin ($ver)" >> "$WDIR/stderr.log"
    if command -v jq >/dev/null 2>&1 && [ -f "$WDIR/meta.json" ]; then
        jq --arg b "$bin" --arg v "$ver" '.worker_bin = $b | .worker_version = $v' \
           "$WDIR/meta.json" > "$WDIR/meta.json.tmp" 2>/dev/null \
            && mv "$WDIR/meta.json.tmp" "$WDIR/meta.json" \
            || rm -f "$WDIR/meta.json.tmp"
    fi
    return 0
}
# --- T-4843 worker binary record (end)

# T-3580 round 6: the completion secret is ISSUED to this runtime by its authenticated start
# (below), never written to disk by registration. Deliberately NOT exported; it reaches
# `complete` only on stdin, after the worker has exited.
COMPLETION_SECRET=""

# T-3580 round 7: a review worker is launched by the ABSOLUTE path the dispatcher resolved and
# registered (worker_bin), never looked up on PATH; `start` refuses if it changed.
WORKER_BIN="claude"
if [ "$TASK_TYPE" = "review" ]; then
    WORKER_BIN=$(cat "$WDIR/worker_bin" 2>/dev/null)
    case "$WORKER_BIN" in /*) : ;; *) WORKER_BIN="" ;; esac
fi

# T-792: Export PROJECT_ROOT so hooks skip git resolution and use the correct project
export PROJECT_ROOT="$PROJECT_DIR"
# T-2285 (OBS-062): discriminate framework-self vs consumer before redirecting
# FRAMEWORK_ROOT to .agentic-framework/. The .agentic-framework/ directory
# exists in BOTH cases — consumers have it as the vendored framework source,
# and the framework REPO itself has it as a self-vendored mirror (verified
# by `fw vendor self`). Redirecting FRAMEWORK_ROOT to the mirror in the
# framework repo breaks subsystems that read source-only assets like
# policy/capability-overlay/tool-set.yaml — the mirror doesn't carry policy/.
# Use FRAMEWORK.md at PROJECT_DIR's root as the discriminator: only the
# framework REPO has it; consumers don't.
if [ -f "$PROJECT_DIR/FRAMEWORK.md" ]; then
    # Framework repo: PROJECT_ROOT == FRAMEWORK_ROOT (source is at root).
    export FRAMEWORK_ROOT="$PROJECT_DIR"
elif [ -d "$PROJECT_DIR/.agentic-framework" ]; then
    # Consumer with vendored framework: redirect to .agentic-framework/.
    export FRAMEWORK_ROOT="$PROJECT_DIR/.agentic-framework"
else
    # Bare project with no framework wiring: FRAMEWORK_ROOT==PROJECT_ROOT.
    export FRAMEWORK_ROOT="$PROJECT_DIR"
fi

# T-3580 round 5: evidence that THIS runtime started for the dispatch — a signed start record,
# written before the worker runs and within the registration's start window. Round 6: the start
# also ISSUES the completion secret (printed once, to this command substitution only), and the
# ledger authenticates the caller itself: its parent must be this very run.sh, byte-identical to
# the runtime termlink.sh writes. A dispatch that never ran has no start and so no secret.
if [ "$TASK_TYPE" = "review" ] && [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ]; then
    COMPLETION_SECRET=$(env -u FW_SIDECAR_AGENT_ID PROJECT_ROOT="$PROJECT_DIR" \
        python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" start \
        --dispatch-id "$WORKER_NAME" --wdir "$WDIR" 2>> "$WDIR/stderr.log") \
        || COMPLETION_SECRET=""
fi
# T-3582 (T-3580 R9-1): a review whose start was refused (or never attempted) launches NO worker:
# it could only ever produce verdicts that never count. The reason stays in stderr.log, which
# every write below APPENDS to.
START_REFUSED=""
if [ "$TASK_TYPE" = "review" ] && [ -z "$COMPLETION_SECRET" ]; then
    START_REFUSED=1
    WORKER_BIN=""
    echo "REFUSED: review start not recorded — the worker is NOT launched (reason: $WDIR/stderr.log)"
fi

# T-576: Unset CLAUDECODE to allow nested claude sessions from within Claude Code
unset CLAUDECODE 2>/dev/null || true

# T-1700: Source per-workflow env overrides written by cmd_dispatch (e.g.
# ANTHROPIC_BASE_URL=http://localhost:4000 for litellm/ollama dispatch).
# File contains `export KEY=value` lines, one per --env arg, escaped with %q.
# Empty when no --env passed. Sourced AFTER PROJECT_ROOT/FRAMEWORK_ROOT so those
# can be overridden too if a workflow needs it.
# T-3580 round 8 (codex 1): NOT for a review worker, whose environment is data (env.json),
# verified against its signed registration by `review-env` and exported pair by pair with no
# shell evaluation. A refusal (env changed after registration or start) launches no worker.
if [ "$TASK_TYPE" = "review" ]; then
    _ENV_OK=""
    while IFS= read -r -d '' _KV; do
        if [ "$_KV" = "__FW_ENV_END__" ]; then _ENV_OK=1; break; fi
        case "$_KV" in [A-Z_]*=*) export "$_KV" ;; *) _ENV_OK=""; break ;; esac
    done < <(env -u FW_SIDECAR_AGENT_ID PROJECT_ROOT="$PROJECT_DIR" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" \
                review-env --dispatch-id "$WORKER_NAME" --wdir "$WDIR" 2>> "$WDIR/stderr.log")
    if [ -z "$_ENV_OK" ]; then
        echo "WARNING: review worker environment refused — the worker is not launched"
        WORKER_BIN=""
    fi
else
[ -f "$WDIR/env.sh" ] && . "$WDIR/env.sh"
fi

# T-5951 (T-3287 D1): the worker, and this runtime's own termlink calls, sign with the key
# cmd_dispatch made for this run (suffix: WORKER_KEY_SUFFIX in termlink.sh). Set HERE, after the
# environment is loaded, so nothing loaded can choose another key; for a review worker it is
# derived from the registered name and wdir and needs no entry in the signed env.json. A missing
# file is created by termlink on first use, so this never falls back to the project or host key.
unset TERMLINK_AGENT_ID TERMLINK_IDENTITY_DIR
export TERMLINK_IDENTITY_FILE="$WDIR/$WORKER_NAME.worker-identity.key"

# T-1065: Build model flag if specified
MODEL_FLAG=""
if [ -n "$MODEL" ]; then
    MODEL_FLAG="--model $MODEL"
fi

# T-1703: Build --tools flag if tools.txt was written by cmd_dispatch.
# Empty file / missing file → claude -p uses default catalogue (~100 tools).
# Present → restricts to the comma-separated list (e.g. "Read,Bash,Grep").
TOOLS_FLAG=""
if [ -f "$WDIR/tools.txt" ] && [ -s "$WDIR/tools.txt" ]; then
    TOOLS_FLAG="--tools $(cat "$WDIR/tools.txt")"
fi

# T-2282: Build --permission-mode flag if permission_mode.txt was written by
# cmd_dispatch. Empty/missing → claude -p uses its default (workspace trust
# dialog, which can't fire non-interactively, leaving MCP servers in "pending"
# state). Pass `acceptEdits` for non-interactive MCP-using workers (OBS-058).
PERMISSION_MODE_FLAG=""
if [ -f "$WDIR/permission_mode.txt" ] && [ -s "$WDIR/permission_mode.txt" ]; then
    PERMISSION_MODE_FLAG="--permission-mode $(cat "$WDIR/permission_mode.txt")"
fi

# T-2284: Build --mcp-config flag if mcp_config.txt was written by cmd_dispatch.
# Empty/missing → claude -p inherits parent's .mcp.json + permissions.allow,
# leaving MCP servers pending when the parent has no per-server trust entry
# (OBS-060/OBS-061). Path is read verbatim — caller is responsible for
# correctness (claude -p validates at startup).
MCP_CONFIG_FLAG=""
if [ -f "$WDIR/mcp_config.txt" ] && [ -s "$WDIR/mcp_config.txt" ]; then
    MCP_CONFIG_FLAG="--mcp-config $(cat "$WDIR/mcp_config.txt")"
fi

# T-2284: Build --strict-mcp-config flag if strict_mcp sentinel was written.
# Composes with MCP_CONFIG_FLAG. Boolean — file presence == enabled.
STRICT_MCP_FLAG=""
if [ -f "$WDIR/strict_mcp" ]; then
    STRICT_MCP_FLAG="--strict-mcp-config"
fi

# T-2288: Build --allowed-tools flag if allowed_tools.txt was written by
# cmd_dispatch. Empty/missing → claude -p uses parent's permissions.allow for
# per-tool trust. For non-interactive workers this leaves trust prompts that
# cannot be answered (arc010-hma-demo-004 origin).
ALLOWED_TOOLS_FLAG=""
if [ -f "$WDIR/allowed_tools.txt" ] && [ -s "$WDIR/allowed_tools.txt" ]; then
    ALLOWED_TOOLS_FLAG="--allowed-tools $(cat "$WDIR/allowed_tools.txt")"
fi

# T-3580 round 8 (Claude N2): a review worker takes none of the flags above from its worker
# directory (start already refused if one was there; this closes the window after start), and
# loads only user and project settings: never the untracked .claude/settings.local.json, whose
# env block (ANTHROPIC_BASE_URL, ANTHROPIC_MODEL) and hooks would choose its endpoint, model
# and extra programs. `--setting-sources` is claude's documented flag (claude --help).
# Round 9 (Claude R8-1): the USER source only — the working tree's .claude/settings.json (env,
# hooks, model) is not loaded either — plus `--settings` naming the ledger's pinned copy of
# policy/review-worker-settings.json (cross-session inbound refused; signed at registration,
# re-checked at start and complete), and `--strict-mcp-config` with no --mcp-config: no MCP
# server from .mcp.json or anywhere else. `start` refuses when CLAUDE.md, .claude/ or .mcp.json
# differ from the reviewed revision.
SETTING_SOURCES_FLAG=""
if [ "$TASK_TYPE" = "review" ]; then
    TOOLS_FLAG=""; PERMISSION_MODE_FLAG=""; MCP_CONFIG_FLAG=""; ALLOWED_TOOLS_FLAG=""
    STRICT_MCP_FLAG="--strict-mcp-config"
    SETTING_SOURCES_FLAG="--setting-sources user --settings $WDIR/settings.json"
fi

# T-1706: worker_kind dispatch routing. If worker_kind.txt requests ollama-loop,
# run the thin tool-loop worker (curated litellm direct, ~150 LOC python). The
# python worker writes result.jsonl + result.md + exit_code itself, so we skip
# the claude -p branch entirely.
WORKER_KIND=""
[ -f "$WDIR/worker_kind.txt" ] && WORKER_KIND=$(cat "$WDIR/worker_kind.txt")
# T-3582: harness kinds (lib/verdict_ledger.py HARNESS_KINDS; a test pins the two equal).
HARNESS=""
case "$WORKER_KIND" in codex|opencode|antigravity|vibe) HARNESS=1 ;; esac

if [ "$WORKER_KIND" = "ollama-loop" ]; then
    # Resolve project's ollama-tool-loop.py — prefer FRAMEWORK_ROOT if vendored,
    # else PROJECT_ROOT/tools (framework repo case).
    LOOP_BIN=""
    for cand in "$FRAMEWORK_ROOT/tools/ollama-tool-loop.py" "$PROJECT_DIR/tools/ollama-tool-loop.py"; do
        if [ -x "$cand" ]; then LOOP_BIN="$cand"; break; fi
    done
    [ "$TASK_TYPE" = "review" ] && LOOP_BIN="$WORKER_BIN"
    if [ -z "$LOOP_BIN" ]; then
        echo "FATAL: ollama-tool-loop.py not found or not launched" >> "$WDIR/stderr.log"
        EXIT_CODE=1
        echo 1 > "$WDIR/exit_code"
    else
        # Pass model alias as OLLAMA_LOOP_MODEL when --model was supplied.
        [ -n "$MODEL" ] && export OLLAMA_LOOP_MODEL="$MODEL"
        # T-4843: the loop is a script run by python3 (no --version): record both.
        _fw_record_worker_bin "$LOOP_BIN" "$(python3 --version 2>&1 | head -1); sha256 $(sha256sum "$LOOP_BIN" 2>/dev/null | cut -c1-12)"
        ( python3 "$LOOP_BIN" --wdir "$WDIR" >"$WDIR/stdout.log" 2>>"$WDIR/stderr.log" ) &
        LOOP_PID=$!
        ( _fw_watchdog "$LOOP_PID" ) &
        WATCHDOG_PID=$!
        wait "$LOOP_PID" 2>/dev/null
        EXIT_CODE=$?
        kill "$WATCHDOG_PID" 2>/dev/null || true
        # Worker already wrote exit_code; respect it. If absent, fall back.
        [ ! -f "$WDIR/exit_code" ] && echo "$EXIT_CODE" > "$WDIR/exit_code"
    fi
elif [ -n "$HARNESS" ]; then
    # T-3582: a harness reviewer (codex / opencode / antigravity) runs READ-ONLY in an exact export
    # (T-5585, lib/review_export.py) of the reviewed revision, never in the shared working tree: what it loads (AGENTS.md,
    # project config) IS the reviewed revision, a concurrent session's dirty file cannot reach it,
    # and the antigravity user (who cannot read the root-owned project) can read it. Binary and
    # model are the registered ones; no caller flag or env reaches the command line. It PRINTS
    # its verdicts; result.md is normalised to the final text, and the runtime records them below.
    EXIT_CODE=1
    TREE="$WDIR/tree"
    # T-5585: the export holds exactly the reviewed commit's files (minus .context/), byte for byte.
    # `git archive` applied the reviewed tree's own .gitattributes, so a commit could change or hide
    # what its own reviewers read. lib/review_export.py writes raw blobs from git objects (no
    # attributes, filters or substitution), then checks the export against the commit (paths, blob
    # ids, executable bit, link targets) BEFORE the evidence copy and before the seat starts. A
    # missing module, a refused export or any difference stops the seat: no fallback to git archive.
    _fw_seat_export() {
        local mod="$FRAMEWORK_ROOT/lib/review_export.py" rev="${FW_REVIEW_REVISION:-HEAD}"
        if [ ! -f "$mod" ]; then
            echo "FATAL: $mod missing, so the $WORKER_KIND export cannot be built and checked (T-5585); run fw upgrade" >> "$WDIR/stderr.log"
            return 1
        fi
        if ! python3 "$mod" export "$PROJECT_DIR" "$rev" "$TREE" >> "$WDIR/stderr.log" 2>&1; then
            echo "FATAL: cannot export revision $rev for the $WORKER_KIND worker (T-5585)" >> "$WDIR/stderr.log"
            return 1
        fi
        if ! python3 "$mod" verify "$PROJECT_DIR" "$rev" "$TREE" >> "$WDIR/stderr.log" 2>&1; then
            echo "FATAL: the $WORKER_KIND export does not match revision $rev (T-5585) — the seat was not started" >> "$WDIR/stderr.log"
            return 1
        fi
    }
    if [ "$TASK_TYPE" != "review" ] || [ -z "$WORKER_BIN" ]; then
        echo "FATAL: $WORKER_KIND worker not launched (a harness kind runs only as a started review dispatch)" >> "$WDIR/stderr.log"
    elif ! _fw_seat_github_probe "$WORKER_KIND" "$WDIR"; then
        :   # T-5579: reason already in stderr.log; EXIT_CODE stays 1
    elif ! _fw_seat_export; then
        :   # T-5585: reason already in stderr.log; EXIT_CODE stays 1
    else
        # T-4933: the export has no `.context/`, so the screenshots the brief cites were not
        # there, and opencode refuses reads outside its directory: every render judge ended
        # with no verdict. Copy exactly the cited evidence files in, before the fingerprint.
        # T-5309: for codex, also write attached-images.json (the copied screenshots, sha256, which
        # are attached) in the dispatch dir; every attached one goes on the command line as -i.
        SEAT_MANIFEST_ARGS=()
        [ "$WORKER_KIND" = "codex" ] && SEAT_MANIFEST_ARGS=(--manifest "$WDIR/attached-images.json")
        if [ -f "$FRAMEWORK_ROOT/lib/review_seat_evidence.py" ] && [ -f "$WDIR/brief.md" ]; then
            python3 "$FRAMEWORK_ROOT/lib/review_seat_evidence.py" "$WDIR/brief.md" "$PROJECT_DIR" "$TREE" ${SEAT_MANIFEST_ARGS[@]+"${SEAT_MANIFEST_ARGS[@]}"} >> "$WDIR/stderr.log" 2>&1 \
                || echo "WARN: cited evidence not copied into the export (T-4933)" >> "$WDIR/stderr.log"
        fi
        CODEX_IMAGE_ARGS=()
        if [ "$WORKER_KIND" = "codex" ] && [ -f "$WDIR/attached-images.json" ]; then
            mapfile -d '' CODEX_IMAGE_ARGS < <(python3 "$FRAMEWORK_ROOT/lib/review_seat_evidence.py" --codex-args "$WDIR/attached-images.json" 2>> "$WDIR/stderr.log")
        fi
        # T-5951: everything but the worker's private key (symlinks skipped, as chmod -R does).
        find "$WDIR" ! -type l ! -name '*.worker-identity.key' -exec chmod a+rX {} + 2>/dev/null
        # T-3986 (832 T-1082): a seat whose sandbox could not write a temp file could not run a
        # browser harness, and voted on what it never saw. Every harness seat gets a writable
        # per-run temp dir inside its own run dir (sticky + world-writable for the antigravity
        # user), and the export it reviews is fingerprinted before and checked after the run.
        SEAT_TMP="$WDIR/tmp"
        mkdir -p "$SEAT_TMP" && chmod 1777 "$SEAT_TMP"
        # T-4999 (ring20): the run exports the LIVE PROJECT_ROOT/FRAMEWORK_ROOT for its own steps;
        # a seat inherited them, and an app honouring PROJECT_ROOT wrote the live project's operator
        # state from inside the export. The seat process gets the export instead (called in its subshell).
        _fw_seat_env() { export PROJECT_ROOT="$TREE"; unset FRAMEWORK_ROOT; _fw_seat_github_scrub; }
        _tree_list() { ( cd "$TREE" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum 2>/dev/null ); }
        _tree_fp() { _tree_list | sha256sum | cut -d' ' -f1; }
        # T-4978: keep the per-file list too, so a voided seat names WHAT changed (ring20's opencode
        # seat was voided and the cause could only be guessed). The fingerprint itself is unchanged.
        TREE_LIST_BEFORE="$(_tree_list)"
        TREE_FP_BEFORE="$(printf '%s\n' "$TREE_LIST_BEFORE" | sha256sum | cut -d' ' -f1)"
        PROMPT_TEXT="$(cat "$WDIR/prompt.md")"
        _fw_record_worker_bin "$WORKER_BIN"
        _fw_seat_pidns
        case "$WORKER_KIND" in
            codex)
                # -s workspace-write (T-3986, was read-only): writes reach only the workspace (the
                # disposable export, verified unchanged below) and SEAT_TMP (--add-dir, TMPDIR);
                # exclude_slash_tmp keeps /tmp out, and network stays off (the sandbox default).
                # --ignore-user-config and --ignore-rules: no ~/.codex/config.toml or execpolicy
                # rules (auth still loads); project_doc_max_bytes=0: AGENTS.md is not injected;
                # --ephemeral: no session files. T-5309: CODEX_IMAGE_ARGS (-i <file> per cited
                # screenshot) come right after `exec`, so a later flag ends -i's value list and the
                # prompt is never read as an image.
                ( cd "$TREE" && _fw_seat_env && TMPDIR="$SEAT_TMP" exec ${SEAT_PIDNS[@]+"${SEAT_PIDNS[@]}"} "$WORKER_BIN" exec ${CODEX_IMAGE_ARGS[@]+"${CODEX_IMAGE_ARGS[@]}"} -s workspace-write --add-dir "$SEAT_TMP" -c sandbox_workspace_write.exclude_slash_tmp=true -c sandbox_workspace_write.network_access=false --skip-git-repo-check --ignore-user-config --ignore-rules --ephemeral --color never -c project_doc_max_bytes=0 ${MODEL:+-m "$MODEL"} --json -o "$WDIR/result.md" "$PROMPT_TEXT" < /dev/null > "$WDIR/result.jsonl" 2>> "$WDIR/stderr.log" ) &
                ;;
            opencode)
                # --agent plan: opencode's built-in no-edit agent; --pure: no external plugins;
                # --format json: raw events (no ANSI), normalised to result.md below.
                # OPENCODE_DISABLE_PROJECT_CONFIG=1 (T-4050, ring20 T-2303): the reviewed project's own
                # .opencode/ config and plugins are not loaded; otherwise opencode installs the plugin
                # SDK into the export (+3,650 files) and the seat is voided. Same isolation as codex.
                ( cd "$TREE" && _fw_seat_env && TMPDIR="$SEAT_TMP" OPENCODE_DISABLE_PROJECT_CONFIG=1 exec ${SEAT_PIDNS[@]+"${SEAT_PIDNS[@]}"} "$WORKER_BIN" run ${MODEL:+-m "$MODEL"} --agent plan --pure --format json "$PROMPT_TEXT" < /dev/null > "$WDIR/result.jsonl" 2>> "$WDIR/stderr.log" ) &
                ;;
            vibe)
                # T-5370: Mistral Vibe headless (-p) in the export. --agent plan: vibe's built-in
                # read-only agent (reads auto-approved; anything needing approval is refused
                # headless); --workdir is the export and is NOT --trust'ed, so a .vibe/ config in
                # the reviewed tree is not trusted; --output streaming: JSONL events (sessionId,
                # assistant text), normalised to result.md below. vibe has no --model flag.
                ( cd "$TREE" && _fw_seat_env && TMPDIR="$SEAT_TMP" exec ${SEAT_PIDNS[@]+"${SEAT_PIDNS[@]}"} "$WORKER_BIN" --workdir "$TREE" --agent plan --output streaming -p "$PROMPT_TEXT" < /dev/null > "$WDIR/result.jsonl" 2>> "$WDIR/stderr.log" ) &
                ;;
            antigravity)
                # The operator-approved form (2026-09-30), with the registered absolute binary:
                # sudo's secure_path does not reach ~/.local/bin. sudo drops this environment
                # (env_reset), so T-5177 (operator 2026-11-16, option 1) passes the two settings the
                # other seats get through /usr/bin/env inside sudo: TMPDIR (its scratch space, which
                # the brief tells it to run project code from) and PYTHONDONTWRITEBYTECODE (T-4835).
                # Without them it ran Python in place and its own .pyc files voided the seat.
                # T-5309: --output-format stream-json; result.jsonl is the seat's run record (its
                # read_file steps show which screenshots it opened); result.md is derived below.
                ( cd "$TREE" && _fw_seat_env && exec ${SEAT_PIDNS[@]+"${SEAT_PIDNS[@]}"} /usr/bin/sudo -n -u dimitri-mint-dev -H /usr/bin/env TMPDIR="$SEAT_TMP" PYTHONDONTWRITEBYTECODE=1 "$WORKER_BIN" -p "$PROMPT_TEXT" --mode plan --sandbox --output-format stream-json < /dev/null > "$WDIR/result.jsonl" 2>> "$WDIR/stderr.log" ) &
                ;;
        esac
        HARNESS_PID=$!
        _fw_seat_pidns_record "$HARNESS_PID"   # T-5008 review: record what actually started
        ( _fw_watchdog "$HARNESS_PID" ) &
        WATCHDOG_PID=$!
        wait "$HARNESS_PID" 2>/dev/null
        EXIT_CODE=$?
        kill "$WATCHDOG_PID" 2>/dev/null || true
        # T-3986: the reviewed export must be byte-identical after the run. A seat that changed
        # what it reviewed exits non-zero, so none of its greens can count.
        if [ "$(_tree_fp)" != "$TREE_FP_BEFORE" ]; then
            echo "FATAL: the $WORKER_KIND reviewer modified the export it reviewed (T-3986) — its greens do not count" >> "$WDIR/stderr.log"
            diff <(printf '%s\n' "$TREE_LIST_BEFORE") <(_tree_list) \
                | awk '/^[<>] /{p=substr($0,69); s[p]=s[p] substr($0,1,1)}
                       END{for(p in s){t=(s[p]~/</&&s[p]~/>/)?"modified":(s[p]~/>/?"added":"removed"); print "  export " t ": " p}}' \
                | LC_ALL=C sort | head -20 >> "$WDIR/stderr.log"
            EXIT_CODE=1
        fi
        # Normalise every harness to one result.md: the worker's final text, no ANSI.
        python3 - "$WDIR" "$WORKER_KIND" <<'PYEOF' 2>> "$WDIR/stderr.log" || true
import json, re, sys
from pathlib import Path
w, kind = Path(sys.argv[1]), sys.argv[2]
ansi = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
# T-4978: a harness that failed (codex 'usage limit') said so only inside result.jsonl, so the run
# showed exit 1 and an empty result. Name every error event on stderr (this block's stderr is the log).
_seen = set()
for line in (w / "result.jsonl").read_text(errors="replace").splitlines() if (w / "result.jsonl").is_file() else []:
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    if isinstance(ev, dict) and ev.get("type") in ("error", "turn.failed"):
        err = ev.get("error")
        msg = str(ev.get("message") or (err.get("message") if isinstance(err, dict) else err) or "").strip()
        if msg and msg not in _seen:
            _seen.add(msg)
            print(f"HARNESS ERROR ({kind}): {msg[:400]}", file=sys.stderr)
if kind == "opencode":
    parts = []
    for line in (w / "result.jsonl").read_text(errors="replace").splitlines() if (w / "result.jsonl").is_file() else []:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "text":
            parts.append(str((ev.get("part") or {}).get("text") or ""))
    (w / "result.md").write_text("\n".join(p for p in parts if p).strip() + "\n")
elif kind == "vibe":
    # T-5370: --output streaming, one JSON event per line; the final text is the assistant
    # message events' text parts (role "assistant"), in order.
    parts = []
    for line in (w / "result.jsonl").read_text(errors="replace").splitlines() if (w / "result.jsonl").is_file() else []:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "message" and ev.get("role") == "assistant":
            for c in ev.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text":
                    parts.append(str(c.get("text") or ""))
    (w / "result.md").write_text(ansi.sub("", "\n".join(p for p in parts if p)).strip() + "\n" if any(parts) else "")
elif kind == "antigravity":
    # T-5309: stream-json. The final text is the `result` event's response; without one (a run cut
    # short), the agent_response text deltas. A non-SUCCESS result is named on stderr.
    final, deltas = None, []
    for line in (w / "result.jsonl").read_text(errors="replace").splitlines() if (w / "result.jsonl").is_file() else []:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("event") == "result" and isinstance(ev.get("result"), dict):
            r = ev["result"]
            final = str(r.get("response") or "")
            if str(r.get("status") or "SUCCESS") != "SUCCESS":
                print(f"HARNESS ERROR ({kind}): result status {r.get('status')}", file=sys.stderr)
        su = ev.get("step_update") if ev.get("event") == "step_update" else None
        if isinstance(su, dict) and su.get("step_type") == "agent_response" and su.get("text_delta"):
            deltas.append(str(su["text_delta"]))
    text = final if final is not None else "".join(deltas)
    (w / "result.md").write_text(ansi.sub("", text).strip() + "\n" if text.strip() else "")
elif (w / "result.md").is_file():
    (w / "result.md").write_text(ansi.sub("", (w / "result.md").read_text(errors="replace")))
PYEOF
        [ -f "$WDIR/result.md" ] || : > "$WDIR/result.md"
    fi
    case "$TREE" in "$WDIR"/tree) rm -rf -- "$TREE" ;; esac
    echo "$EXIT_CODE" > "$WDIR/exit_code"
else
    # Background process + kill watchdog (macOS has no `timeout` command)
    # T-1663: stream-json preserves forensic trail when watchdog kills the worker — text format
    # buffers everything until completion, leaving an empty result.md on timeout (T-1643 found
    # this twice consecutively on U-005 dispatches). result.jsonl is the live trail; result.md
    # carries the final assistant text extracted on clean exit (backward-compat with `fw termlink result`).
    if [ -z "$WORKER_BIN" ]; then
        echo "FATAL: review worker binary not resolved to an absolute path" >> "$WDIR/stderr.log"
        CLAUDE_PID=""
    elif [ "$TASK_TYPE" = "review" ] && ! _fw_seat_github_probe claude "$PROJECT_DIR"; then
        CLAUDE_PID=""   # T-5579: reason already in stderr.log
    else
        # T-4775: name the binary that actually runs, and its version — a stale claude on the
        # constructed PATH was invisible after the fact.
        _fw_record_worker_bin "$WORKER_BIN"
        # T-5579: a review worker runs with the GitHub credential scrub the probe just checked.
        [ "$TASK_TYPE" = "review" ] && _fw_seat_github_scrub
        "$WORKER_BIN" -p "$(cat "$WDIR/prompt.md")" $MODEL_FLAG $SETTING_SOURCES_FLAG $TOOLS_FLAG $PERMISSION_MODE_FLAG $MCP_CONFIG_FLAG $STRICT_MCP_FLAG $ALLOWED_TOOLS_FLAG --output-format stream-json --verbose > "$WDIR/result.jsonl" 2>>"$WDIR/stderr.log" &
        CLAUDE_PID=$!
    fi
    if [ -z "$CLAUDE_PID" ]; then
        EXIT_CODE=1
    else
    ( _fw_watchdog "$CLAUDE_PID" ) &
    WATCHDOG_PID=$!
    wait "$CLAUDE_PID" 2>/dev/null
    EXIT_CODE=$?
    kill "$WATCHDOG_PID" 2>/dev/null || true
    fi

    # Extract final assistant text into result.md for backward-compat. On timeout the result event
    # never arrived, result.md stays empty — operators read result.jsonl directly for forensic trail.
    if [ -s "$WDIR/result.jsonl" ] && command -v jq >/dev/null 2>&1; then
        jq -r 'select(.type=="result") | .result // empty' "$WDIR/result.jsonl" > "$WDIR/result.md" 2>/dev/null || : > "$WDIR/result.md"
    else
        : > "$WDIR/result.md"
    fi

    echo "$EXIT_CODE" > "$WDIR/exit_code"
fi
FINISHED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "$FINISHED_AT" > "$WDIR/finished_at"

# T-3580 round 3: a review worker's verdicts count only with a completion the RUNTIME signs
# here, after the worker has exited: its session, exit state, result-stream hash and the exact
# rows it left. The worker cannot write it (`record` never does, and `complete` refuses inside
# the worker's environment, so FW_SIDECAR_AGENT_ID is stripped for this one call).
# Round 4: the secret goes in on stdin, and `finalised` is written after signing succeeds or
# fails, so a review wait never returns between exit_code and the completion.
# T-3582: a harness worker cannot record its own verdict; the runtime records what it printed, on
# its behalf and under its identity, BEFORE signing — so the completion lists those rows.
if [ "$TASK_TYPE" = "review" ] && [ -n "$HARNESS" ] && [ -n "$COMPLETION_SECRET" ] && \
    [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ]; then
    printf '%s' "$COMPLETION_SECRET" | env -u FW_SIDECAR_AGENT_ID PROJECT_ROOT="$PROJECT_DIR" \
        python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" record-for-worker \
        --dispatch-id "$WORKER_NAME" --wdir "$WDIR" --secret-stdin > "$WDIR/recorded.json" 2>> "$WDIR/stderr.log" \
        || echo "WARNING: the $WORKER_KIND worker's verdicts were not all recorded (see $WDIR/recorded.json)"
fi
if [ "$TASK_TYPE" = "review" ]; then
    FINAL="unsigned:completion-refused"
    if [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ] && \
        printf '%s' "$COMPLETION_SECRET" | env -u FW_SIDECAR_AGENT_ID PROJECT_ROOT="$PROJECT_DIR" \
        python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" complete \
        --dispatch-id "$WORKER_NAME" --session "$WORKER_NAME" --wdir "$WDIR" \
        --worker-kind "${WORKER_KIND:-claude}" --secret-stdin \
        --exit-code "$(cat "$WDIR/exit_code")" > "$WDIR/completion.json" 2>> "$WDIR/stderr.log"; then
        # Round 5: `finalised` carries the completion's own sig; `wait` checks it against
        # completion.json, so a value the worker wrote early does not match.
        FINAL="signed:$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sig"])' "$WDIR/completion.json" 2>/dev/null)"
        [ "$FINAL" = "signed:" ] && FINAL="unsigned:no-sig"
    else
        echo "WARNING: review completion not signed — this worker's verdicts will not count"
    fi
    COMPLETION_SECRET=""
    echo "$FINAL" > "$WDIR/finalised"
fi

# Round 4: /tmp/tl-dispatch is not durable (a wdir vanished before its result was collected).
# Keep a copy of the worker's result in the project, where `fw termlink result` also looks.
if [ -s "$WDIR/result.md" ]; then
    mkdir -p "$PROJECT_DIR/.context/dispatch-results" 2>/dev/null \
        && cp "$WDIR/result.md" "$PROJECT_DIR/.context/dispatch-results/$WORKER_NAME.md" 2>/dev/null || true
fi

# T-1681: rewrite meta.json post-exit so `fw termlink dispatch_status` reflects
# reality. Pre-patch behaviour: meta.json was written at spawn with
# status:running and never updated, so dispatch_status reported running forever
# even though exit_code/finished_at/record-outcome had all fired. Best-effort —
# skipped silently when jq is unavailable (same pattern as result.md extraction).
if command -v jq >/dev/null 2>&1 && [ -f "$WDIR/meta.json" ]; then
    NEW_STATUS=$([ "$EXIT_CODE" -eq 0 ] && echo done || echo failed)
    jq --arg s "$NEW_STATUS" --argjson ec "$EXIT_CODE" --arg fa "$FINISHED_AT" \
       '.status = $s | .exit_code = $ec | .ended = $fa' \
       "$WDIR/meta.json" > "$WDIR/meta.json.tmp" 2>/dev/null \
        && mv "$WDIR/meta.json.tmp" "$WDIR/meta.json" \
        || rm -f "$WDIR/meta.json.tmp"
fi
# T-5201 (T-5190 S2): the token counts the result reports (modelUsage, or the flat totals an
# ollama-loop result carries) into meta.json `tokens`. Only reported counts: a missing count
# stays missing, and no result means no `tokens` key at all (unknown is not zero, T-3519).
if command -v jq >/dev/null 2>&1 && [ -f "$WDIR/meta.json" ] && [ -f "$FRAMEWORK_ROOT/lib/dispatch_tokens.py" ]; then
    TOKENS_JSON=$(python3 "$FRAMEWORK_ROOT/lib/dispatch_tokens.py" --stream "$WDIR/result.jsonl" --counts 2>/dev/null || true)
    if [ -n "$TOKENS_JSON" ]; then
        jq --argjson t "$TOKENS_JSON" '.tokens = $t' "$WDIR/meta.json" > "$WDIR/meta.json.tmp" 2>/dev/null \
            && mv "$WDIR/meta.json.tmp" "$WDIR/meta.json" \
            || rm -f "$WDIR/meta.json.tmp"
    fi
fi
# T-5202 (T-5190 S3): one row in the machine-wide quota ledger — ids and reported counts only,
# read from meta.json just written. A failed append warns once and never changes the outcome.
if [ -s "$WDIR/quota_ledger.path" ] && [ -f "$WDIR/meta.json" ] && [ -f "$FRAMEWORK_ROOT/lib/quota_ledger.py" ]; then
    FW_QUOTA_LEDGER="$(head -1 "$WDIR/quota_ledger.path")" python3 "$FRAMEWORK_ROOT/lib/quota_ledger.py" \
        append-dispatch --meta "$WDIR/meta.json" --worker-kind "${WORKER_KIND:-claude}" \
        2>> "$WDIR/stderr.log" || true
fi
# T-5203 (T-5190 S4): a recognised limit message in this worker's stderr.log / result.jsonl
# error events -> at most one `limit` event per kind in the same ledger (kind + reset only;
# nothing else from the output). Best-effort: never changes the outcome.
if [ -s "$WDIR/quota_ledger.path" ] && [ -f "$WDIR/meta.json" ] && [ -f "$FRAMEWORK_ROOT/lib/quota_limits.py" ]; then
    FW_QUOTA_LEDGER="$(head -1 "$WDIR/quota_ledger.path")" python3 "$FRAMEWORK_ROOT/lib/quota_limits.py" \
        append --meta "$WDIR/meta.json" --wdir "$WDIR" --worker-kind "${WORKER_KIND:-claude}" \
        2>> "$WDIR/stderr.log" || true
fi

# --- T-3440 close-state check (start) ---
# A `claude -p` worker has no next turn. If it ended its turn waiting on a
# background job, the close never ran and exit 0 means nothing: the work may be
# done but the task is still open and nobody is left alive to close it (three
# instances on 2026-09-22 — T-3211, T-3431/T-3435, T-3433). Decide here, while
# the task id and the exit code are both in hand.
#   incomplete — exit 0, task file still in .tasks/active/ as started-work
#   closed     — task in .tasks/completed/, or work-completed in active/
#                (partial-complete, waiting on a Human AC — the worker did its part)
#   n/a        — no task dispatched, no task file found, non-zero exit, or any
#                other status (nothing to assert)
#   timeout    — the kill watchdog fired (T-4776: run.sh's timed_out marker)
CLOSE_TASK=""
[ -f "$WDIR/task" ] && CLOSE_TASK=$(cat "$WDIR/task" 2>/dev/null)
CLOSE_STATE="n/a"
if [ -n "$CLOSE_TASK" ] && [ "${EXIT_CODE:-1}" = "0" ]; then
    _cs_found=""
    for _cs_cand in "$PROJECT_DIR/.tasks/completed/$CLOSE_TASK"-*.md \
                    "$PROJECT_DIR/.tasks/completed/$CLOSE_TASK.md"; do
        [ -f "$_cs_cand" ] || continue
        CLOSE_STATE="closed"; _cs_found="$_cs_cand"; break
    done
    if [ -z "$_cs_found" ]; then
        for _cs_cand in "$PROJECT_DIR/.tasks/active/$CLOSE_TASK"-*.md \
                        "$PROJECT_DIR/.tasks/active/$CLOSE_TASK.md"; do
            [ -f "$_cs_cand" ] || continue
            _cs_status=$(grep -m1 '^status:' "$_cs_cand" 2>/dev/null \
                | sed 's/^status:[[:space:]]*//; s/[[:space:]]*$//')
            case "$_cs_status" in
                started-work)   CLOSE_STATE="incomplete" ;;
                work-completed) CLOSE_STATE="closed" ;;
                *)              CLOSE_STATE="n/a" ;;
            esac
            break
        done
    fi
fi
# T-4844: a review seat that exited 0 and left no verdict (the runtime's signed completion says
# seat_state no-verdict) is `no-verdict`, not `incomplete`: a reviewer never closes the task.
if [ "$TASK_TYPE" = "review" ] && [ "${EXIT_CODE:-1}" = "0" ] && \
    [ "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("seat_state",""))' "$WDIR/completion.json" 2>/dev/null)" = "no-verdict" ]; then
    CLOSE_STATE="no-verdict"
    echo "NO-VERDICT: the ${WORKER_KIND:-claude} review seat exited 0 and left no verdict — nothing it judged counts" >> "$WDIR/stderr.log"
fi
[ -f "$WDIR/timed_out" ] && CLOSE_STATE="timeout"
echo "$CLOSE_STATE" > "$WDIR/close_state"
if [ "$CLOSE_STATE" = "no-verdict" ]; then
    echo "WARNING: review seat exited 0 with no verdict (no-verdict)"
fi
if [ "$CLOSE_STATE" = "incomplete" ]; then
    echo "WARNING: worker exited 0 but $CLOSE_TASK is still started-work — close not run"
fi
# T-5068: a watchdog kill used to show only as close_state "timeout"; 1409 read killed
# builders as finished. Say it plainly, with the limit and how to raise it.
if [ "$CLOSE_STATE" = "timeout" ]; then
    echo "WARNING: worker killed by the watchdog after ${TIMEOUT}s — its work may be partial. Raise the limit: --timeout <seconds> on dispatch, or fw config set TERMLINK_WORKER_TIMEOUT <seconds>" | tee -a "$WDIR/stderr.log"
fi
# Same best-effort jq pattern as the meta.json rewrite above.
if command -v jq >/dev/null 2>&1 && [ -f "$WDIR/meta.json" ]; then
    jq --arg cs "$CLOSE_STATE" --arg ct "$CLOSE_TASK" \
       '.close_state = $cs | .close_state_task = $ct' \
       "$WDIR/meta.json" > "$WDIR/meta.json.tmp" 2>/dev/null \
        && mv "$WDIR/meta.json.tmp" "$WDIR/meta.json" \
        || rm -f "$WDIR/meta.json.tmp"
fi
# --- T-3440 close-state check (end) ---

# T-1669 Step 2: record outcome into route_cache so future dispatches can
# learn from it. Best-effort — missing model / task_type / fw skips silently.
# T-3440: --close-state rides along; an incomplete close is not a success.
if [ -n "$MODEL" ] && [ -n "$TASK_TYPE" ] && [ -n "$FW_BIN" ] && [ -x "$FW_BIN" ]; then
    "$FW_BIN" termlink record-outcome \
        --model "$MODEL" --task-type "$TASK_TYPE" --exit-code "$EXIT_CODE" \
        --close-state "$CLOSE_STATE" --task "$CLOSE_TASK" \
        < /dev/null >/dev/null 2>&1 || true
    # T-4152: stdin is /dev/null — run.sh's stdin is the session's PTY, and an fw that stops to
    # read it (37 consumer workers found blocked here in n_tty_read) never lets run.sh exit,
    # so neither the worker nor, after the exec fix, its session ever ends.
fi

termlink event emit "$WORKER_NAME" worker.done \
    -p "{\"exit_code\":$EXIT_CODE,\"result\":\"$WDIR/result.md\"}" 2>/dev/null || true

echo ""
echo "=== Worker $WORKER_NAME finished (exit: $EXIT_CODE) ==="
echo "Result: $WDIR/result.md"
# T-3582 (R9-1): a refused start is a visible, non-zero end — no worker ran.
if [ -n "$START_REFUSED" ]; then
    echo "REFUSED: review start refused — no worker was launched"
    exit 3
fi
exit 0
RUNEOF
    chmod +x "$wdir/run.sh"

    # Spawn terminal session — propagate task_type so the long-lived session
    # carries the task-type:X tag (T-1643/W2).
    cmd_spawn ${task:+--task "$task"} ${task_type:+--task-type "$task_type"} --name "$name" --identity-file "$identity_file" --project "$project_dir"

    # Inject worker script via pty inject (fire-and-forget, NOT interact — claude takes minutes)
    sleep 1
    # T-1669 Step 2: pass task_type + fw binary path so the worker can
    # record outcome into route_cache after it exits.
    local fw_bin="${FRAMEWORK_ROOT:-$(dirname "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")")}/bin/fw"
    [ -x "$fw_bin" ] || fw_bin=""
    # T-4152: `exec` — run.sh REPLACES the session's interactive shell, so the session ends
    # (and TermLink deregisters it) when run.sh exits. Typed without exec, the shell outlived
    # run.sh at its prompt and the endpoint stayed 'ready' forever (106 here, 43 on ring20).
    # Safe for every kind: run.sh writes exit_code — and, for a review, `finalised` — before
    # its last line, and results live in $wdir, never in the session.
    termlink pty inject "$name" "exec bash $wdir/run.sh '$name' '$project_dir' '$wdir' '$timeout' '$model' '$task_type' '$fw_bin'" --enter >/dev/null 2>&1


    echo "Worker spawned: $name (wdir: $wdir)"
}

cmd_wait() {
    local name="" wait_all=false timeout="$TERMLINK_WORKER_TIMEOUT"

    while [[ $# -gt 0 ]]; do
        case "$1" in
            --name) name="$2"; shift 2 ;;
            --all) wait_all=true; shift ;;
            --timeout) timeout="$2"; shift 2 ;;
            -h|--help)
                cat <<'USAGE'
Usage: fw termlink wait (--name N | --all) [--timeout S]

Wait for dispatched workers to finish.
  --name N      wait for worker N
  --all         wait for every running worker
  --timeout S   give up after S seconds (default TERMLINK_WORKER_TIMEOUT)
  -h, --help    this text
USAGE
                return 0 ;;
            *) die "Unknown option: $1 (try --help)" ;;
        esac
    done
    ensure_termlink

    if [ "$wait_all" = true ]; then
        # Wait for all workers (from tl-dispatch.sh)
        [ -n "$(_all_wdirs)" ] || die "No workers dispatched"
        local deadline=$(($(date +%s) + timeout))
        while [ "$(date +%s)" -lt "$deadline" ]; do
            local all_done=true
            local _wds; mapfile -t _wds < <(_all_wdirs)   # T-4675: project root, then legacy /tmp
            for wdir in ${_wds[@]+"${_wds[@]}"}; do
                [ -d "$wdir" ] || continue
                _worker_done "$wdir" || { all_done=false; break; }
            done
            [ "$all_done" = true ] && { echo "All workers complete."; return 0; }
            sleep 2
        done
        echo "Timeout waiting for workers."; return 1
    else
        [ -z "$name" ] && die "Missing --name (or use --all)"
        local wdir
        wdir=$(_wdir_of "$name")   # T-4675: project root, then legacy /tmp
        [ -d "$wdir" ] || die "No worker named '$name'"

        # T-4582: the file is the truth, the event only a speed-up. `event wait` misses a
        # worker.done emitted before it subscribes, so check the file first and wait on the
        # event in short slices, re-checking between them, under one deadline.
        local deadline=$(($(date +%s) + timeout)) left slice
        while ! _worker_done "$wdir" && [ "$(date +%s)" -lt "$deadline" ]; do
            left=$((deadline - $(date +%s))); slice=$(( left < 5 ? left : 5 ))
            [ "$slice" -gt 0 ] || break
            if termlink list 2>/dev/null | grep -q "$name"; then
                termlink event wait "$name" --topic worker.done --timeout "$slice" >/dev/null 2>&1 || true
            else
                sleep 1
            fi
        done

        if _worker_done "$wdir"; then
            local ec
            ec=$(cat "$wdir/exit_code")
            echo "Worker $name finished (exit: $ec)"
            return "$ec"
        else
            echo "Timeout waiting for worker $name"; return 1
        fi
    fi
}

cmd_result() {
    local name="${1:-}"
    [ -z "$name" ] && die "Usage: fw termlink result <worker-name>"

    local wdir
    wdir=$(_wdir_of "$name")   # T-4675: project root, then legacy /tmp
    if [ ! -d "$wdir" ]; then
        # T-3580 round 4: run.sh keeps a durable copy in the project; use it once /tmp is gone.
        local kept="${PROJECT_ROOT:-$(pwd)}/.context/dispatch-results/$name.md"
        [ -f "$kept" ] && { cat "$kept"; return 0; }
        die "No dispatch directory for worker '$name'"
    fi

    # T-3440: lead with the close verdict. A worker that ended its turn waiting
    # on a background job exits 0 with a perfectly readable result and an open
    # task — the parent needs to see that without opening the worker directory.
    if [ -f "$wdir/close_state" ]; then
        local cs ct=""
        cs=$(cat "$wdir/close_state" 2>/dev/null)
        [ -f "$wdir/task" ] && ct=$(cat "$wdir/task" 2>/dev/null)
        if [ "$cs" = "incomplete" ]; then
            echo -e "${YELLOW}WARN${NC}  close_state: incomplete — ${ct:-the dispatched task} is still started-work (worker exited 0, close not run)"
        elif [ "$cs" = "no-verdict" ]; then
            echo -e "${YELLOW}WARN${NC}  close_state: no-verdict — the review seat exited 0 and left no verdict (T-4844)"
        elif [ "$cs" = "timeout" ]; then
            # T-5068: the limit that killed it is in meta.json; name it and the remedy.
            local lim
            lim=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("timeout",""))' "$wdir/meta.json" 2>/dev/null)
            echo -e "${YELLOW}WARN${NC}  close_state: timeout — the watchdog KILLED this worker after ${lim:-?}s; ${ct:-its task} may be half done. Re-dispatch with --timeout <seconds> (or fw config set TERMLINK_WORKER_TIMEOUT <seconds>)"
        elif [ "$cs" != "n/a" ]; then
            echo "close_state: $cs${ct:+ ($ct)}"
        fi
    fi

    # T-3519: token usage, from the result line's modelUsage. Operator instruction
    # 2026-09-27 — report cost in tokens, not dollars, and embed it rather than
    # recomputing it by hand per dispatch. Prints UNAVAILABLE (never 0) while a
    # worker is still running: see lib/dispatch_tokens.py for why a per-turn sum of
    # `usage` is the wrong measurement and what it gets wrong.
    if [ -f "$FRAMEWORK_ROOT/lib/dispatch_tokens.py" ]; then
        PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}" FW_DISPATCH_LEGACY_DIR="$LEGACY_DISPATCH_DIR" \
            python3 "$FRAMEWORK_ROOT/lib/dispatch_tokens.py" "$name" 2>/dev/null || true
    fi

    if [ -f "$wdir/result.md" ]; then
        cat "$wdir/result.md"
        # T-3651: record collection so `fw termlink cleanup` knows this result has been read.
        date -u +%Y-%m-%dT%H:%M:%SZ > "$wdir/collected" 2>/dev/null || true
    else
        echo -e "${YELLOW}WARN${NC}  No result file yet for worker '$name'"
        if [ -f "$wdir/stderr.log" ] && [ -s "$wdir/stderr.log" ]; then
            echo "stderr:"
            cat "$wdir/stderr.log"
        fi
        return 1
    fi
}

cmd_update() {
    local repo_dir="${TERMLINK_REPO:-/opt/termlink}"
    local quiet=false
    [ "${1:-}" = "--quiet" ] && quiet=true

    # T-3129: `-e` — a TermLink checkout that happens to be a linked worktree
    # has a `.git` file, and the `git fetch` below works fine from one.
    if [ ! -e "$repo_dir/.git" ]; then
        $quiet && exit 1
        die "TermLink repo not found at $repo_dir\n  Set TERMLINK_REPO or clone: git clone https://onedev.docker.ring20.geelenandcompany.com/termlink $repo_dir"
    fi

    # Check for updates
    cd "$repo_dir"
    git fetch --quiet 2>/dev/null || die "Failed to fetch from remote"
    local local_head remote_head
    local_head=$(git rev-parse HEAD)
    remote_head=$(git rev-parse '@{u}' 2>/dev/null || echo "unknown")

    if [ "$local_head" = "$remote_head" ]; then
        $quiet || echo -e "${GREEN}OK${NC}  TermLink is up to date ($(git log --oneline -1))"
        return 0
    fi

    if $quiet; then
        echo -e "${YELLOW}UPDATE${NC}  TermLink update available"
        echo "  Local:  $(git log --oneline -1)"
        echo "  Remote: $(git log --oneline -1 '@{u}')"
        echo "  Run: $(_emit_user_command "termlink update")"
        return 0
    fi

    echo -e "${YELLOW}Updating TermLink...${NC}"
    echo "  Before: $(git log --oneline -1)"
    git pull --quiet 2>/dev/null || die "git pull failed"
    echo "  After:  $(git log --oneline -1)"

    # Rebuild
    echo "  Building..."
    if cargo install --path crates/termlink-cli 2>/dev/null; then
        local new_version
        new_version=$(termlink --version 2>/dev/null | head -1)
        echo -e "${GREEN}OK${NC}  TermLink updated: $new_version"
    else
        die "cargo install failed — check build output"
    fi
}

cmd_help() {
    echo -e "${BOLD}fw termlink${NC} — TermLink integration for cross-terminal communication"
    echo -e "  Repo: https://onedev.docker.ring20.geelenandcompany.com/termlink"
    echo ""
    echo -e "${BOLD}Commands:${NC}"
    echo -e "  ${GREEN}check${NC}                        Verify TermLink installation"
    echo -e "  ${GREEN}spawn${NC} --task T-XXX [--name N] Open tagged terminal session"
    echo -e "  ${GREEN}exec${NC} <session> <command>      Run command in session (structured output)"
    echo -e "  ${GREEN}status${NC}                       List active TermLink sessions"
    echo -e "  ${GREEN}vanished${NC} [--minutes N]        List workers killed without exit_code (exit 1 if any)"
    echo -e "  ${GREEN}cleanup${NC}                      Deregister sessions, close terminal windows"
    echo -e "  ${GREEN}prune${NC} [--older-than D]       Remove finished, read worker dirs older than D days (T-5120)"
    echo -e "  ${GREEN}dispatch${NC} --name N --prompt P  Spawn claude -p worker in real terminal
                                     [--project DIR] [--model M] [--timeout S]
                                     [--permission-mode acceptEdits]   (T-2282: MCP workers need this)
                                     [--mcp-config <path>] [--strict-mcp-config]
                                       (T-2284: pin MCP server set independent of parent trust)
                                     [--allowed-tools <list>]
                                       (T-2288: pre-approve tools for non-interactive workers
                                        e.g. \"mcp__fw__work_on mcp__fw__task_update Read Write Bash\")"
    echo -e "  ${GREEN}worker-kinds${NC}                   List the --worker-kind values dispatch accepts"
    echo -e "  ${GREEN}wait${NC} --name N [--timeout S]   Wait for worker completion"
    echo -e "  ${GREEN}result${NC} <worker-name>          Read worker result file"
    echo -e "  ${GREEN}update${NC} [--quiet]              Pull latest + rebuild (daily cron uses --quiet)"
    echo ""
    echo "  Full option list for a command: fw termlink <command> --help"
    echo ""
    echo -e "${BOLD}Examples:${NC}"
    echo "  fw termlink check"
    echo "  fw termlink spawn --task T-042 --name test-runner"
    echo "  fw termlink exec test-runner 'pytest tests/'"
    echo "  fw termlink dispatch --task T-042 --name worker-1 --prompt 'Analyze auth module'
  fw termlink dispatch --task T-042 --name tl-worker --project /opt/termlink --prompt '...'"
    echo "  fw termlink wait --all --timeout 300"
    echo "  fw termlink cleanup --dry-run     # plan only"
    echo "  fw termlink cleanup --yes         # consent to removal (T-3651)"
}

# T-1669 Step 2 — `fw termlink record-outcome --model X --task-type Y --exit-code N`
# Called from dispatch run.sh after the worker exits, and usable directly for
# tests / manual replay. No-op on missing args (best-effort recording).
cmd_record_outcome() {
    local model="" task_type="" exit_code="" close_state="" task=""
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --model) model="$2"; shift 2 ;;
            --task-type) task_type="$2"; shift 2 ;;
            --exit-code) exit_code="$2"; shift 2 ;;
            --close-state) close_state="$2"; shift 2 ;;   # T-3440
            --task) task="$2"; shift 2 ;;                 # T-3440
            -h|--help)                                    # T-4730
                cat <<'USAGE'
Usage: fw termlink record-outcome --model M --task-type TYPE --exit-code N
                                  [--close-state STATE] [--task T-XXX]

Record one dispatch outcome in the route cache (called by run.sh after a worker exits).
  --model M             model the worker ran
  --task-type TYPE      workflow type of the dispatch
  --exit-code N         worker exit code
  --close-state STATE   task close state after the run
  --task T-XXX          task the worker ran under
  -h, --help            this text
USAGE
                return 0 ;;
            *) die "Unknown option: $1 (try --help)" ;;
        esac
    done
    _route_cache_record_outcome "$model" "$task_type" "$exit_code" "$close_state" "$task"
}

# --- Main routing ---
# T-1643/W1: skip main routing when sourced (e.g. by tests).
# `${BASH_SOURCE[0]} != $0` indicates we're being sourced, not executed.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    subcmd="${1:-help}"
    shift 2>/dev/null || true

    case "$subcmd" in
        check)    cmd_check "$@" ;;
        spawn)    cmd_spawn "$@" ;;
        exec)     cmd_exec "$@" ;;
        status)   cmd_status "$@" ;;
        vanished) cmd_vanished "$@" ;;
        cleanup)  cmd_cleanup "$@" ;;
        prune)    cmd_prune "$@" ;;
        worker-kinds) cmd_worker_kinds "$@" ;;
        dispatch) cmd_dispatch "$@" ;;
        wait)     cmd_wait "$@" ;;
        result)   cmd_result "$@" ;;
        update)   cmd_update "$@" ;;
        record-outcome) cmd_record_outcome "$@" ;;
        help|--help|-h) cmd_help ;;
        *) die "Unknown subcommand: $subcmd (run 'fw termlink help')" ;;
    esac
fi
