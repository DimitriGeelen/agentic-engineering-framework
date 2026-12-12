#!/bin/bash
# Task-First Enforcement Hook — PreToolUse gate for Write/Edit/Bash tools
# Blocks file modifications when no active task is set in focus.yaml.
#
# Exit codes (Claude Code PreToolUse semantics):
#   0 — Allow tool execution
#   2 — Block tool execution (stderr shown to agent)
#
# Receives JSON on stdin with tool_name and tool_input.
# For Write/Edit: checks tool_input.file_path
# For Bash: checks tool_input.command against safe-command allowlist (T-650)
#
# Exempt paths (framework operations that don't need task context):
#   .context/   — Context fabric management
#   .tasks/     — Task creation/updates
#   .claude/    — Claude Code settings
#
# Part of: Agentic Engineering Framework (P-002: Structural Enforcement)

set -uo pipefail

# --- FW_SAFE_MODE escape hatch (T-650) ---
# Disables task gate only. Tier 0 and boundary check remain active.
if [ "${FW_SAFE_MODE:-0}" = "1" ]; then
    echo "SAFE MODE: Task gate bypassed (FW_SAFE_MODE=1)" >&2
    exit 0
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"
source "$FRAMEWORK_ROOT/lib/config.sh"
# Anchored AC section extraction (T-3148, sibling to
# lib/verification-port.sh:extract_verification_block, T-3134)
source "$FRAMEWORK_ROOT/lib/section-extract.sh" 2>/dev/null || true
fw_hook_crash_trap "check-active-task"

# T-3038 (OBS-291): resolve focus through the shared helper so this gate reads
# the same file `fw context focus` wrote. Under FW_SESSION_SCOPED_FOCUS=1 that is
# a session-local focus.<key>.yaml; otherwise the shared focus.yaml, unchanged.
#
# The READER falls back to the shared file when the scoped one does not exist yet
# — and that fallback is deliberate, not defensive padding. A dispatched worker
# that never calls `fw work-on` should still be governed by the parent's active
# task rather than being refused for having no focus of its own. Inheriting is
# safe (read-only on the shared file); only WRITING it was ever the hijack.
_resolve_focus_file() {
    local f
    f=$(fw_focus_file "$PROJECT_ROOT")
    if [ ! -f "$f" ] && [ -f "$PROJECT_ROOT/.context/working/focus.yaml" ]; then
        f="$PROJECT_ROOT/.context/working/focus.yaml"
    fi
    printf '%s\n' "$f"
}
FOCUS_FILE=$(_resolve_focus_file)

# Read stdin (JSON from Claude Code)
INPUT=$(cat)

# Extract tool name and inputs
TOOL_NAME=$(echo "$INPUT" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(data.get('tool_name', ''))
except:
    print('')
" 2>/dev/null)

# T-2463/T-2465 (OBS-080): re-anchor PROJECT_ROOT to the per-call stdin `cwd` so a
# worktree session reads the worktree's focus, not main's. In a worktree session
# this gate is invoked as <main>/bin/fw hook and bin/fw resolves PROJECT_ROOT to
# the MAIN repo; the shared resolver re-anchors to the project the tool actually
# ran in. Logic now lives in lib/paths.sh:fw_reanchor_from_cwd (generalized from
# the original inline block so every hook shares one implementation). No-op for
# non-worktree sessions. Recompute FOCUS_FILE after, since it caches PROJECT_ROOT.
fw_reanchor_from_hook_stdin "$INPUT"
FOCUS_FILE=$(_resolve_focus_file)   # T-3038: re-resolve, PROJECT_ROOT just moved

# --- Drift-target extraction (T-1730; hoisted out of the gate by T-2880) ---
# Answers ONE purely syntactic question: does this command name a task?
# It reads only $1 — no focus, no filesystem — which is why it can run in the
# Bash fast path far above the point where focus.yaml is parsed (line ~186).
#
# T-2880: that hoist is the whole fix. The fast path used to answer "does this
# need an active task?" with `exit 0`, and that single early return silently
# answered a SECOND, independent question — "is this attributed to the right
# task?" — with "don't care". The two are not the same question:
#
#     needs a task?          about the SESSION state  (is any work in progress)
#     attributed correctly?  about the COMMAND        (does it name another task)
#
# A command can be safe on the first and wrong on the second. `fw context
# add-learning "x" --task T-OTHER` needs no active task (T-2878 — it is what
# the framework prescribes right after completion, which is the exact moment
# focus is null) and is still misattributed if focus points elsewhere.
# Collapsing both into one `exit 0` made drift pattern 2 unreachable the moment
# T-2878 safe-listed the capture verbs — a gate that stopped being consulted
# while every test stayed green (L-555).
#
# Kept as ONE definition on purpose: the gate below consumes this result rather
# than re-deriving it, so the two call sites cannot drift apart.
_fw_extract_drift_target() {
    local c="$1"
    # T-4825: a `fw sidecar send --body` value is a message, not the command's target.
    # Blank it with the tick guard's lexer (T-4817, _blank_data_args): every quoting of
    # the text is data, a substitution bash runs in it stays. Lexer unavailable → keep c.
    if [[ "$c" == *--body* && "$c" == *sidecar* ]]; then
        local _blanked
        if _blanked=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from shell_write_scan import _blank_data_args; sys.stdout.write(_blank_data_args(sys.argv[2])[0])' \
                "$FRAMEWORK_ROOT/lib" "$c" 2>/dev/null); then
            c="$_blanked"
        fi
    fi
    # T-5722: patterns 1 and 2 read only commands bash would RUN (top-level segments,
    # bash/sh -c, eval, $(…) and backtick bodies) via lib/drift_target.py, so a task id
    # inside echo/grep/printf text is no longer a target. The helper exits 3 when it
    # cannot parse the command (heredoc, unbalanced quoting); then, and when python or
    # the helper is unavailable, the regexes below run as before — fail closed.
    local _dt _dt_rc _dt_skip_regex_12 _dt_plain
    # Cheap pre-check (~95 ms saved on most Bash calls): the helper can only return a
    # target when the words task+update or context+add- occur. Quotes and backslashes are
    # stripped first, so a quote-split spelling (ta''sk) still reaches the helper.
    _dt_plain="${1//[\'\"\\]/}"
    # T-5745: pattern 3 (git commit -m "T-N: …") is read by the helper too.
    if [[ "$_dt_plain" == *task*update* || "$_dt_plain" == *context*add-* \
          || "$_dt_plain" == *git*commit* ]]; then
        _dt=$(python3 "$FRAMEWORK_ROOT/lib/drift_target.py" "$1" 2>/dev/null); _dt_rc=$?
    else
        _dt=""; _dt_rc=0
    fi
    if [ "$_dt_rc" -eq 0 ]; then
        if [ -n "$_dt" ]; then
            printf '%s' "$_dt"; return 0
        fi
        _dt_skip_regex_12=1
    else
        _dt_skip_regex_12=0
    fi
    # Pattern 1: fw task update T-NNNN (mutation)
    if [ "$_dt_skip_regex_12" != 1 ] && \
       [[ "$c" =~ (^|[[:space:]])(bin/)?fw[[:space:]]+task[[:space:]]+update[[:space:]]+(T-[0-9]+) ]]; then
        printf '%s' "${BASH_REMATCH[3]}"; return 0
    fi
    # Pattern 2: fw context add-* --task T-NNNN
    # T-2879: anchored, for the same reason T-2833 anchored pattern 3 below. The prior
    # form was two independent regexes ANDed — "fw context add-" present anywhere AND
    # "--task T-N" present anywhere — so the extracted id need not belong to the
    # add-* invocation at all. `fw context add-learning "x"; fw task list --task T-9`
    # extracted T-9 as the add-*'s target. Requiring the flag to follow the verb with
    # no chain separator (| ; &) between them ties the id to its own command.
    #
    # 832 rail 474 §4 reported this class against their vendored copy and I answered
    # that it did not reproduce here. That answer was wrong, and wrong in an avoidable
    # way: I measured only `fw context add-*` shapes WITHOUT a --task flag, which
    # cannot trip pattern 2 at all. Corrected on the rail.
    #
    # RESIDUAL, unfixed and not fixable with bash regex — identical to the one T-2833
    # documented for pattern 3: a command whose QUOTED PAYLOAD contains a literal
    # `fw context add-learning ... --task T-N` still matches, because the regex cannot
    # see quote nesting. That is how this was hit live (a probe script listing example
    # invocations as test strings). The T-1890 bypass mechanisms cover it, but it means
    # rail posts and doc writes quoting real commands can still trip. Severity revised
    # UP from "low" per 832 rail 478 §4: for agents whose medium is prose-containing-
    # commands this is not an edge case — it blocked them on a rail post and mis-parsed
    # a task name in two consecutive sessions.
    if [ "$_dt_skip_regex_12" != 1 ] && \
       [[ "$c" =~ (^|[[:space:]])(bin/)?fw[[:space:]]+context[[:space:]]+add-[a-z-]+[^|\;\&]*--task[[:space:]=]+(T-[0-9]+) ]]; then
        printf '%s' "${BASH_REMATCH[3]}"; return 0
    fi
    # Pattern 3: git commit ... -m/--message "T-NNNN: ..." (the canonical
    # T-XXX: prefix marker). T-2833: anchored to the actual -m/--message flag
    # value, not "leftmost T-N: anywhere in the string". The prior form was
    # two independent regexes ANDed together — "git commit" present anywhere
    # AND a T-N: pattern present anywhere — so the extracted id need not
    # belong to the commit's own message at all. That produced a fail-open
    # false negative (prose naming the focused task ahead of a commit that
    # actually targets a different one read as "no drift") and a false
    # positive (a grep pattern or earlier command's text supplying a T-N: the
    # real commit doesn't target). Anchoring to the flag matches the P-002
    # commit-msg convention the id is meant to describe in the first place.
    # Known residual limit, not fixed here: a doc-write whose payload
    # literally contains a working `git commit -m "T-N: ..."` example still
    # matches, since bash regex cannot see quote-nesting. See T-2833.
    # T-5745: when the helper parsed the command, pattern 3 was already read from executed
    # words (an echoed `git commit -m "T-N: …"` is data); this regex is the fail-closed
    # fallback for text the helper cannot parse, as for patterns 1 and 2.
    if [ "$_dt_skip_regex_12" != 1 ] && \
       [[ "$c" =~ (^|[[:space:]])git[[:space:]]+commit ]] && \
       [[ "$c" =~ (^|[[:space:]])(-[a-zA-Z]*m[a-zA-Z]*|--message)(=|[[:space:]]+)[\'\"]?(T-[0-9]+): ]]; then
        printf '%s' "${BASH_REMATCH[4]}"; return 0
    fi
    return 0
}

# --- Bash tool: safe-command fast path (T-650) ---
DRIFT_TARGET=""
SAFE_ALLOWED=0
if [ "$TOOL_NAME" = "Bash" ]; then
    BASH_CMD=$(echo "$INPUT" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(data.get('tool_input', {}).get('command', ''))
except:
    print('')
" 2>/dev/null)
    # T-4108 round 2: the shell's cwd at the call, from the payload — a relative
    # fw launcher in a commit clause is resolved against it (safe-commands.sh).
    # Assigned unconditionally so an inherited value can never stand in for it.
    _FW_PAYLOAD_CWD=$(echo "$INPUT" | python3 -c "
import sys, json
try:
    c = json.load(sys.stdin).get('cwd', '')
    print(c if isinstance(c, str) else '')
except Exception:
    print('')
" 2>/dev/null) || _FW_PAYLOAD_CWD=""

    # fw hook commands are always allowed (hooks calling hooks)
    case "$BASH_CMD" in
        "fw hook "*|"bin/fw hook "*)
            exit 0
            ;;
    esac

    # T-4820: a bare `cd PATH` changes nothing but the shell's cwd, and it is the
    # way OUT of a tree whose focus cannot be resolved. Decided here, ahead of
    # every focus read, so no focus state can turn it into a deadlock. Bare means
    # bare: one cd, no chain, substitution, redirect or second line.
    if [[ "$BASH_CMD" =~ ^[[:space:]]*cd([[:space:]]+[^\;\&\|\<\>\`\$\(\)]*)?$ ]] \
       && [[ "$BASH_CMD" != *$'\n'* ]]; then
        exit 0
    fi

    # Source safe-command allowlist.
    # T-3231 moved this ABOVE the --help exemption, which now consults
    # has_bash_write_pattern. Sourcing only defines functions, so the move is
    # semantically inert for every branch below.
    source "$SCRIPT_DIR/lib/safe-commands.sh" 2>/dev/null || true

    # T-2410 case 2: --help / --version exemption. NARROWED by T-3231.
    #
    # The intent is still T-2410's and still correct: `fw upstream --help` was
    # blocked at the work-completed focus gate purely because `upstream` is not
    # safe-listed, when the user only wanted to read help. Position-independent
    # matching is deliberate so `cd … && fw upstream --help` is exempt too.
    #
    # WHAT WAS WRONG (arc-012 review C2 / W2-F1). This was an unconditional
    # `exit 0` ahead of EVERY gate — the first real one is ~40 lines below — on a
    # regex that matches at any position, including inside a quoted argument. So
    # `rm -rf /important/data --help` was exempt, and so was
    # `git commit -m "document the --help flag"`. Any command could opt out of
    # governance by appending seven characters. Reproduced with a control leg:
    # bare `rm -rf /important/data` gated, the same command plus `--help` exempt.
    #
    # THE FIX IS TWO INDEPENDENT LEGS, because there are two distinct escapes:
    #   1. Decide on a QUOTE-STRIPPED view — kills the flag hiding in a quoted
    #      payload (`git commit -m "… --help …"`). This is exactly what the
    #      T-2936 bootstrap branch ~40 lines below already does, and for the same
    #      reason; it was simply never applied here.
    #   2. Refuse the exemption when the stripped command carries a WRITE
    #      PATTERN — kills `rm -rf … --help`. A real help invocation does not
    #      write, so this costs the legitimate case nothing.
    # Neither leg subsumes the other: leg 1 alone still exempts `rm -rf … --help`,
    # leg 2 alone still exempts the quoted-payload commit.
    #
    # FAILS CLOSED. If safe-commands.sh did not source, `has_bash_write_pattern`
    # is undefined, the `type` test is false, and the whole condition is false —
    # so the command falls through to the gates rather than being exempted. Do
    # not rewrite this as `! { type … && has_bash_write_pattern …; }`, which
    # inverts to TRUE when the function is missing and silently reopens C2.
    if [[ "$BASH_CMD" =~ (^|[[:space:]])(--help|--version)([[:space:]]|$) ]]; then
        _help_unquoted=$(printf '%s' "$BASH_CMD" | sed "s/'[^']*'//g; s/\"[^\"]*\"//g")
        if [[ "$_help_unquoted" =~ (^|[[:space:]])(--help|--version)([[:space:]]|$) ]] \
           && type has_bash_write_pattern &>/dev/null \
           && ! has_bash_write_pattern "$_help_unquoted"; then
            exit 0
        fi
    fi

    # T-2880: ask the attribution question BEFORE honouring the safety answer.
    # Purely syntactic, no focus read — see _fw_extract_drift_target above.
    DRIFT_TARGET=$(_fw_extract_drift_target "$BASH_CMD")

    # T-2936: task-bootstrap exemption, decided BEFORE the write-pattern chain.
    #
    # The bootstrap branch further down (~:198, T-2052) is only reachable when no
    # write pattern matched, and its own comment says so. That ordering assumes a
    # write pattern means a write. It does not when the operator is inside a QUOTED
    # PAYLOAD: `fw task create --name "count 11->10"` matches `[^2>&]>[^>&]`, so
    # creating a task is classified as a file write and blocked for having no active
    # task — while the block message names that very command as the way out. With
    # focus null there is then no route back inside the sanctioned path. Hit live
    # filing T-2935; proven by changing one character class (` to ` was allowed).
    #
    # Decided on a QUOTE-STRIPPED view so the exemption cannot swallow a real
    # redirect: `fw task create --name 'x' > /tmp/out` still has its `>` outside
    # quotes after stripping, still matches, still falls through to the gate.
    # Both failure directions of the stripper are safe: under-stripping leaves the
    # metacharacter and blocks (today's behaviour, loud); an unbalanced quote fails
    # to match the strip pattern at all and also blocks. It can only fail toward
    # BLOCKING, which is the direction the T-2880 note above argues for.
    #
    # L-432 (T-2052) is this class keyed on a command's first WORD; this is the
    # same class keyed on its quoted PAYLOAD — the hazard the pattern-3 comments
    # at :102-108 already record for other branches, unfixed for this one.
    if [[ "$BASH_CMD" =~ (^|[[:space:]]|/)fw[[:space:]]+(work-on|task[[:space:]]+create|context[[:space:]]+focus|inception|onboarding[[:space:]]+skip|onboarding[[:space:]]+status)([[:space:]]|$) ]]; then
        _bootstrap_unquoted=$(printf '%s' "$BASH_CMD" | sed "s/'[^']*'//g; s/\"[^\"]*\"//g")
        if ! { type has_bash_write_pattern &>/dev/null && has_bash_write_pattern "$_bootstrap_unquoted"; }; then
            exit 0
        fi
    fi

    # Check write patterns FIRST — even "safe" commands with redirects are writes
    if type has_bash_write_pattern &>/dev/null && has_bash_write_pattern "$BASH_CMD"; then
        # Command has write patterns — fall through to active-task check
        :
    elif type is_bash_safe_command &>/dev/null && is_bash_safe_command "$BASH_CMD"; then
        # Safe command with no write patterns.
        #
        # T-2880: only take the early return when the command names NO task.
        # When it does, safety is established but attribution is not, so we
        # record the safety verdict and fall through to the drift gate, which
        # needs focus.yaml and therefore cannot run this high in the file.
        #
        # WHICH WAY THE OMISSION FAILS is the reason SAFE_ALLOWED is consumed at
        # exactly ONE checkpoint (the null-focus branch, ~line 300) and not at
        # the stale-focus / G-013 / status checks. A flag honoured at one site
        # fails toward BLOCKING if that site is ever missed — the deadlock comes
        # back loudly, with a remedy in the block message. A flag that three
        # sites must each remember fails toward PERMITTING: one site forgets and
        # the gate silently stops enforcing, which is the exact failure this
        # task exists to repair. Do not widen the flag's reach without inverting
        # that argument first. (832 rail 478 §1 reached the same fork from the
        # other side and named the deciding property; this is the answer.)
        if [ -z "$DRIFT_TARGET" ]; then
            exit 0
        fi
        SAFE_ALLOWED=1
    elif [[ "$BASH_CMD" =~ (^|[[:space:]]|/)fw[[:space:]]+(work-on|task[[:space:]]+create|context[[:space:]]+focus|inception|onboarding[[:space:]]+skip|onboarding[[:space:]]+status)([[:space:]]|$) ]]; then
        # Task-bootstrap commands always allowed (T-2052) — they ESTABLISH the
        # active task, so gating them on one is a deadlock; the "No active task"
        # block message below even lists them as the unblock path. Whole-command
        # match survives a `cd … && bin/fw …` prefix and multi-line forms, which
        # is_bash_safe_command's first-word base extraction misses (that fragility
        # is what caused the deadlock). Reached only when no write pattern is
        # present — the if-branch above already caught those.
        exit 0
    fi

    # Non-safe or write-pattern Bash commands: fall through to active-task check.
    # FILE_PATH stays empty for Bash — exempt-path check won't match,
    # so we go straight to the task-exists check.
fi

# --- T-2987: explain WHY the advertised remedy did not apply -----------------
#
# Every block below names a bootstrap command (`fw work-on` / `context focus`)
# as the unblock path, and the exemption at :194 and :227 honours exactly that.
# But the exemption is guarded by has_bash_write_pattern, which classifies the
# WHOLE command line while the exemption is about ONE command in it. So a `>`
# anywhere on the line — on an unrelated chained command, or merely capturing
# the bootstrap command's own output — voids it:
#
#     fw work-on T-016                 -> allowed
#     fw work-on T-016 && fw doctor    -> allowed
#     fw work-on T-016 > out.txt 2>&1  -> BLOCKED, and the block re-advertises
#                                         the very command that just failed
#
# That is a loop: identical message, no signal to change SHAPE rather than
# target. Reported from a fresh consumer whose focus pointed at a completed
# T-001 (T-2987), and hit in-session before that.
#
# The guard is NOT the bug and is not relaxed here — :213-222 argues for failing
# toward blocking, and L-547 (T-2834) says a fast-path exemption must classify
# the whole command. Widening it would admit `fw work-on X > .claude/settings.json`.
# The bug is that six sites advertise a remedy without its precondition. This
# emits the precondition; permissions are unchanged.
_bootstrap_shape_hint() {
    local cmd="${1:-}"
    [ -n "$cmd" ] || return 0
    [[ "$cmd" =~ (^|[[:space:]]|/)fw[[:space:]]+(work-on|task[[:space:]]+create|context[[:space:]]+focus|inception|onboarding[[:space:]]+skip|onboarding[[:space:]]+status)([[:space:]]|$) ]] || return 0
    type has_bash_write_pattern &>/dev/null || return 0
    has_bash_write_pattern "$cmd" || return 0

    echo "" >&2
    echo "  ⚠ Your command already contains that bootstrap command — it was blocked" >&2
    echo "    anyway because the line also has a redirect, 'rm', 'tee', a heredoc or" >&2
    echo "    an in-place sed. The bootstrap exemption is refused for the whole line" >&2
    echo "    when any of those is present, even when it belongs to a different" >&2
    echo "    command on the line (or is just capturing output)." >&2
    echo "" >&2
    echo "    Run the bootstrap command BARE and alone first, then re-run the rest:" >&2
    echo "      $(_emit_user_command "work-on T-XXX")          <- no redirect, rm, tee or heredoc on the line" >&2
    echo "" >&2
    echo "    (Chaining itself is fine — 'fw work-on T-X && fw doctor' is allowed." >&2
    echo "     It is the write pattern that voids the exemption, not the ';' or '&&'.)" >&2
    echo "" >&2
    echo "    This is a message, not a permission: the redirected form stays blocked" >&2
    echo "    by design (T-2987, L-547)." >&2
}

# T-4707: the same loop for the close commit. `--status work-completed` nulls
# focus and prints `next: git commit -m '…' -- <paths> && git push <remote> HEAD`; that line,
# as printed, passes the T-2054 null-focus allowance. Agents then append their
# own tail (`2>&1 | … > log`, `; bin/fw sidecar send …`, `f=$(ls …)`) and the
# whole line falls to "No active task" with nothing saying the commit itself was
# fine. Name the clause that voided the allowance. A message, not a permission:
# is_commit_checkpoint_command decides, exactly as before.
_commit_shape_hint() {
    local cmd="${1:-}" seg _op _si=-1 has_commit=0
    local -a segs=() ops=() bad=()
    [ -n "$cmd" ] || return 0
    [[ "$cmd" =~ (^|[^[:alnum:]_-])git[[:space:]]+commit([[:space:]]|$) ]] || return 0
    type _fw_chain_split &>/dev/null && type _fw_is_git_commit_clause &>/dev/null || return 0
    local _FW_CWD_CHANGED=0 _FW_GIT_CWD
    _FW_GIT_CWD="$(_fw_initial_git_cwd 2>/dev/null)"
    while IFS= read -r -d '' seg && IFS= read -r -d '' _op; do
        segs+=("$seg"); ops+=("$_op")
    done < <(_fw_chain_split "$cmd" ops 2>/dev/null)
    for seg in "${segs[@]}"; do
        _si=$((_si+1))
        [[ "$seg" =~ ^[[:space:]]*$ ]] && continue
        if _fw_is_git_commit_clause "$seg" 2>/dev/null; then
            has_commit=1
            continue
        fi
        _fw_single_command_is_safe "$seg" 2>/dev/null \
            || bad+=("$(printf '%s' "$seg" | tr '\n' ' ' | sed 's/^[[:space:]]*//' | head -c 70)")
        _fw_advance_cwd "$seg" "${ops[$_si]}" 2>/dev/null
    done
    [ "$has_commit" = 1 ] || return 0

    echo "" >&2
    echo "  ⚠ The 'git commit' on this line would be allowed with no focus (T-2054:" >&2
    echo "    committing a just-closed task's files). The line was refused because of" >&2
    echo "    what else it carries:" >&2
    case "$cmd" in *'$('*|*'`'*) echo "      - a command substitution \$(…) or \`…\`" >&2 ;; esac
    [[ "$cmd" =~ (^|[[:space:]])(--no-verify|-n)([[:space:]]|$) ]] \
        && echo "      - --no-verify / -n (skips the commit-msg hook)" >&2
    local _view
    _view="$(_fw_strip_quoted "$cmd" 2>/dev/null)" || _view="$cmd"
    type has_bash_write_pattern &>/dev/null && has_bash_write_pattern "$_view" \
        && echo "      - a write pattern (redirect '>', tee, rm, heredoc, sed -i …)" >&2
    for seg in "${bad[@]}"; do
        echo "      - a clause that is not read-only: $seg" >&2
    done
    echo "" >&2
    echo "    Run the commit as the close printed it, on its own line:" >&2
    # T-4738: CLOSE_HINT_PUSH=0 drops the push clause, as in update-task.sh.
    if [ "$(fw_config CLOSE_HINT_PUSH 1 2>/dev/null)" = "0" ]; then
        echo "      git commit -m '<T-XXX>: close …' -- <paths>" >&2
    else
        echo "      git commit -m '<T-XXX>: close …' -- <paths> && git push <remote> HEAD" >&2
    fi
    echo "    then run the rest after it. (T-4707; a message, not a permission.)" >&2
}

# Bash blocks show an empty "Attempting to modify:" — FILE_PATH is populated only
# for Write/Edit. That blank was load-bearing in the T-2987 loop: the message never
# showed WHICH command was blocked, which is the one datum that makes a stray
# redirect visible. Show the command for Bash, the path otherwise.
_blocked_subject() {
    if [ -n "${BASH_CMD:-}" ]; then
        printf 'Blocked command: %s' "$(printf '%s' "$BASH_CMD" | tr '\n' ' ' | head -c 160)"
        printf '\n%s' "$(_bash_gate_reason)"
    else
        printf 'Attempting to modify: %s' "${FILE_PATH:-}"
    fi
}

# T-3096 / G-084: say which of the gate's TWO questions actually refused.
#
# The Bash arm asks (1) does this match a write pattern, and (2) is its base command on
# the read-only allowlist. Every block message downstream is phrased for question 1 —
# "Cannot modify files under a completed task", "before editing source files" — but most
# real blocks come from question 2. Measured in one session: `sed -n RANGE file`,
# `timeout 30 termlink agent inbox | head` and `./x.sh status | tail` were each told they
# had attempted a modification. None writes.
#
# That is not a cosmetic problem. A gate that names a cause the agent knows to be false
# teaches the agent that the gate's stated contract is unreliable, and the documented
# consequence is that the agent routes around it rather than through the sanctioned
# remedy (L-399 / T-1890 — a bypass contract that fails on one leg produced three weeks
# of silent circumvention). Naming the real reason costs two lines and keeps the gate
# credible on the occasions it is right.
#
# Emitted from _blocked_subject so all eight block sites inherit it with no new call
# site to forget — the same "consume at exactly one checkpoint" argument the SAFE_ALLOWED
# comment at :231 makes, for the same reason.
_bash_gate_reason() {
    [ -z "${BASH_CMD:-}" ] && return 0
    type has_bash_write_pattern &>/dev/null || return 0

    if has_bash_write_pattern "$BASH_CMD"; then
        printf 'Why: it matches a file-write pattern (a redirect, rm, tee, sed -i, or a heredoc).'
        return 0
    fi

    # No write pattern: the refusal came from recognition, not modification. Name the
    # segment that was not recognised — with a chained command that is the one datum
    # that turns "why is my read blocked?" into a one-second answer.
    local _seg _op _s _bad=""
    if type _fw_chain_split &>/dev/null && type _fw_single_command_is_safe &>/dev/null; then
        # T-4827: judge each segment in the context the verdict used
        # (is_bash_safe_command): the git cwd starts at the payload cwd and follows
        # the chain's cd. Without it every git segment failed here and the first
        # one was named, sending the reader to file an allowlist gap that does
        # not exist.
        local _FW_GIT_CWD _FW_LIT_VARS=" "
        _FW_GIT_CWD="$(_fw_initial_git_cwd 2>/dev/null)"
        # T-3223: `-d ''` — _fw_chain_split emits NUL-terminated segments, so a
        # quoted argument containing a newline stays one segment. Reading this
        # as lines is what made a multi-line commit message report five prose
        # fragments as "not on the read-only allowlist".
        while IFS= read -r -d '' _seg && IFS= read -r -d '' _op; do
            [[ "$_seg" =~ ^[[:space:]]*$ ]] && continue
            # T-4827: loop keywords are grammar, not commands (T-4396). Judge the
            # command a `do`/`while`/`until` carries; a `for` header or `done`
            # names nothing — if the loop as a whole is refused, the reason is
            # its shape, which the fallback message below states.
            _s="${_seg#"${_seg%%[![:space:]]*}"}"
            while [[ "$_s" =~ ^(do|while|until)[[:space:]]+(.*)$ ]]; do _s="${BASH_REMATCH[2]}"; done
            [[ "$_s" =~ ^(for|done|do|while|until)([[:space:]]|$) ]] && continue
            if ! _fw_single_command_is_safe "$_s" 2>/dev/null; then
                _bad=$(printf '%s' "$_s" | head -c 60)
                break
            fi
            type _fw_advance_cwd &>/dev/null && _fw_advance_cwd "$_s" "$_op" 2>/dev/null
            type _fw_note_literal_vars &>/dev/null && _fw_note_literal_vars "$_s" "$_op" 2>/dev/null
        done < <(_fw_chain_split "$BASH_CMD" ops)
    fi

    if [ -n "$_bad" ]; then
        printf 'Why: this command writes nothing the gate can detect. It was gated because\n'
        printf '     "%s" is not on the read-only allowlist\n' "$_bad"
        printf '     (agents/context/lib/safe-commands.sh), so the gate cannot prove it is a read.\n'
        printf '     If it genuinely only reads, that is a gap in the allowlist worth filing.'
    else
        printf 'Why: this command writes nothing the gate can detect, but it is not recognised\n'
        printf '     as read-only (agents/context/lib/safe-commands.sh).'
    fi
}

# Extract file path from tool input (supports file_path and notebook_path for NotebookEdit)
FILE_PATH=$(echo "$INPUT" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    ti = data.get('tool_input', {})
    print(ti.get('file_path', '') or ti.get('notebook_path', ''))
except:
    print('')
" 2>/dev/null)

# B-005 (T-229): Protect hook enforcement config from agent modification.
# .claude/settings.json controls which hooks run — modifying it can disable all enforcement.
# Block this specifically BEFORE the general exempt-path check.
case "$FILE_PATH" in
    */settings.json)
        # Only block if it's the Claude Code settings file
        if grep -q '\.claude/settings\.json$' <<<"$FILE_PATH"; then  # T-4921: no pipe into grep -q
            # T-3050: name the sanctioned route. This refusal used to end at
            # "requires human review" and offer no mechanism, so every agent that
            # tripped it escalated to the operator for a JSON paste-in — for a
            # capability that has shipped since T-1189. A gate with no exit is a
            # gate people route around.
            # The remedy below comes from the printed-command builder (T-5304,
            # lib/fw-command.sh): framework repo first, never bare fw (T-1257).
            echo "" >&2
            echo "BLOCKED: Cannot hand-edit .claude/settings.json — it registers the enforcement hooks." >&2
            echo "" >&2
            echo "Editing it directly could disable task gates, Tier 0 checks, and budget enforcement," >&2
            echo "and a hand-written entry is easy to get subtly wrong (bad event name, absolute path" >&2
            echo "that breaks on the next machine, a duplicate that runs the hook twice)." >&2
            echo "" >&2
            echo "To ADD a hook, use the governed path — it is idempotent, validates the event name," >&2
            echo "writes atomically, and survives regeneration by fw upgrade:" >&2
            echo "" >&2
            echo "  $(_emit_user_command "hook-enable --name <hook> --event PreToolUse --matcher 'Write|Edit'")" >&2
            echo "  $(_emit_user_command "hook-enable --script /abs/path/to/hook.sh --event PreToolUse --matcher 'Bash'")" >&2
            echo "" >&2
            echo "  --name   for framework hooks under agents/context/;  --script for project-local ones." >&2
            echo "  Add --dry-run first to print the resulting JSON without writing." >&2
            echo "" >&2
            echo "To REMOVE or REWIRE an existing hook, stop and ask the operator. That is a" >&2
            echo "sovereignty decision, not a configuration change." >&2
            echo "" >&2
            echo "Scope note: B-005 covers Write/Edit on this path only. It does not read the file's" >&2
            echo "content, so it cannot tell an addition from a deletion — which is why additions are" >&2
            echo "routed through the CLI above rather than permitted here." >&2
            echo "" >&2
            echo "Policy: B-005 (Enforcement Config Protection)" >&2
            exit 2
        fi
        ;;
esac

# Agent-control detection (T-1739) — see the fuller note at the focus-drift gate.
_under_agent_control() {
    [ "${CLAUDECODE:-}" = "1" ] && return 0
    [ -n "${AI_AGENT:-}" ] && return 0
    return 1
}

# T-4285 (832 OBS-437/T-1199): a closed record is judged by ITS OWN task, not by
# focus. The .tasks/* exemption below runs before focus is even read, so without
# this block a Write/Edit to .tasks/completed/T-*.md passed under any focus — the
# protection of a closed record was an accident. Sanctioned routes:
#   1. an Edit/MultiEdit that only APPENDS inside the record's ## Updates section
#      (new_string starts with old_string, old_string lies in Updates, adds no
#      "## " heading, not replace_all) — allowed and logged;
#   2. FW_ALLOW_CLOSED_RECORD_EDIT=1 in the hook's environment (Tier-2, logged).
# update-task.sh's own close-path writes are shell writes, which this Write/Edit
# text gate never inspects (same boundary as T-2742).
case "$FILE_PATH" in
    "$PROJECT_ROOT"/.tasks/completed/*.md)
        if _under_agent_control; then
            _cr_task=$(basename "$FILE_PATH" | grep -oE '^T-[0-9]+' || true)
            _cr_route=""
            if [ "${FW_ALLOW_CLOSED_RECORD_EDIT:-0}" = "1" ]; then
                _cr_route="FW_ALLOW_CLOSED_RECORD_EDIT"
            elif [ -f "$FILE_PATH" ] && echo "$INPUT" | python3 -c "
import json, re, sys
try:
    ti = json.load(sys.stdin).get('tool_input', {})
    text = open(sys.argv[1], encoding='utf-8').read()
except Exception:
    sys.exit(1)
edits = ti.get('edits') if isinstance(ti.get('edits'), list) else [ti]
m = re.search(r'^## Updates[ \t]*$', text, re.M)
if not m or not edits:
    sys.exit(1)
nxt = re.search(r'^## ', text[m.end():], re.M)
lo, hi = m.end(), (m.end() + nxt.start()) if nxt else len(text)
for e in edits:
    old, new = e.get('old_string') or '', e.get('new_string')
    if not isinstance(new, str) or not old or e.get('replace_all'):
        sys.exit(1)
    if not new.startswith(old) or re.search(r'^#{1,2} ', new[len(old):], re.M):
        sys.exit(1)
    if text.count(old) != 1:
        sys.exit(1)
    i = text.index(old)
    if i < lo or i + len(old) > hi:
        sys.exit(1)
sys.exit(0)
" "$FILE_PATH" 2>/dev/null; then
                _cr_route="closed-record-updates-append"
            fi
            if [ -n "$_cr_route" ]; then
                mkdir -p "$PROJECT_ROOT/.context/working" 2>/dev/null || true
                {
                    echo "- timestamp: '$(date -u +%Y-%m-%dT%H:%M:%SZ)'"
                    echo "  task: '${_cr_task}'"
                    echo "  flag: '${_cr_route}'"
                    echo "  caller: 'check-active-task:closed-record'"
                    echo "  file: '$(printf '%s' "$FILE_PATH" | tr -d "'")'"
                } >> "$PROJECT_ROOT/.context/working/.gate-bypass-log.yaml" 2>/dev/null || true
                echo "NOTE: $_cr_task is a closed record — allowing via $_cr_route (T-4285). Logged." >&2
                exit 0
            fi
            echo "" >&2
            echo "BLOCKED: $FILE_PATH is the closed record of ${_cr_task:-a completed task}." >&2
            echo "" >&2
            echo "A write under .tasks/completed/ is judged by that task, not by focus, and" >&2
            echo "${_cr_task:-the task} is closed. Routes:" >&2
            echo "  1. Append a dated entry to its ## Updates section with the Edit tool:" >&2
            echo "     old_string = the last lines of ## Updates, new_string = the same text" >&2
            echo "     followed by your entry (no new '## ' heading). Allowed and logged." >&2
            echo "  2. For any other change, ask the operator; FW_ALLOW_CLOSED_RECORD_EDIT=1" >&2
            echo "     set on the Claude process (not a command prefix) allows it, logged Tier-2." >&2
            echo "" >&2
            echo "Policy: T-4285 (closed-record gate, 832 OBS-437)" >&2
            exit 2
        fi
        ;;
esac

# T-4639: .git/config, info/attributes and hooks/ are executable configuration,
# not bookkeeping. A tool write there can name a diff driver, textconv,
# core.fsmonitor, core.pager or core.hooksPath that a later allowlisted
# "read-only" git diff/status/log then runs. So these paths are NOT exempt: they
# need a task like source does, and when the gate allows one, a newly set
# exec-capable key is flagged and logged. The framework itself never writes them
# through Write/Edit (hook install and git config are shell writes). Matched on
# the normalised path so .git//config or .git/hooks/../config cannot slip into
# the exempt .git/* arm below.
_git_exec_path=""
if [ -n "$FILE_PATH" ]; then
    _fp_norm=$(python3 -c 'import os,sys; print(os.path.normpath(sys.argv[1]))' "$FILE_PATH" 2>/dev/null || printf '%s' "$FILE_PATH")
    case "$_fp_norm" in
        "$PROJECT_ROOT"/.git/config|"$PROJECT_ROOT"/.git/config.worktree|\
        "$PROJECT_ROOT"/.git/worktrees/*/config|"$PROJECT_ROOT"/.git/worktrees/*/config.worktree|\
        "$PROJECT_ROOT"/.git/modules/*/config|"$PROJECT_ROOT"/.git/modules/*/hooks/*|\
        "$PROJECT_ROOT"/.git/info/attributes|"$PROJECT_ROOT"/.git/hooks/*)
            _git_exec_path="$_fp_norm" ;;
    esac
fi
if [ -n "$_git_exec_path" ] && [ "${_FW_GIT_EXEC_INNER:-0}" != 1 ]; then
    # Let the whole task gate below decide (re-run with the exemption withheld),
    # then flag only a write it allowed — a blocked write is not logged as done.
    echo "$INPUT" | _FW_GIT_EXEC_INNER=1 bash "${BASH_SOURCE[0]}"
    _gx_rc=$?
    if [ "$_gx_rc" -eq 0 ]; then
        _gx_flags=$(echo "$INPUT" | python3 -c '
import json, os, re, subprocess, sys, tempfile
path = sys.argv[1]
try:
    ti = json.load(sys.stdin).get("tool_input", {})
except Exception:
    ti = {}
try:
    before = open(path, encoding="utf-8", errors="replace").read()
except OSError:
    before = ""
after = before
if isinstance(ti.get("content"), str):
    after = ti["content"]
else:
    edits = ti.get("edits") if isinstance(ti.get("edits"), list) else [ti]
    for e in edits:
        old, new = e.get("old_string") or "", e.get("new_string") or ""
        if old:
            after = after.replace(old, new) if e.get("replace_all") else after.replace(old, new, 1)
        else:
            after = after + new
flags = []
if "/hooks/" in path:
    flags.append("hook script " + os.path.basename(path) + " (runs on git operations)")
elif path.endswith("/info/attributes"):
    old = set(before.splitlines())
    for line in after.splitlines():
        if line not in old and re.search(r"(^|\s)(diff|filter|merge)=\S", line):
            flags.append("attribute selects a driver: " + line.strip())
else:
    EXEC = re.compile(r"^(diff\..+\.(command|textconv)|diff\.external|core\.(fsmonitor|pager|hookspath|editor|sshcommand|askpass|gitproxy|alternaterefscommand)"
                      r"|pager\..+|filter\..+\.(clean|smudge|process)|merge\..+\.driver|gpg\.(.+\.)?program|credential\.(.+\.)?helper"
                      r"|include\.path|includeif\..+\.path|sequence\.editor|uploadpack\.packobjectshook|alias\..+)$")
    def entries(text):
        with tempfile.NamedTemporaryFile("w", suffix=".gitconfig", delete=False) as f:
            f.write(text)
        try:
            r = subprocess.run(["git", "config", "--no-includes", "-f", f.name, "--list"],
                               capture_output=True, text=True, timeout=10)
            return set(r.stdout.splitlines()) if r.returncode == 0 else None
        except Exception:
            return None
        finally:
            os.unlink(f.name)
    old, new = entries(before) or set(), entries(after)
    if new is None:
        flags.append("config not parseable by git config; exec-capable keys cannot be ruled out")
    else:
        for kv in sorted(new - old):
            key, _, val = kv.partition("=")
            if EXEC.match(key) and not (key.startswith("alias.") and not val.lstrip().startswith("!")):
                flags.append(kv)
print("\n".join(flags))
' "$_git_exec_path" 2>/dev/null || echo "inspection failed; exec-capable keys cannot be ruled out")
        if [ -n "$_gx_flags" ]; then
            echo "" >&2
            echo "WARNING (T-4639): this write to $_git_exec_path sets exec-capable git configuration:" >&2
            printf '%s\n' "$_gx_flags" | sed 's/^/  - /' >&2
            echo "A later git diff/status/log (allowlisted as read-only) can run it. Logged." >&2
            _gx_task=$({ grep -E '^current_task:' "$PROJECT_ROOT/.context/working/focus.yaml" 2>/dev/null || true; } | head -1 | awk '{print $2}')
            mkdir -p "$PROJECT_ROOT/.context/working" 2>/dev/null || true
            {
                echo "- timestamp: '$(date -u +%Y-%m-%dT%H:%M:%SZ)'"
                echo "  task: '${_gx_task}'"
                echo "  flag: 'git-exec-config'"
                echo "  caller: 'check-active-task:git-exec-config'"
                echo "  file: '$(printf '%s' "$_git_exec_path" | tr -d "'")'"
                echo "  keys: '$(printf '%s' "$_gx_flags" | tr '\n' ';' | tr -d "'")'"
            } >> "$PROJECT_ROOT/.context/working/.gate-bypass-log.yaml" 2>/dev/null || true
        fi
    fi
    exit "$_gx_rc"
fi

# Exempt paths — framework operations that are part of task management itself
# Anchored to PROJECT_ROOT to prevent matching arbitrary paths (e.g., /root/.claude/)
case "$FILE_PATH" in
    "$PROJECT_ROOT"/.context/*|"$PROJECT_ROOT"/.tasks/*|"$PROJECT_ROOT"/.claude/*|"$PROJECT_ROOT"/.git/*)
        [ -n "$_git_exec_path" ] || exit 0   # T-4639: executable git config is judged below
        ;;
esac

# T-1431 / T-1274: Claude Code auto-memory writes to
# <home>/.claude/projects/<project>/memory/*.md — outside PROJECT_ROOT.
# Blocking these defeats the mechanism meant to prevent recurrence of
# problems, and does so exactly when it's most needed (mid-onboarding,
# before T-001-T-005 complete). Exempt the auto-memory directory
# globally, regardless of user prefix or task state.
case "$FILE_PATH" in
    */.claude/projects/*/memory/*|*/.gemini/antigravity-cli/brain/*)
        exit 0
        ;;
esac

# If no .context/ directory exists yet (fresh project), allow — bootstrap case
if [ ! -d "$PROJECT_ROOT/.context/working" ]; then
    exit 0
fi

# If no focus file exists: block if project is initialized, allow if bootstrap (T-002)
if [ ! -f "$FOCUS_FILE" ]; then
    if [ -f "$PROJECT_ROOT/.framework.yaml" ]; then
        # Project is initialized but governance not active — block
        echo "BLOCKED: Project initialized but session not active. Run '$(_emit_user_command "context init")' first." >&2
        exit 2
    fi
    # True bootstrap — no .framework.yaml yet, allow
    echo "Note: Context not initialized. Run '$(_emit_user_command "context init")' for task tracking." >&2
    exit 0
fi

# Read current task AND session stamp from focus.yaml.
# T-1858: emit one value per line and read with two separate reads.
# Earlier `print(f'{task} {session}')` + `read -r CURRENT_TASK FOCUS_SESSION`
# collapsed empty task + non-empty session into CURRENT_TASK under default IFS,
# producing misleading "Task <SESSION-ID> is not active" errors.
{ read -r CURRENT_TASK; read -r FOCUS_SESSION; } < <(python3 -c "
import yaml, sys
try:
    with open('$FOCUS_FILE') as f:
        data = yaml.safe_load(f)
    if not data:
        print('')
        print('')
    else:
        task = data.get('current_task', '') or ''
        if task == 'null': task = ''
        session = data.get('focus_session', '') or ''
        print(task)
        print(session)
except:
    print('')
    print('')
" 2>/dev/null)

# Read current session ID for comparison
CURRENT_SESSION=""
SESSION_FILE="$PROJECT_ROOT/.context/working/session.yaml"
# T-4820: compare the focus stamp against the session that lives beside it. In a
# linked worktree that borrows the main checkout's focus (lib/paths.sh
# fw_focus_file), the worktree's session.yaml is a stale tracked copy.
[ -f "$(dirname "$FOCUS_FILE")/session.yaml" ] && SESSION_FILE="$(dirname "$FOCUS_FILE")/session.yaml"
if [ -f "$SESSION_FILE" ]; then
    CURRENT_SESSION=$({ grep "^session_id:" "$SESSION_FILE" 2>/dev/null || true; } | head -1 | awk '{print $2}')
fi

# T-2054: post-completion commit deadlock. `--status work-completed` nulls
# focus.yaml current_task AND moves the task active/→completed/, so it can no
# longer be re-focused (G-013 requires the focused task in active/), yet its own
# completion file-move + episodic must still be committed (P-009 commit cadence).
# When focus is null, allow `git commit` so that checkpoint can land. Committing
# persists work already produced under the Write/Edit task gate — it is not new
# work — and the commit-msg hook still enforces P-002 (refuses a message lacking
# T-XXX). `--no-verify`/`-n` is excluded: it would skip that hook, so it falls
# through to the block below (a Tier-2 emergency needing explicit authorisation).
# This lives here, NOT in is_bash_safe_command, on purpose: when focus is NON-null
# git commit must still reach the focus-drift gate (T-1730) — a context-free
# allowlist entry would short-circuit that. `git add` (task-agnostic, no drift)
# stays in is_bash_safe_command.
#
# T-3221: the test is `is_commit_checkpoint_command`, NOT a substring match for
# the words. The predecessor asked whether the command CONTAINED "git commit"
# and so admitted `git commit -m "…" ; rm -rf …`, `… | tee f`, and even
# `somebinary --flag "please git commit this"` — an unknown binary let through
# because a quoted argument said the words. See safe-commands.sh for the
# measured matrix. The `--no-verify` exclusion and the write-pattern refusal now
# live inside that predicate, so this branch and the T-3179 one below cannot
# drift apart on either.
if [ -z "$CURRENT_TASK" ] && [ "$TOOL_NAME" = "Bash" ] && [ -n "$BASH_CMD" ]; then
    if type is_commit_checkpoint_command &>/dev/null && \
       is_commit_checkpoint_command "$BASH_CMD"; then
        echo "NOTE: no active task — allowing 'git commit' to checkpoint completed work (T-2054). commit-msg hook still enforces T-XXX." >&2
        exit 0
    fi
    # T-2880: the SINGLE consumption point for the fast path's safety verdict.
    # Reached only by a command that is safe-listed AND names a task — safety was
    # established above, attribution could not be (focus is null, so there is
    # nothing to be attributed to). This is what keeps T-2878 intact: after
    # `--status work-completed` nulls focus, `fw context add-learning --task T-X`
    # is exactly what the framework prescribes, and it must not deadlock.
    if [ "$SAFE_ALLOWED" = "1" ]; then
        echo "NOTE: no active task — allowing safe-listed '$(printf '%s' "$BASH_CMD" | head -c 60)' (T-2878). Drift not checked: focus is null." >&2
        exit 0
    fi
    # T-5112: with focus null, the close of a task that is ITSELF partial-complete
    # (status work-completed, file still in active/). Attribution is the named
    # task; nothing else is focused to drift from.
    if [ -n "$DRIFT_TARGET" ] && type is_task_close_command_for &>/dev/null && \
       is_task_close_command_for "$BASH_CMD" "$DRIFT_TARGET"; then
        _pc_file=$(find_task_file "$DRIFT_TARGET" active 2>/dev/null || true)
        if [ -n "$_pc_file" ] && grep -qE '^status:[[:space:]]*work-completed[[:space:]]*$' "$_pc_file" 2>/dev/null; then
            echo "NOTE: no active task — allowing the close of partial-complete $DRIFT_TARGET (T-5112); update-task.sh's gates decide." >&2
            exit 0
        fi
    fi
fi

# --- Workflow-management task class (T-3537) ---------------------------------
#
# A WM task satisfies the task gate — it IS a task, which is the whole point:
# selection and close-out are work, so they get a task rather than an exemption.
# What a WM task does NOT get is the ability to write source. That fence is what
# stops a standing task becoming a standing exemption, which is the rogue-action
# risk the gate exists to prevent, re-entering through the front door.
#
# Placed here, immediately before the null-focus block and BEFORE the session
# stamp and drift gates, because those reason about a task lifecycle a WM task
# deliberately does not have (it never closes, and it is not session-scoped).
if [ -n "$CURRENT_TASK" ]; then
    _wm_lib="${FRAMEWORK_ROOT:-$PROJECT_ROOT}/lib/wm_tasks.sh"
    if [ -f "$_wm_lib" ]; then
        # shellcheck disable=SC1090
        . "$_wm_lib"
        if fw_is_wm_task "$CURRENT_TASK"; then
            # Shape alone is not admission: an invented WM-742 must not mint
            # itself a standing exemption. Both the id and its file must exist.
            if ! fw_is_known_wm_task "$CURRENT_TASK" || [ -z "$(fw_find_wm_task "$CURRENT_TASK" "$PROJECT_ROOT")" ]; then
                echo "" >&2
                echo "BLOCKED: '$CURRENT_TASK' is not a workflow-management task this project ships." >&2
                echo "" >&2
                echo "Known: $FW_WM_IDS (files in .tasks/workflow/)." >&2
                echo "Adding another is an operator decision, not a convenience (T-3537)." >&2
                echo "Policy: P-002 / T-3537 (WM class admission)" >&2
                exit 2
            fi
            if ! fw_wm_write_allowed "${FILE_PATH:-}" "$PROJECT_ROOT"; then
                echo "" >&2
                echo "BLOCKED: $CURRENT_TASK is a workflow-management task — it cannot write source." >&2
                echo "" >&2
                echo "  fence:   $(fw_wm_fence "$CURRENT_TASK")" >&2
                echo "  wanted:  ${FILE_PATH:-(unknown)}" >&2
                echo "" >&2
                echo "WM tasks exist so selection, close-out and session lifecycle have a task" >&2
                echo "to run under — NOT so source can be edited without one. The moment the" >&2
                echo "work touches source it has stopped being workflow management." >&2
                echo "" >&2
                echo "To unblock:" >&2
                echo "  $(_emit_user_command "work-on '<what you are actually building>' --type build")" >&2
                echo "  $(_emit_user_command "work-on T-XXX")     (resume an existing task)" >&2
                echo "" >&2
                echo "Writes to .context/, .tasks/, .claude/ and .git/ are permitted here —" >&2
                echo "that is what workflow management legitimately records — except .git/config," >&2
                echo ".git/info/attributes and .git/hooks/, which are executable config (T-4639)." >&2
                echo "Policy: T-3537 (WM scope fence — enforced, not advisory)" >&2
                exit 2
            fi
            # Fence satisfied. A WM task never closes and is not session-scoped,
            # so the stamp, staleness and drift gates below do not apply to it.
            exit 0
        fi
    fi
fi

if [ -z "$CURRENT_TASK" ]; then
    echo "" >&2
    echo "BLOCKED: No active task. Framework rule: nothing gets done without a task." >&2
    # T-3645 (ported from 055 T-349): name where the gate looked, so a mis-resolved
    # root (e.g. a marker-bearing home after the cwd left the project) is visible.
    echo "  (project root: $PROJECT_ROOT; focus file: $FOCUS_FILE)" >&2
    echo "" >&2
    echo "To unblock:" >&2
    echo "  1. Create a task:  $(_emit_user_command "task create --name '...' --type build --start")" >&2
    echo "  2. Set focus:      $(_emit_user_command "context focus T-XXX")" >&2
    echo "  3. Workflow work?  $(_emit_user_command "context focus WM-001")   (selection/discovery)" >&2
    echo "                     $(_emit_user_command "context focus WM-002")   (close-out, trailing work)" >&2
    echo "                     $(_emit_user_command "context focus WM-003")   (session lifecycle)" >&2
    _bootstrap_shape_hint "${BASH_CMD:-}"
    _commit_shape_hint "${BASH_CMD:-}"
    echo "" >&2
    echo "$(_blocked_subject)" >&2
    echo "Policy: P-002 (Structural Enforcement Over Agent Discipline)" >&2
    exit 2
fi

# --- Session stamp validation (T-560) ---
# If focus was set in a PREVIOUS session, block and advise.
# This prevents stale focus from granting a free pass to new sessions.
if [ -n "$CURRENT_SESSION" ] && [ -n "$FOCUS_SESSION" ] && [ "$FOCUS_SESSION" != "$CURRENT_SESSION" ]; then
    # Look up task name for advisory
    STALE_TASK_NAME=""
    STALE_FILE=$(find_task_file "$CURRENT_TASK" active 2>/dev/null)
    if [ -n "$STALE_FILE" ]; then
        STALE_TASK_NAME=$({ grep "^name:" "$STALE_FILE" 2>/dev/null || true; } | head -1 | sed 's/name:[[:space:]]*//' | tr -d '"')
    fi

    echo "" >&2
    echo "══════════════════════════════════════════════════════════" >&2
    echo "  STALE FOCUS — Task From Previous Session" >&2
    echo "══════════════════════════════════════════════════════════" >&2
    echo "" >&2
    echo "  Previous task: $CURRENT_TASK" >&2
    [ -n "$STALE_TASK_NAME" ] && echo "  Name:          $STALE_TASK_NAME" >&2
    echo "  Set in session: $FOCUS_SESSION" >&2
    echo "  Current session: $CURRENT_SESSION" >&2
    echo "" >&2
    echo "  Focus was set in a previous session. To continue this task:" >&2
    echo "    $(_emit_user_command "work-on $CURRENT_TASK")" >&2
    echo "" >&2
    echo "  To start different work:" >&2
    echo "    $(_emit_user_command "work-on 'New task name' --type build")" >&2
    _bootstrap_shape_hint "${BASH_CMD:-}"
    echo "" >&2
    echo "  $(_blocked_subject)" >&2
    echo "  Policy: T-560 (Session-Stamped Focus Enforcement)" >&2
    echo "══════════════════════════════════════════════════════════" >&2
    echo "" >&2
    exit 2
fi

# --- Agent-control detection (T-1739) -------------------------------------
# Multi-signal helper: returns true if any indicator suggests we're under
# agent (Claude Code, etc.) control. Witnessed T-1738 commit: CLAUDECODE was
# unset in the actual PreToolUse env even though the parent shell had it.
# Single-signal CLAUDECODE check would silently degrade the drift gate.
#
# Signals (in preference order — most reliable first):
#   1. CLAUDECODE=1            — Claude Code's documented contract
#   2. AI_AGENT non-empty      — broader agent-runtime convention
# We deliberately do NOT use stdin-shape (TOOL_NAME extracted) as a signal
# because tests/dev environments legitimately pipe JSON to the script and
# would degrade to blocking. If both env vars get stripped by the host
# runtime, the advisory log entry surfaces it via .gate-bypass-log.yaml.
# (Defined above the exempt-path check — T-4285's closed-record gate uses it there.)

# --- Focus-target drift detection (T-1730, closes G3 from T-1729 meta-RCA) ---
# When a Bash command targets a specific task that differs from the focused task,
# block under agent control with --switch-focus override (logged).
# Only inspects fw task update / fw context add-* --task / git commit -m "T-X: ...".
# Does NOT gate fw work-on / fw context focus / fw inception decide / fw task review|show
# (those are intentional state transitions or read-only).
if [ "$TOOL_NAME" = "Bash" ] && [ -n "$BASH_CMD" ] && [ -n "$CURRENT_TASK" ]; then
    # T-2880: consume the hoisted result rather than re-deriving it. The three
    # patterns and their residual-limit notes now live in one place
    # (_fw_extract_drift_target, top of file) so the fast-path test and the gate
    # cannot disagree about what counts as naming a task.
    TARGET_TASK="$DRIFT_TARGET"

    # T-4182 (832 OBS-375): the closure commit of a JUST-completed task. The
    # T-2054 exemption covers null focus and T-3179 covers work-completed focus;
    # neither covers focus already sitting on another active task, so the
    # task's own closure commit (moved task file, episodic) was refused with
    # only Tier-2 remedies on offer. Narrow on three counts: the command must be
    # a plain commit checkpoint (is_commit_checkpoint_command — no write
    # pattern, no --no-verify, so the commit-msg hook still enforces P-002),
    # the target must be in completed/, and its date_finished must lie inside
    # the grace window. An old or undated target still blocks, as does every
    # non-commit drift shape. Not logged as a bypass: it is no bypass.
    _t4182_grace_secs=3600
    _t4182_closure=0
    if [ -n "$TARGET_TASK" ] && [ "$TARGET_TASK" != "$CURRENT_TASK" ] \
       && type is_commit_checkpoint_command &>/dev/null \
       && is_commit_checkpoint_command "$BASH_CMD"; then
        _t4182_file=$(find_task_file "$TARGET_TASK" completed)
        if [ -n "$_t4182_file" ]; then
            # T-5118: the later of date_finished and date_finalised. A partial-complete
            # task is finalised (moved to completed/) long after its first transition
            # set date_finished; its closure commit belongs to the finalisation.
            _t4182_epoch=""
            for _t4182_key in date_finished date_finalised; do
                _t4182_fin=$({ grep -m1 "^${_t4182_key}:" "$_t4182_file" 2>/dev/null || true; } \
                    | sed "s/^${_t4182_key}:[[:space:]]*//; s/[\"']//g; s/[[:space:]]*$//")
                [ -n "$_t4182_fin" ] || continue
                _t4182_e=$(date -u -d "$_t4182_fin" +%s 2>/dev/null || true)
                [ -n "$_t4182_e" ] || continue
                if [ -z "$_t4182_epoch" ] || [ "$_t4182_e" -gt "$_t4182_epoch" ]; then
                    _t4182_epoch="$_t4182_e"
                fi
            done
            if [ -n "$_t4182_epoch" ]; then
                _t4182_age=$(( $(date -u +%s) - _t4182_epoch ))
                if [ "$_t4182_age" -ge -300 ] && [ "$_t4182_age" -le "$_t4182_grace_secs" ]; then
                    _t4182_closure=1
                fi
            fi
        fi
    fi
    if [ "$_t4182_closure" = "1" ]; then
        echo "NOTE: $TARGET_TASK completed $(( _t4182_age / 60 ))m ago — allowing its closure commit while focus is $CURRENT_TASK (T-4182). commit-msg hook still enforces T-XXX." >&2
        TARGET_TASK=""
    fi

    # If a target was identified and differs from focused task: drift
    if [ -n "$TARGET_TASK" ] && [ "$TARGET_TASK" != "$CURRENT_TASK" ]; then
        # T-1890: two bypass mechanisms.
        # (a) --switch-focus flag in BASH_CMD — works for fw commands whose
        #     downstream parsers accept the no-op token (update-task.sh,
        #     agents/context/lib/{learning,pattern,decision}.sh).
        # (b) FW_SWITCH_FOCUS=1 env-var prefix — works universally including
        #     `git commit ... T-X: ...` (git rejects unknown flags so the
        #     flag mechanism fundamentally can't cover that pattern).
        _bypass_mechanism=""
        if [[ "$BASH_CMD" =~ (^|[[:space:]])--switch-focus([[:space:]]|=|$) ]]; then
            _bypass_mechanism="--switch-focus"
        elif [[ "$BASH_CMD" =~ (^|[[:space:]])FW_SWITCH_FOCUS=1([[:space:]]|$) ]]; then
            _bypass_mechanism="FW_SWITCH_FOCUS=1"
        fi
        if [ -n "$_bypass_mechanism" ]; then
            BYPASS_LOG="$PROJECT_ROOT/.context/working/.gate-bypass-log.yaml"
            mkdir -p "$(dirname "$BYPASS_LOG")"
            # T-1861: escape embedded single quotes per YAML single-quoted-scalar rule.
            _t1861_esc_task="${CURRENT_TASK//\'/\'\'}"
            _t1861_esc_target="${TARGET_TASK//\'/\'\'}"
            {
                echo "- timestamp: '$(date -u +%Y-%m-%dT%H:%M:%SZ)'"
                echo "  task: '$_t1861_esc_task'"
                echo "  flag: '$_bypass_mechanism'"
                echo "  caller: 'check-active-task focus-drift'"
                echo "  target: '$_t1861_esc_target'"
                # T-3412: head -c 200 truncates on a raw BYTE offset, which can split
                # a multi-byte UTF-8 sequence (e.g. a smart quote in a commit -m
                # message) in half and corrupt this file's YAML parse. Re-decode with
                # errors="ignore" so an incomplete trailing sequence is dropped, not kept.
                echo "  command: '$(printf '%s' "$BASH_CMD" | head -c 200 | python3 -c 'import sys; sys.stdout.write(sys.stdin.buffer.read().decode("utf-8", "ignore"))' 2>/dev/null | tr -d "'")'"
            } >> "$BYPASS_LOG" 2>/dev/null || true
            echo "NOTE: focus-drift override ($_bypass_mechanism) — target $TARGET_TASK ≠ focus $CURRENT_TASK. Logged." >&2
        elif _under_agent_control; then
            echo "" >&2
            echo "══════════════════════════════════════════════════════════" >&2
            echo "  FOCUS-DRIFT — Action targets a different task" >&2
            echo "══════════════════════════════════════════════════════════" >&2
            echo "" >&2
            echo "  Current focus: $CURRENT_TASK" >&2
            echo "  Action target: $TARGET_TASK" >&2
            echo "" >&2
            echo "  Framework rule: actions on a task should run with focus on" >&2
            echo "  that task. To proceed, either:" >&2
            echo "" >&2
            # T-2875: only offer "switch focus" when focus CAN actually point there.
            #
            # T-2874 made `fw context focus` refuse a completed task id, so for a
            # completed target this remedy is a command the framework itself refuses —
            # the agent follows the instruction, gets a second refusal, and has to find
            # options 2/3 unaided. The completed target is the COMMON case here: the
            # usual trigger is a follow-up commit attributed to a task that just closed.
            #
            # Not a T-2874 regression. Before T-2874 this remedy appeared to work (exit
            # 0) and then deadlocked every later gated call on "Task X is not active";
            # T-2874 changed it from silently broken to loudly broken. Both wrong, only
            # the second visible.
            #
            # NO REOPEN COMMAND IS OFFERED, deliberately. `fw task update <id> --status
            # started-work` does not move a file from completed/ back to active/ — no
            # such move exists in update-task.sh — so focus would refuse it again. That
            # would be a second dead remedy replacing the first, which is the whole
            # defect. Only mechanisms verified to work are named (L-399 / T-1890).
            #
            # The completed branch prints "2." and "3." with no "1." — deliberate, do not
            # renumber. The digits identify MECHANISMS, not positions: option 3 is
            # FW_SWITCH_FOCUS=1 in both branches, in the bypass log, and in every prior
            # session transcript. Renumbering to 1./2. here would make "option 2" mean
            # --switch-focus in one branch and FW_SWITCH_FOCUS=1 in the other.
            if [ -n "$(find_task_file "$TARGET_TASK" active)" ]; then
                echo "    1. Switch focus first:" >&2
                echo "       $(_emit_user_command "context focus $TARGET_TASK")" >&2
                echo "" >&2
            else
                echo "    ($TARGET_TASK is not active, so focus cannot point at it —" >&2
                echo "     'context focus' would refuse it. Use 2 or 3 below; the" >&2
                echo "     action stays attributed to $TARGET_TASK either way.)" >&2
                echo "    (A plain 'git commit' for a task completed within the last" >&2
                echo "     $(( _t4182_grace_secs / 60 )) minutes passes without a bypass — T-4182 closure" >&2
                echo "     commit. This one is outside that window, not a plain commit," >&2
                echo "     or not a commit at all.)" >&2
                echo "" >&2
            fi
            echo "    2. Append --switch-focus to a fw command (logged Tier 2)." >&2
            echo "       Works for: fw task update, fw context add-*." >&2
            echo "" >&2
            echo "    3. Prefix FW_SWITCH_FOCUS=1 to any command (logged Tier 2)." >&2
            echo "       Works universally including git commit (where git rejects" >&2
            echo "       unknown flags). Use this when option 2 isn't accepted." >&2
            echo "" >&2
            echo "  Attempting to run: $(echo "$BASH_CMD" | head -c 120)" >&2
            echo "  Policy: T-1730 (Focus-Target Drift Gate, closes G3 from T-1729)" >&2
            echo "  Bypass-mechanism contract: T-1890 (flag + env-var dual path)" >&2
            echo "══════════════════════════════════════════════════════════" >&2
            echo "" >&2
            exit 2
        else
            # No agent-control signal — advisory only (test/dev shell)
            echo "NOTE: focus-drift detected: target $TARGET_TASK ≠ focus $CURRENT_TASK. (Not blocking — no agent-control signal: CLAUDECODE/AI_AGENT/TOOL_NAME all empty.)" >&2
        fi
    fi
fi

# Verify task is actually active (not completed/archived) — G-013
ACTIVE_FILE=$(find_task_file "$CURRENT_TASK" active)
if [ -z "$ACTIVE_FILE" ]; then
    echo "" >&2
    echo "BLOCKED: Task $CURRENT_TASK is not active (may be completed or missing)." >&2
    echo "" >&2
    echo "To unblock:" >&2
    echo "  $(_emit_user_command "work-on T-XXX")   (resume an active task)" >&2
    echo "  $(_emit_user_command "work-on 'name'")  (create a new task)" >&2
    _bootstrap_shape_hint "${BASH_CMD:-}"
    echo "" >&2
    echo "$(_blocked_subject)" >&2
    echo "Policy: P-002 (Structural Enforcement Over Agent Discipline)" >&2
    exit 2
fi

# --- Status validation (T-354) ---
# Task file exists in active/ but may be captured (not started) or work-completed
# (partial-complete). Only started-work and issues are workable statuses.
TASK_STATUS=$({ grep "^status:" "$ACTIVE_FILE" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//')
case "$TASK_STATUS" in
    started-work|issues)
        # Workable statuses — allow
        ;;
    captured)
        echo "" >&2
        echo "BLOCKED: Task $CURRENT_TASK has status 'captured' (work not started)." >&2
        echo "" >&2
        echo "To unblock:" >&2
        echo "  $(_emit_user_command "work-on $CURRENT_TASK")   (sets status to started-work)" >&2
        _bootstrap_shape_hint "${BASH_CMD:-}"
        echo "" >&2
        echo "$(_blocked_subject)" >&2
        echo "Policy: P-002 (Task must be started before modifying files)" >&2
        exit 2
        ;;
    work-completed)
        # T-3179: partial-complete commit deadlock — the residual half of T-2054.
        #
        # T-2054 (line ~506) allows `git commit` when focus is NULL, which is the
        # state a FULLY completed task leaves behind (moved active/→completed/,
        # focus nulled). A PARTIAL-complete task never reaches that state: an
        # unchecked ### Human AC flips status to work-completed while the file
        # STAYS in active/ and focus keeps pointing at it. So CURRENT_TASK is
        # non-empty, control arrives here, and the agent's own verified work
        # cannot be committed under its own task ID.
        #
        # That is the common case, not an edge one: every build task touching a
        # render surface ends in partial-complete BY DESIGN (P-013), so the
        # deadlock fires on exactly the tasks the framework steers there.
        #
        # The allowance is the same trade T-2054 already made, for the same
        # reason: the work being committed was produced under the Write/Edit task
        # gate — this is a checkpoint, not new work — and the commit-msg hook
        # still refuses a message lacking T-XXX, so P-002's actual purpose
        # (traceability) is preserved. The status quo is what LOSES traceability:
        # the block's own advice is to focus a different task, which attributes
        # this task's commit to another one.
        #
        # Safe to `exit 0` here: the focus-drift gate (T-1730, line ~605) has
        # already run, so `git commit -m "T-B: …"` while T-A is focused is still
        # blocked upstream. `--no-verify`/`-n` is excluded — it would skip the
        # commit-msg hook that makes this allowance sound, so it falls through to
        # the block below as a Tier-2 action needing explicit authorisation.
        # T-3221: same predicate as the T-2054 branch above — one definition, so
        # the two exemptions cannot drift. It is what makes the block message
        # below ("write patterns void the allowance") true rather than aspirational.
        if [ "$TOOL_NAME" = "Bash" ] && [ -n "$BASH_CMD" ] && \
           type is_commit_checkpoint_command &>/dev/null && \
           is_commit_checkpoint_command "$BASH_CMD"; then
            echo "NOTE: $CURRENT_TASK is work-completed (partial-complete) — allowing 'git commit' to checkpoint its own verified work (T-3179). commit-msg hook still enforces T-XXX; drift gate already passed." >&2
            exit 0
        fi

        # T-5112: the close itself. Re-running `fw task update <id> --status
        # work-completed` is how a green reviewer verdict is applied to a
        # partial-complete task; refusing it left the operator as the only
        # closer. Exactly that command for THIS task (see
        # is_task_close_command_for) — update-task.sh's own gates decide.
        if [ "$TOOL_NAME" = "Bash" ] && [ -n "$BASH_CMD" ] && \
           type is_task_close_command_for &>/dev/null && \
           is_task_close_command_for "$BASH_CMD" "$CURRENT_TASK"; then
            echo "NOTE: $CURRENT_TASK is partial-complete — allowing its close command (T-5112); update-task.sh's gates decide." >&2
            exit 0
        fi

        # T-3174 AC5: graduated escape for a further EDIT on a partial-complete
        # task — the residual half T-3179 did not cover. T-3179 unblocked
        # `git commit`; nothing unblocks a Write/Edit/other-Bash-write when the
        # reviewer or human found something and the task needs one more pass
        # while it stays partial-complete. The block message below used to name
        # `fw work-on T-XXX` as the remedy — that transition does not exist
        # (status-transitions.yaml has NO outgoing edge from work-completed, see
        # `## Context`), so the only escape was FW_SAFE_MODE=1, which disables
        # the ENTIRE task gate rather than authorising this one action.
        #
        # Same shape as the T-1890 focus-drift bypass: env-var form because it
        # must work for `git commit` too (git rejects unknown flags), Tier-2
        # logged so the authorisation is auditable rather than silent.
        #
        # T-3570: the variable is read from the hook's environment AND from the
        # command string. An agent's Bash call reaches this hook as a string, so
        # the env read alone made the prefix below — the form this block's own
        # message prescribes — inert for every agent, while the T-3174 tests,
        # which set it on the hook process, stayed green. Matched as a whole
        # token exactly as FW_SWITCH_FOCUS is (line ~736), so a mention inside
        # an argument does not authorise.
        _pc_edit_ok=0
        if [ "${FW_ALLOW_PARTIAL_COMPLETE_EDIT:-0}" = "1" ]; then
            _pc_edit_ok=1
        elif [ "$TOOL_NAME" = "Bash" ] && \
             [[ "${BASH_CMD:-}" =~ (^|[[:space:]])FW_ALLOW_PARTIAL_COMPLETE_EDIT=1([[:space:]]|$) ]]; then
            _pc_edit_ok=1
        fi
        if [ "$_pc_edit_ok" = "1" ]; then
            LOG_DIR="$PROJECT_ROOT/.context/working"
            mkdir -p "$LOG_DIR" 2>/dev/null || true
            LOG_FILE="$LOG_DIR/.gate-bypass-log.yaml"
            _ts=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
            {
                echo "- timestamp: '$_ts'"
                echo "  task: '$CURRENT_TASK'"
                echo "  flag: 'FW_ALLOW_PARTIAL_COMPLETE_EDIT'"
                echo "  caller: 'check-active-task:partial-complete-edit'"
                if [ -n "${BASH_CMD:-}" ]; then
                    # T-3412: see the matching comment at the focus-drift logger above —
                    # same fixed-byte-truncation corruption, same fix.
                    echo "  command: '$(printf '%s' "$BASH_CMD" | head -c 200 | python3 -c 'import sys; sys.stdout.write(sys.stdin.buffer.read().decode("utf-8", "ignore"))' 2>/dev/null | tr -d "'")'"
                else
                    echo "  file: '${FILE_PATH:-}'"
                fi
            } >> "$LOG_FILE" 2>/dev/null || true
            echo "NOTE: $CURRENT_TASK is work-completed (partial-complete) — allowing edit via FW_ALLOW_PARTIAL_COMPLETE_EDIT=1 (T-3174). Logged Tier-2." >&2
            exit 0
        fi

        echo "" >&2
        echo "BLOCKED: Task $CURRENT_TASK has status 'work-completed'." >&2
        echo "" >&2
        echo "Note: 'git commit' IS allowed here (T-3179) — a partial-complete task" >&2
        echo "may always checkpoint its own verified work under its own ID. If you" >&2
        echo "were trying to commit, drop the redirect/heredoc from the line and" >&2
        echo "run the commit bare; write patterns void the allowance." >&2
        echo "" >&2
        echo "To make ANOTHER EDIT on THIS task while it stays partial-complete" >&2
        echo "(Tier-2, logged). Note: '$(_emit_user_command "work-on $CURRENT_TASK")' will NOT" >&2
        echo "work here — status-transitions.yaml has no outgoing edge from" >&2
        echo "work-completed, so that command exits 1 with 'Invalid transition'." >&2
        echo "  FW_ALLOW_PARTIAL_COMPLETE_EDIT=1 <command>" >&2
        echo "" >&2
        echo "To work on something else instead:" >&2
        echo "  $(_emit_user_command "work-on T-XXX")   (resume a DIFFERENT active task)" >&2
        echo "  $(_emit_user_command "work-on 'name'")  (create a new task)" >&2
        _bootstrap_shape_hint "${BASH_CMD:-}"
        echo "" >&2
        echo "$(_blocked_subject)" >&2
        echo "Policy: P-002 (Cannot modify files under a completed task) / T-3174 (graduated bypass)" >&2
        exit 2
        ;;
    "")
        # Legacy task without status field — warn but allow
        echo "NOTE: Task $CURRENT_TASK has no status field in task file." >&2
        ;;
esac

# --- Onboarding gate (T-535) ---
# If incomplete onboarding tasks exist, only allow work on onboarding tasks.
# Detection: tasks with tags containing "onboarding" in .tasks/active/.
# Fast path: .context/working/.onboarding-complete marker means all done.
#
# T-2815: owner:human onboarding tasks are exempt from the block. An agent
# session can never satisfy fw inception decide (blocked under CLAUDECODE=1,
# T-1259/T-1260) nor tick a ### Human AC — so an owner:human task in this set
# is a structural deadlock, not a checklist item. "readable but never
# blocking": the task still exists, still carries the onboarding tag, still
# shows up in `fw task list --tag onboarding` / `fw onboarding status` — it
# just doesn't gate the agent's other work. The complementary case (an
# onboarding task claiming owner:agent that is still agent-unresolvable) is
# refused at write-time by check-onboarding-gate.py so this exemption cannot
# be used to smuggle a real deadlock past the scan.
ONBOARDING_MARKER="$PROJECT_ROOT/.context/working/.onboarding-complete"
if [ ! -f "$ONBOARDING_MARKER" ]; then
    # Check if any active tasks have onboarding tag and are not completed
    INCOMPLETE_ONBOARDING=""
    for tf in "$PROJECT_ROOT"/.tasks/active/T-*.md; do
        [ -f "$tf" ] || continue
        # T-2881: element-wise, not substring. The prior form was
        # `grep -q '^tags:.*onboarding'`, which matched inside
        # `arc:onboarding-curriculum` — so every task tagged into the
        # onboarding-curriculum ARC counted as a member of the gated onboarding
        # SET, and its mere existence in active/ blocked all other work. Sibling
        # of the same conflation in check-onboarding-gate.py:has_onboarding_tag;
        # both call sites are fixed together per L-399 producer/consumer parity,
        # because a task refused by one and admitted by the other is worse than
        # either behaviour alone.
        #
        # Latent rather than observed HERE only because `.onboarding-complete`
        # short-circuits the whole block on this repo. In a project without that
        # marker it fires, and the block message names onboarding tasks the
        # operator does not have.
        if grep -qE '^tags:[[:space:]]*\[?([^]]*,)?[[:space:]]*onboarding[[:space:]]*(,|\]|$)' <<<"$(head -20 "$tf" 2>/dev/null)" 2>/dev/null; then  # T-4921
            tf_owner=$({ grep "^owner:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/owner:[[:space:]]*//')
            [ "$tf_owner" = "human" ] && continue
            tf_status=$({ grep "^status:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//')
            if [ "$tf_status" != "work-completed" ]; then
                tf_id=$({ grep "^id:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/id:[[:space:]]*//')
                tf_name=$({ grep "^name:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/name:[[:space:]]*//' | tr -d '"')
                INCOMPLETE_ONBOARDING="${INCOMPLETE_ONBOARDING}  ${tf_id}: ${tf_name} (${tf_status})\n"
            fi
        fi
    done

    if [ -n "$INCOMPLETE_ONBOARDING" ]; then
        # Check if current task is an onboarding task
        CURRENT_IS_ONBOARDING=false
        if [ -n "$ACTIVE_FILE" ] && grep -q '^tags:.*onboarding' <<<"$(head -20 "$ACTIVE_FILE" 2>/dev/null)" 2>/dev/null; then  # T-4921
            CURRENT_IS_ONBOARDING=true
        fi

        if [ "$CURRENT_IS_ONBOARDING" = false ]; then
            echo "" >&2
            echo "BLOCKED: Onboarding tasks incomplete. Complete setup before starting other work." >&2
            echo "" >&2
            echo "Remaining onboarding tasks:" >&2
            echo -e "$INCOMPLETE_ONBOARDING" >&2
            echo "To work on onboarding:" >&2
            echo "  $(_emit_user_command "work-on T-001")" >&2
            echo "" >&2
            echo "To skip onboarding (not recommended):" >&2
            echo "  $(_emit_user_command "onboarding skip")" >&2
            _bootstrap_shape_hint "${BASH_CMD:-}"
            echo "" >&2
            echo "$(_blocked_subject)" >&2
            echo "Policy: T-532 (Onboarding Enforcement Gate)" >&2
            exit 2
        fi
    else
        # All onboarding tasks done (or none exist) — write marker for fast path
        mkdir -p "$(dirname "$ONBOARDING_MARKER")"
        echo "completed: $(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$ONBOARDING_MARKER"
    fi
fi

# --- Inception awareness ---
# If the active task is inception type with no decision, warn (don't block)
# ACTIVE_FILE already resolved above
if [ -n "$ACTIVE_FILE" ] && grep -q "^workflow_type: inception" "$ACTIVE_FILE" 2>/dev/null; then
    if ! grep -q '^\*\*Decision\*\*: \(GO\|NO-GO\|DEFER\)' "$ACTIVE_FILE" 2>/dev/null; then
        echo "NOTE: Active task $CURRENT_TASK is inception (no decision yet)." >&2
        echo "  Ensure you are doing exploration, not building." >&2
    fi
fi

# --- Inception Open Questions readiness gate (T-2194, G-067) ---
# Filing-time mirror of G-020 for inceptions: if the active inception has a
# ## Open Questions section but ZERO filed `- **IW-N:**` entries, source-file
# Write/Edit is blocked. The task file itself is `.tasks/*` exempt above, so
# the agent can still add questions to unblock. Grandfather: inceptions with
# no Open Questions section at all pass through (older inceptions pre-T-2190).
# Bypass: FW_ALLOW_INCEPTION_OPEN_QUESTIONS_DRIFT=1 (logged Tier-2).
if [ -n "$ACTIVE_FILE" ] && grep -q "^workflow_type: inception" "$ACTIVE_FILE" 2>/dev/null; then
    # Only check if the section exists at all (grandfather older inceptions)
    if grep -q "^## Open Questions" "$ACTIVE_FILE" 2>/dev/null; then
        # Extract Open Questions section content (between header and next ## heading)
        OQ_SECTION=$(awk '/^## Open Questions/{f=1; next} /^## /{f=0} f' "$ACTIVE_FILE" 2>/dev/null)
        # Strip HTML comments so the template guidance does not count.
        # T-2554: minimal match to first '-->' — tolerates '>' inside the comment.
        OQ_STRIPPED=$(echo "$OQ_SECTION" | sed -E 's/<!--([^-]|-[^-]|--[^>])*-->//g' | sed '/<!--/,/-->/d')
        # Count real IW-N entries
        HAS_IW=$(echo "$OQ_STRIPPED" | grep -cE '^\s*-\s*\*\*IW-[0-9]+:' 2>/dev/null || true)
        if [ "${HAS_IW:-0}" -eq 0 ]; then
            if [ "${FW_ALLOW_INCEPTION_OPEN_QUESTIONS_DRIFT:-0}" = "1" ]; then
                # Bypass — log Tier-2
                LOG_DIR="$PROJECT_ROOT/.context/working"
                mkdir -p "$LOG_DIR" 2>/dev/null || true
                LOG_FILE="$LOG_DIR/.gate-bypass-log.yaml"
                _ts=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
                {
                    echo "- timestamp: '$_ts'"
                    echo "  task: '$CURRENT_TASK'"
                    echo "  flag: 'FW_ALLOW_INCEPTION_OPEN_QUESTIONS_DRIFT'"
                    echo "  caller: 'check-active-task:inception-open-questions'"
                    echo "  file: '$FILE_PATH'"
                } >> "$LOG_FILE" 2>/dev/null || true
                echo "NOTE: Inception $CURRENT_TASK has no filed Open Questions; write allowed via FW_ALLOW_INCEPTION_OPEN_QUESTIONS_DRIFT=1 — logged." >&2
            else
                echo "" >&2
                echo "BLOCKED: Inception $CURRENT_TASK has '## Open Questions' but zero filed questions." >&2
                echo "" >&2
                echo "Filing-time mirror of G-020 — inception build-readiness." >&2
                echo "Inception work cannot edit source files until at least one Open Question is declared." >&2
                echo "" >&2
                echo "To unblock:" >&2
                echo "  1. Edit $CURRENT_TASK and add at least one entry under '## Open Questions':" >&2
                echo "       - **IW-1: <question text>**" >&2
                echo "         confidence: 0-3" >&2
                echo "         disposition: answered|deferred|dissolved   # filled later" >&2
                echo "         rationale: <one-line evidence>              # filled later" >&2
                echo "     Then create the research artifact docs/reports/${CURRENT_TASK}-<topic>.md" >&2
                echo "     (C-001) — this gate blocks it too, so the order is question first, artifact second." >&2
                echo "" >&2
                echo "  2. Or remove the '## Open Questions' section entirely (grandfathered)." >&2
                echo "" >&2
                echo "  3. Override (logged Tier 2):  FW_ALLOW_INCEPTION_OPEN_QUESTIONS_DRIFT=1 <command>" >&2
                echo "" >&2
                echo "$(_blocked_subject)" >&2
                echo "Policy: T-2194 / G-067 (Inception Open Questions readiness gate)" >&2
                echo "See: 050-Inceptions.md §Disposition Gate, CLAUDE.md §Inception Discipline" >&2
                exit 2
            fi
        fi
    fi
fi

# --- Build readiness gate (G-020, T-471) ---
# Build/refactor/test tasks must have real ACs before modifying source files.
# Placeholder ACs ([First criterion]) indicate the task was created from template
# but never scoped. This prevents building without acceptance criteria.
# Inception tasks have their own gate above; skip them here.
if [ -n "$ACTIVE_FILE" ]; then
    WORKFLOW_TYPE=$({ grep "^workflow_type:" "$ACTIVE_FILE" 2>/dev/null || true; } | head -1 | sed 's/workflow_type:[[:space:]]*//')
    case "$WORKFLOW_TYPE" in
        build|refactor|test|decommission)
            # T-3148: anchored, FIRST-WINS extraction (lib/section-extract.sh).
            # Replaces the old `/^## [^A]/` terminator, which was even LOOSER
            # than the sibling AC-gate sites — it failed to close the range on
            # any subsequent heading beginning "## A" (e.g. a hypothetical
            # "## Additional Notes"), which could silently fold that section's
            # content into the AC count.
            AC_SECTION=$(extract_ac_section "$ACTIVE_FILE")
            # T-2944: strip HTML comments before counting, exactly as the G-067
            # inception gate does at :700 in this same file. Without this, the two
            # illustrative `- [ ] [REVIEW]` / `- [ ] [REVIEWER]` examples inside the
            # shipped template's Human-guidance comment block count as real ACs — so
            # deleting the two placeholders, which is *literally what this gate's own
            # block message instructs*, clears both conditions below and leaves a
            # build task with ZERO acceptance criteria able to write source.
            # Measured against this hook before the fix: placeholders present → exit 2
            # (positive control), placeholders deleted → exit 0, write allowed.
            #
            # The strip is correct HERE and would be a defect in P-011's extractor
            # (T-2921, and 832's T-456 independently): this text is prose being
            # COUNTED, not commands being handed to eval. Same regex, opposite
            # correctness — the question is whether the span is discarded or executed.
            #
            # Reported by 832 as their T-453 (rail 564 §4), confirmed here by T-2943.
            # The count reproduced exactly; the severity did not. Their report said the
            # gate passes over zero ACs — the sharper statement is that the gate
            # instructs you into that state.
            AC_SECTION=$(echo "$AC_SECTION" | sed -E 's/<!--([^-]|-[^-]|--[^>])*-->//g' | sed '/<!--/,/-->/d')
            HAS_PLACEHOLDER=$(echo "$AC_SECTION" | grep -ciE '\[(First|Second|Third|Fourth|Fifth) criterion\]' 2>/dev/null || true)
            REAL_AC_COUNT=$(echo "$AC_SECTION" | grep -cE '^\s*-\s*\[[ x]\]' 2>/dev/null || true)
            if [ "${HAS_PLACEHOLDER:-0}" -gt 0 ] || [ "${REAL_AC_COUNT:-0}" -eq 0 ]; then
                # T-3299 (OBS-353): the remedies this block prints must be
                # executable FROM the blocked state. They were not — remedy 2
                # (`fw task update … --type inception`) fell through to this
                # very branch, because `update` is not a safe-listed task
                # sub-verb and nothing upstream admits it. The gate quoted its
                # own escape route back verbatim while refusing it, and an
                # agent whose only write surface was Bash had no legal move.
                #
                # Allow the metadata-only shapes here — and ONLY here, per the
                # single-consumption-point argument at :269 (a predicate one
                # site honours fails toward blocking if the site is missed).
                # The predicate is narrow by construction (see safe-commands.sh
                # is_task_metadata_update_command): one task id, only
                # type/horizon/status/reason flags, no write patterns, no
                # substitution, every chained clause independently safe. The
                # drift gate (T-1730) already ran above, so a metadata update
                # naming a task other than the focus never reaches this allow.
                # Downstream, update-task.sh accepts every admitted flag —
                # gate-allows/parser-rejects is the L-399 break this closes.
                if [ "$TOOL_NAME" = "Bash" ] && [ -n "${BASH_CMD:-}" ] && \
                   type is_task_metadata_update_command &>/dev/null && \
                   is_task_metadata_update_command "$BASH_CMD"; then
                    echo "NOTE: $CURRENT_TASK has placeholder/missing ACs (G-020) — allowing metadata-only 'fw task update' so the gate's own remedy is executable from the blocked state (T-3299)." >&2
                    exit 0
                fi

                # T-4334: one name for the rule, used by the title AND the Policy
                # label — they used to name two different things.
                G020_RULE="Build readiness gate"
                echo "" >&2
                echo "BLOCKED: Task $CURRENT_TASK is a $WORKFLOW_TYPE task with placeholder/missing ACs." >&2
                echo "" >&2
                echo "Build tasks require real acceptance criteria before editing source files." >&2
                echo "This prevents unscoped building. (G-020: $G020_RULE)" >&2
                echo "" >&2
                echo "To unblock:" >&2
                echo "  1. Edit the task file with the Write/Edit TOOL: replace the placeholder" >&2
                echo "     ACs with real ones. The task file (under .tasks/) is exempt for the" >&2
                echo "     Write/Edit tools. SHELL writes to it (sed -i, redirects, heredocs)" >&2
                echo "     stay blocked by design — the write scanner cannot prove a shell" >&2
                echo "     write's sole target is the task file (T-3299)." >&2
                echo "  2. Or change to inception (allowed from this blocked state):" >&2
                echo "     $(_emit_user_command "task update $CURRENT_TASK --type inception")" >&2
                echo "  3. Or shelve it (also allowed from here):" >&2
                echo "     $(_emit_user_command "task update $CURRENT_TASK --horizon later")" >&2
                _bootstrap_shape_hint "${BASH_CMD:-}"
                echo "" >&2
                echo "$(_blocked_subject)" >&2
                echo "Policy: G-020 ($G020_RULE) — origin: pickup messages bypassing scoping (T-469)" >&2
                exit 2
            fi
            ;;
    esac
fi

# --- Task context gate (T-4907) ---
# Operator 2026-10-29: tasks did not say why they exist — the reason sat in a one-line
# frontmatter description and ## Context was the template's empty comment. Every
# non-inception task must state Background / trigger, Problem / hypothesis, Goal and
# Expected outcome before source is edited under it ("a, before work starts"). Placed
# beside G-020 and with the same scope: task files themselves stay writable, which is
# the remedy. lib/task_context.py is the one decision point. Exit 1 = incomplete;
# any other result (no python3, unreadable file) lets the write through with a NOTE,
# so a broken helper can never lock every session out of the repo.
# Test-only opt-out: hook tests of OTHER gates use minimal fixture tasks with no
# ## Context; they export FW_TEST_SKIP_TASK_CONTEXT_GATE=1. Honoured only under bats
# (BATS_TEST_FILENAME set), so it does nothing in a real session.
if [ -n "$ACTIVE_FILE" ] && [ "${WORKFLOW_TYPE:-}" != "inception" ] && \
   [ -f "$FRAMEWORK_ROOT/lib/task_context.py" ] && \
   ! { [ "${FW_TEST_SKIP_TASK_CONTEXT_GATE:-0}" = "1" ] && [ -n "${BATS_TEST_FILENAME:-}" ]; }; then
    T4907_RC=0
    T4907_OUT=$(python3 -I "$FRAMEWORK_ROOT/lib/task_context.py" "$ACTIVE_FILE" 2>/dev/null) || T4907_RC=$?
    if [ "$T4907_RC" -eq 1 ]; then
        if [ "$TOOL_NAME" = "Bash" ] && [ -n "${BASH_CMD:-}" ] && \
           type is_task_metadata_update_command &>/dev/null && \
           is_task_metadata_update_command "$BASH_CMD"; then
            echo "NOTE: $CURRENT_TASK has no human-readable context (T-4907) — allowing metadata-only 'fw task update'." >&2
            exit 0
        fi
        T4907_MISSING="${T4907_OUT#missing: }"
        echo "" >&2
        echo "BLOCKED: Task $CURRENT_TASK has no human-readable context (missing: $T4907_MISSING)." >&2
        echo "" >&2
        echo "Every task must say why it exists before source is edited under it" >&2
        echo "(T-4907, operator ruling 2026-10-29: \"before work starts\")." >&2
        echo "" >&2
        echo "To unblock: edit the task file's ## Context with the Write/Edit TOOL (the task" >&2
        echo "file is exempt) and fill all four parts in plain language:" >&2
        echo "  **Background / trigger:** what happened, who reported it, evidence" >&2
        echo "  **Problem / hypothesis:** what we think is wrong and why" >&2
        echo "  **Goal:** what we are trying to achieve" >&2
        echo "  **Expected outcome:** what will be different when this is done" >&2
        echo "Or shelve it: $(_emit_user_command "task update $CURRENT_TASK --horizon later")" >&2
        echo "" >&2
        echo "$(_blocked_subject)" >&2
        echo "Policy: T-4907 (task context gate)" >&2
        exit 2
    elif [ "$T4907_RC" -ne 0 ]; then
        echo "NOTE: task context check for $CURRENT_TASK could not run (rc=$T4907_RC) — write allowed (T-4907)." >&2
    fi
fi

# --- Fabric awareness advisory (T-244) ---
# If the file is a registered fabric component with dependents, show a note.
# Advisory only — never blocks. Runs only for non-exempt paths.
if [ -n "$FILE_PATH" ] && [ -d "$FRAMEWORK_ROOT/.fabric/components" ]; then
    # Resolve relative path
    REL_PATH=$(realpath --relative-to="$PROJECT_ROOT" "$FILE_PATH" 2>/dev/null || echo "$FILE_PATH")
    # Quick count: how many other cards reference this file?
    DEP_COUNT=$(python3 -c "
import os, glob, re
root = '$PROJECT_ROOT'
rel = '$REL_PATH'
cards_dir = os.path.join(root, '.fabric', 'components')
# Find this file's card to get its id/name
comp_id = comp_name = ''
for card in glob.glob(os.path.join(cards_dir, '*.yaml')):
    with open(card) as f:
        text = f.read()
    if f'location: {rel}' in text or f'id: {rel}' in text:
        for line in text.split('\n'):
            if line.startswith('id: '): comp_id = line[4:].strip()
            if line.startswith('name: '): comp_name = line[6:].strip()
        break
if not comp_id:
    print(0)
else:
    # Count cards that reference this component
    count = 0
    patterns = [comp_id, comp_name, rel]
    for card in glob.glob(os.path.join(cards_dir, '*.yaml')):
        with open(card) as f:
            text = f.read()
        if f'id: {comp_id}' in text:
            continue  # skip self
        if any(f'target: {p}' in text or f'target: \"{p}\"' in text for p in patterns if p):
            count += 1
    print(count)
" 2>/dev/null || echo 0)
    if [ "$DEP_COUNT" -gt 0 ]; then
        echo "FABRIC: $REL_PATH has $DEP_COUNT downstream dependent(s). Consider: $(_emit_user_command "fabric blast-radius") after commit." >&2
    fi
fi

# Active task exists — allow
exit 0
