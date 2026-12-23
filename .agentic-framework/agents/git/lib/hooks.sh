#!/bin/bash
# Git Agent - Hook installation subcommand

# T-2852: the version of the commit-msg hook TEMPLATE in this file — i.e. the
# value written as `# VERSION=` into the heredoc below, and therefore the value
# that will be read back out of an installed hook on the next run.
#
# This is deliberately NOT `$VERSION` (agents/git/git.sh:19), which is the git
# agent's own version. Those were compared against each other for an unknown
# span: the template said 1.11, the agent said 1.6, so the equality at the
# "already installed" check could never hold, the fast path was unreachable, and
# every install-hooks call rewrote all four hooks while announcing a move from
# the installed marker to the agent's number — phrasing that reads as a
# downgrade and produced a confident, wrong bug report from a live onboarding
# run (/opt/001-test-install, 2026-08-07). The old wording is deliberately not
# reproduced here: a regression test greps this file for it, and quoting the
# string one claims to have removed is its own recurring mistake (T-2847).
#
# git.sh already carried a comment instructing whoever edits a template to keep
# the two in sync. It was correct and it was ignored across five marker bumps,
# which is why the guard is now a test (tests/unit/hook_version_marker_parity.bats)
# rather than a sixth sentence of prose.
#
# PL-078 still applies: when you change the CONTENT of any hook template below,
# bump this constant AND the `# VERSION=` literal in the commit-msg heredoc
# together, so consumers' next install-hooks redeploys all four.
COMMIT_MSG_HOOK_VERSION="1.25"

# T-2813: verify a hook actually landed by reading state back from disk,
# rather than trusting that the `cat`/`chmod` calls that wrote it didn't
# print an error. `cat > "$hook" << 'EOF'` fails silently at the redirect
# (e.g. hooks directory missing) *before* any command in the heredoc body
# runs, so neither a captured exit status nor the heredoc content itself
# is a reliable signal — only the resulting file is.
_verify_hook_written() {
    [ -f "$1" ] && [ -x "$1" ]
}

# T-4403 (T-3926): the framework owns only a MARKED BLOCK of each hook file, not
# the whole file. The whole file used to be compared and copied, so a line a
# consumer added was indistinguishable from drift and every `fw upgrade` erased it
# (832). The template runs in a subshell: its `exit 0` ends the block, not the
# hook, so consumer lines after the block run once the framework checks pass; a
# non-zero exit stops the hook. Only the block is compared and replaced.
_FW_HOOK_BEGIN="# >>> agentic-framework hook - managed by fw git install-hooks; edits inside this block are overwritten >>>"
_FW_HOOK_END="# <<< agentic-framework hook <<<"

# _fw_hook_block TEMPLATE — the marked block for a staged template.
_fw_hook_block() {
    printf '%s\n(\n' "$_FW_HOOK_BEGIN"
    sed '1{/^#!/d;}' "$1"
    printf '%s\n%s\n' ') || exit $?' "$_FW_HOOK_END"
}

# _fw_hook_marked FILE — true when FILE holds exactly one well-formed block.
_fw_hook_marked() {
    [ -f "$1" ] || return 1
    awk -v b="$_FW_HOOK_BEGIN" -v e="$_FW_HOOK_END" '
        $0 == b { nb++; if (ne) bad = 1 }
        $0 == e { ne++; if (!nb) bad = 1 }
        END { exit !(nb == 1 && ne == 1 && !bad) }' "$1"
}

# _fw_hook_installed_block FILE — the block as installed (empty if unmarked).
_fw_hook_installed_block() {
    _fw_hook_marked "$1" || return 0
    awk -v b="$_FW_HOOK_BEGIN" -v e="$_FW_HOOK_END" '
        $0 == b { inb = 1 } inb { print } $0 == e { inb = 0 }' "$1"
}

# T-4568: digests of every template body a pre-block install-hooks wrote verbatim
# (tools/gen-stock-hook-digests.sh). A stock old hook is recognised whole, so its
# own lines are never mistaken for project lines (they did not parse after the
# block, and the upgrade REFUSED a hook nobody had edited).
_FW_STOCK_HOOK_DIGESTS="$(dirname "${BASH_SOURCE[0]}")/stock-hook-digests.txt"

_fw_sha256() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum; else shasum -a 256; fi | cut -d' ' -f1
}

# _fw_hook_stock_prefix FILE — line count of the longest shipped template that
# FILE starts with, line for line (0 when none does).
_fw_hook_stock_prefix() {
    local file="$1" total n sha best=0
    [ -f "$_FW_STOCK_HOOK_DIGESTS" ] || { echo 0; return 0; }
    total=$(wc -l < "$file" | tr -d ' ')
    while read -r n sha; do
        case "$n" in ''|\#*) continue ;; esac
        { [ "$n" -le "$total" ] && [ "$n" -gt "$best" ]; } || continue
        [ "$(head -n "$n" "$file" | _fw_sha256)" = "$sha" ] && best=$n
    done < "$_FW_STOCK_HOOK_DIGESTS"
    echo "$best"
}

# _fw_hook_first_exit FILE — line number of FILE's first unconditional top-level
# `exit` (column 0, as every template writes its final `exit 0`), 0 when none.
# T-4569: nothing after it ever ran.
_fw_hook_first_exit() {
    awk '/^exit([[:space:]]|;|$)/ { print NR; found = 1; exit } END { if (!found) print 0 }' "$1"
}

# T-4678: every line of every pre-block template body (same generator). A line an
# old NON-stock hook shares with any of them is template residue, not a project line.
_FW_STOCK_HOOK_LINES="$(dirname "${BASH_SOURCE[0]}")/stock-hook-lines.txt"

# _fw_hook_chunks FILE — "<start> <end>" for each top-level command of FILE from
# line 2: the smallest run of lines that parses on its own (bash -n) and does not
# end in a continuation. An if...fi, a loop or a function is one chunk, so a
# project block is kept or dropped whole. A line that opens what nothing closes
# is a chunk alone (the merge then fails bash -n and is refused).
_fw_hook_chunks() {
    local -a L=()
    local line total s e
    while IFS= read -r line || [ -n "$line" ]; do L+=("$line"); done < "$1"
    total=${#L[@]}
    s=2
    while [ "$s" -le "$total" ]; do
        e=$s
        while :; do
            if [[ "${L[e-1]}" != *\\ ]] && printf '%s\n' "${L[@]:s-1:e-s+1}" | bash -n 2>/dev/null; then
                break
            fi
            [ "$e" -ge "$total" ] && { e=$s; break; }
            e=$((e + 1))
        done
        echo "$s $e"
        s=$((e + 1))
    done
}

# _fw_hook_compose INSTALLED BLOCK OUT — write the new hook to OUT: the block,
# with everything the installed file held outside it kept in place. An unmarked
# installed hook is migrated (backed up to INSTALLED.pre-fw-block first):
#   - a stock old framework hook (T-4568: a shipped template, per its digest) is
#     replaced whole; lines appended after it are kept, after the block;
#   - any other old framework hook keeps, after the block, each top-level command
#     holding a line no shipped template contains — whole (T-4678), so an
#     if...fi project block is never cut; template lines are never duplicated;
#   - a consumer's own sh/bash hook keeps its whole body, after the block;
#   - a hook in another language, or a merge that does not parse, is REFUSED:
#     the installed file is left as it is and the function returns 2.
# T-4515 (G-122): no line is ever commented out and no consumer hook is ever
# replaced by the block alone. T-4403 did both, and 832's two pre-commit gates
# stopped running for five hours while their marker text, still inside the
# comment, made their own check read "installed". A stale framework line that
# runs is loud; a consumer gate that silently stops is not.
_fw_hook_compose() {
    local installed="$1" block="$2" out="$3"
    if [ ! -s "$installed" ]; then
        { echo '#!/bin/bash'; cat "$block"; } > "$out"
        return 0
    fi
    if _fw_hook_marked "$installed"; then
        awk -v b="$_FW_HOOK_BEGIN" -v e="$_FW_HOOK_END" -v blk="$block" '
            $0 == b { while ((getline l < blk) > 0) print l; skip = 1; next }
            $0 == e { skip = 0; next }
            !skip { print }' "$installed" > "$out"
        return 0
    fi
    local name backup="$installed.pre-fw-block" kept="$out.kept" inert="$out.inert" first note="" stock dead
    name=$(basename "$installed")
    first=$(head -n 1 "$installed")
    stock=$(_fw_hook_stock_prefix "$installed")
    : > "$inert"
    if [ "$stock" -gt 0 ]; then
        # T-4568: a stock old framework hook, possibly with lines appended. The
        # template is replaced whole; only the appended lines are kept.
        awk -v s="$stock" 'NR > s { print NR "\t" NR "\t" $0 }' "$installed" > "$kept.n"
        awk '{ sub(/^[0-9]+\t[0-9]+\t/, "") } /[^[:space:]]/ { f = 1 } END { exit !f }' "$kept.n" || : > "$kept.n"
        note="appended to a stock framework hook — they now run after the framework checks pass"
    elif grep -qE 'Agentic Engineering Framework|agents/git/git\.sh install-hooks|^# [<>]{3} agentic-framework hook' "$installed"; then
        # An old framework hook that is not stock. A line in the current template
        # or in ANY shipped one (T-4678) is template residue; every other line is
        # the project's, kept ACTIVE (T-4515): a consumer gate must keep running.
        # Kept by whole top-level command (T-4678): a chunk holding one project
        # line is kept from its opening line through its matching close, even
        # where inner lines (`exit 1`, `fi`) coincide with template lines.
        _fw_hook_chunks "$installed" > "$kept.c"
        awk -v blk="$block" -v lines="$_FW_STOCK_HOOK_LINES" -v chunks="$kept.c" '
            BEGIN {
                while ((getline l < blk) > 0) t[l] = 1
                while ((getline l < lines) > 0) t[l] = 1
                while ((getline l < chunks) > 0) { split(l, c, " "); en[c[1]] = c[2] }
            }
            { L[NR] = $0 }
            END {
                for (s = 2; s in en; s = en[s] + 1) {
                    keep = 0
                    for (i = s; i <= en[s]; i++)
                        if (L[i] !~ /^[[:space:]]*$/ && !(L[i] in t) && L[i] !~ /^# [<>][<>][<>] agentic-framework hook/) keep = 1
                    if (keep) for (i = s; i <= en[s]; i++) print i "\t" s "\t" L[i]
                }
            }' "$installed" > "$kept.n"
        rm -f "$kept.c"
        note="still active — delete any that came from an older framework hook"
    elif [[ "$first" =~ ^#!(/usr)?/bin/(env[[:space:]]+)?(ba)?sh([[:space:]]|$) ]]; then
        tail -n +2 "$installed" > "$kept"
        note="unchanged — they now run after the framework checks pass"
    else
        rm -f "$kept" "$inert"
        echo -e "${RED}REFUSED: $name is not a shell script ($first) — it cannot be merged with the framework block, and replacing it would disable it. Left unchanged.${NC}" >&2
        echo "  Fix: call your hook from a shell $name, then re-run fw git install-hooks." >&2
        return 2
    fi
    if [ -f "$kept.n" ]; then
        # T-4569: keeping a line must keep whether it ran. A line after the old
        # hook's unconditional top-level exit never ran; kept ACTIVE below the
        # block it would start running on every commit. It stays inert.
        dead=$(_fw_hook_first_exit "$installed")
        # The line carries its chunk's start (T-4678): a block is inert or active whole.
        awk -F '\t' -v d="$dead" -v k="$kept" -v i="$inert" -v kl="$kept.l" '{
            n = $1; s = $2; sub(/^[0-9]+\t[0-9]+\t/, "")
            if (d > 0 && s > d) print > i; else { print > k; print "line " n ": " $0 > kl } }' "$kept.n"
        touch "$kept" "$kept.l"
        rm -f "$kept.n"
    else
        awk '{ print "line " NR + 1 ": " $0 }' "$kept" > "$kept.l"
    fi
    { echo '#!/bin/bash'; cat "$block"
      if [ -s "$kept" ]; then
          echo "# T-4515: project lines kept ACTIVE from the previous $name by fw git install-hooks ($note); original: $(basename "$backup")"
          cat "$kept"
      fi
      if [ -s "$inert" ]; then
          echo "# T-4569: project lines kept INERT from the previous $name by fw git install-hooks — they sat after its unconditional exit (line $dead) and never ran; uncomment any that should run; original: $(basename "$backup")"
          sed 's/^/# /' "$inert"
      fi; } > "$out"
    local perr
    if [ -s "$kept" ] && ! perr=$(bash -n "$out" 2>&1); then
        # T-4678: name the exact lines (numbered as in the installed hook) and the fix.
        echo -e "${RED}REFUSED: the lines of $name outside the framework template do not parse after the framework block — installing would disable them. $name left unchanged (its checks still run).${NC}" >&2
        echo "  Parser: $(echo "$perr" | head -1 | sed 's|^[^:]*: ||')" >&2
        echo "  Lines kept from $installed (by line number there):" >&2
        sed 's/^/    | /' "$kept.l" | head -40 >&2
        echo "  Fix: in $installed, close (or delete) the construct those lines open — every if/fi, do/done, case/esac, {/} must pair up within the project lines — or delete lines that came from an older framework hook; then re-run fw git install-hooks." >&2
        rm -f "$kept" "$kept.l" "$inert" "$out"
        return 2
    fi
    [ -s "$kept" ] || [ -s "$inert" ] || [ -z "$note" ] && cp -p "$installed" "$backup" 2>/dev/null
    [ -s "$kept" ] && echo -e "${YELLOW}$name: kept $(wc -l < "$kept") line(s) of the previous hook below the framework block ($note); previous file: $backup${NC}" >&2
    [ -s "$inert" ] && echo -e "${YELLOW}$name: kept $(wc -l < "$inert") line(s) commented out — they sat after the previous hook's unconditional exit (line $dead) and never ran; previous file: $backup${NC}" >&2
    rm -f "$kept" "$kept.l" "$inert"
    return 0
}

do_install_hooks() {
    local force=false
    local install_failed=false
    local -a failed_hooks=()

    while [[ $# -gt 0 ]]; do
        case $1 in
            --force|-f)
                force=true
                shift
                ;;
            -h|--help)
                show_hooks_help
                exit 0
                ;;
            *)
                echo -e "${RED}Unknown option: $1${NC}"
                exit 1
                ;;
        esac
    done

    check_git_repo

    local hooks_dir
    hooks_dir=$(resolve_git_hooks_dir) || {
        echo -e "${RED}ERROR: Could not resolve git hooks directory${NC}"
        exit 1
    }
    mkdir -p "$hooks_dir"
    # T-3998: every hook is first written to a STAGING dir, then compared byte for
    # byte with what is installed. The short-circuit used to trust the commit-msg
    # `# VERSION=` marker alone, so a hook whose content changed without a marker
    # bump never deployed: T-3821's pre-push fix (do not stamp a tracked VERSION)
    # sat undeployed here and the old hook rewrote VERSION on every push. The
    # marker is still written (and still reported), but content decides.
    local stage_dir
    stage_dir=$(mktemp -d "${TMPDIR:-/tmp}/fw-hooks.XXXXXX") || {
        echo -e "${RED}ERROR: Could not create a staging directory for the hooks${NC}"
        exit 1
    }
    # shellcheck disable=SC2064
    trap "rm -rf '$stage_dir'" EXIT
    local commit_msg_hook="$stage_dir/commit-msg"
    local pre_commit_hook="$stage_dir/pre-commit"
    local post_commit_hook="$stage_dir/post-commit"
    local pre_push_hook="$stage_dir/pre-push"
    local pre_merge_commit_hook="$stage_dir/pre-merge-commit"   # T-3511

    # Create commit-msg hook
    # PL-078: install-hooks short-circuits on the commit-msg `# VERSION=`
    # marker alone (see line ~32-42). When you change content of ANY hook
    # (commit-msg, post-commit, pre-push), bump the commit-msg marker too
    # so consumers' next install-hooks call redeploys all three. Without
    # the bump, your fix sits in the template indefinitely and deployed
    # hooks stay stale (T-1252 sat dormant on /opt/termlink and
    # /opt/999-AEF for unknown days, surfacing only as fw doctor warnings).
    cat > "$commit_msg_hook" << 'HOOK_EOF'
#!/bin/bash
# commit-msg hook - Task Reference Enforcement
# Installed by: ./agents/git/git.sh install-hooks
# Part of: Agentic Engineering Framework
# VERSION=1.25

COMMIT_MSG_FILE="$1"
COMMIT_MSG=$(cat "$COMMIT_MSG_FILE")

# Allow merge commits (no task ref required)
if git rev-parse -q --verify MERGE_HEAD >/dev/null 2>&1; then
    exit 0
fi

# Allow rebase commits
if [ -d ".git/rebase-merge" ] || [ -d ".git/rebase-apply" ]; then
    exit 0
fi

# T-5420 (050 item 7, operator ruling 2026-11-28): work done under a workflow mode
# (WM-001 selection, WM-002 close-out, WM-003 session lifecycle) may name the mode
# instead of borrowing an unrelated task, but only when every staged path is under
# .context/ (handovers, working memory). Anything else still needs a T-ID.
if ! echo "$COMMIT_MSG" | grep -qE "T-[0-9]+" \
        && echo "$COMMIT_MSG" | head -1 | grep -qE '^WM-00[0-9]: '; then
    _wm_outside=$(git diff --cached --name-only | grep -v '^\.context/' || true)
    if [ -z "$_wm_outside" ]; then
        exit 0
    fi
    echo ""
    echo "ERROR: a WM-00N commit may only change files under .context/"
    echo ""
    echo "Outside .context/:"
    echo "$_wm_outside" | sed 's/^/  /' | head -20
    echo ""
    echo "Commit those under a task instead: git commit -m \"T-XXX: ...\""
    echo ""
    exit 1
fi

# Resolve the fw entry point for THIS project shape (T-2816, T-1257 class).
# The framework repo carries bin/fw at its root; a consumer carries only
# .agentic-framework/bin/fw unless the PATH shim is installed. This hook is the
# ONLY framework gate a by-hand operator ever trips — the PreToolUse task gate
# is a Claude Code hook and never fires for a human at a terminal — so a remedy
# that does not exist here is the first and possibly only enforcement message
# that operator ever reads. Resolved at hook runtime, not at install time: the
# heredoc that writes this file is quoted, and the project may be re-shaped
# (shim installed, framework vendored) long after the hook was written.
_fw_entry() {
    if [ -x "./bin/fw" ] && [ -f "./FRAMEWORK.md" ]; then
        echo "bin/fw"
    elif command -v fw >/dev/null 2>&1; then
        echo "fw"
    elif [ -x "./.agentic-framework/bin/fw" ]; then
        echo ".agentic-framework/bin/fw"
    else
        echo "fw"
    fi
}

# Check for task reference
if ! echo "$COMMIT_MSG" | grep -qE "T-[0-9]+"; then
    echo ""
    echo "ERROR: No task reference found in commit message"
    echo ""
    echo "Your message: $COMMIT_MSG"
    echo ""
    echo "To fix:"
    echo "  1. Add task reference: git commit -m \"T-XXX: your message\""
    echo "  2. Create a task: $(_fw_entry) work-on \"your task name\" --type build"
    echo ""
    echo "Bypass: git commit --no-verify"
    echo "  (In agent context, Tier 0 will prompt for approval on --no-verify.)"
    echo ""
    echo "Bypasses are logged."
    exit 1
fi

# Extract task reference and project root
TASK_REF=$(echo "$COMMIT_MSG" | grep -oE "T-[0-9]+" | head -1)
PROJECT_ROOT="$(git rev-parse --show-toplevel)"

# Resolve FRAMEWORK_ROOT and source task helpers (T-456, T-520)
FRAMEWORK_ROOT="$PROJECT_ROOT"
if [ -f "$PROJECT_ROOT/.framework.yaml" ]; then
    _fw_path=$(grep "^framework_path:" "$PROJECT_ROOT/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
    [ -n "$_fw_path" ] && [ -d "$_fw_path" ] && FRAMEWORK_ROOT="$_fw_path"
fi
# Check vendored framework path (T-520: framework_path removed in T-498)
if [ ! -f "$FRAMEWORK_ROOT/lib/tasks.sh" ] && [ -f "$PROJECT_ROOT/.agentic-framework/lib/tasks.sh" ]; then
    FRAMEWORK_ROOT="$PROJECT_ROOT/.agentic-framework"
fi
TASKS_DIR="$PROJECT_ROOT/.tasks"
if [ -f "$FRAMEWORK_ROOT/lib/tasks.sh" ]; then
    source "$FRAMEWORK_ROOT/lib/tasks.sh"
fi

# Source config for configurable inception limit (T-1176, R-032)
if [ -f "$FRAMEWORK_ROOT/lib/config.sh" ]; then
    source "$FRAMEWORK_ROOT/lib/config.sh"
fi
# Source paths for _emit_user_command (T-1204, T-1146 GO)
if [ -f "$FRAMEWORK_ROOT/lib/paths.sh" ]; then
    source "$FRAMEWORK_ROOT/lib/paths.sh"
fi
INCEPTION_COMMIT_LIMIT=$(fw_config "INCEPTION_COMMIT_LIMIT" 2 2>/dev/null || echo 2)

# --- Foreign-delete guard (T-4528) ---
# Refuse a commit that deletes files last committed by a DIFFERENT task unless the
# message names that task: the signature of a stale scratch index built before
# another worker's commit (290e149d6 deleted T-4520's suite). Here, not in
# pre-commit, because only this hook sees the message. Inherits GIT_INDEX_FILE.
# Override: FW_ALLOW_FOREIGN_DELETE=1 (Tier-2, logged).
FOREIGN_DELETE_GUARD="$FRAMEWORK_ROOT/agents/git/lib/foreign-delete-guard.py"
if [ -f "$FOREIGN_DELETE_GUARD" ] && command -v python3 >/dev/null 2>&1; then
    PROJECT_ROOT="$PROJECT_ROOT" python3 "$FOREIGN_DELETE_GUARD" "$COMMIT_MSG_FILE" || exit 1
fi

# --- Inception commit classifier (T-2195) ---
# An inception commit is "exploration" (counts toward budget) if its diff touches
# anything OUTSIDE the inception's own task file in .tasks/{active,completed}/.
# A "storage" commit (filing-only, status flip, demote, frontmatter edit) is
# exempt — these are bookkeeping, not exploration. Origin: T-2186 hit the
# budget at its 3rd commit (Step 0 findings) because filing + demote consumed
# 2/2 with zero exploration. Same scoring-shaped rigidity the inception was
# trying to recalibrate.
#
# Returns the count on stdout. Assumes TASK_REF is set.
_count_inception_exploration_commits() {
    local task_ref="$1"
    local total=0
    local sha files
    # Subject-anchored match (T-1328) avoids counting body-mentions.
    while IFS= read -r sha; do
        [ -z "$sha" ] && continue
        files=$(git show --name-only --format= "$sha" 2>/dev/null || echo "")
        # If ANY file is outside .tasks/{active,completed}/T-XXX-*, this is exploration.
        # grep -v matches storage-pattern lines; if anything remains, we count.
        # T-4469: reviewer verdict rows (.context/reviews/, .context/costs/reviews.jsonl)
        # are not exploration either — a verdict commit must not spend the budget.
        if echo "$files" | grep -vE "^\.tasks/(active|completed)/${task_ref}-|^\.context/reviews/|^\.context/costs/reviews\.jsonl$" | grep -q '[^[:space:]]'; then
            total=$((total + 1))
        fi
    done < <(git log --oneline 2>/dev/null | grep -E "^[0-9a-f]+ ${task_ref}:" | awk '{print $1}')
    echo "$total"
}

# --- Reviewer verdict commits (T-4469) ---
# A commit whose staged set lies ENTIRELY under .context/reviews/ (plus the review
# cost ledger) is a reviewer recording a verdict row, not inception exploration.
# Both inception gates below skip it. Refusing it left the row staged, the next
# unrelated commit carried it, and the append-only ledger then blocked every push
# (832, row V-20261020-2c550c7f). Exact: any other staged path re-applies the gates.
REVIEW_LEDGER_ONLY=false
_staged_files=$(git diff --cached --name-only 2>/dev/null || true)
if [ -n "$_staged_files" ] && ! echo "$_staged_files" | grep -qvE '^\.context/reviews/|^\.context/costs/reviews\.jsonl$'; then
    REVIEW_LEDGER_ONLY=true
fi

# --- Inception Gate (T-126, T-1176) ---
# Block commits on inception tasks after exploration threshold unless decision recorded
# Threshold configurable via FW_INCEPTION_COMMIT_LIMIT (default: 2)
if [ -n "$TASK_REF" ]; then
    TASK_FILE=$(find_task_file "$TASK_REF" active)
    if [ -n "$TASK_FILE" ] && grep -q "^workflow_type: inception" "$TASK_FILE"; then
        # Check if a decision has been recorded by fw inception decide
        HAS_DECISION=false
        if grep -q '^\*\*Decision\*\*: \(GO\|NO-GO\|DEFER\)' "$TASK_FILE" 2>/dev/null; then
            HAS_DECISION=true
        fi

        if [ "$HAS_DECISION" = false ] && [ "$REVIEW_LEDGER_ONLY" = true ]; then
            echo "NOTE: Inception task $TASK_REF — reviewer verdict commit (.context/reviews/ only), inception gates skipped (T-4469)"
        elif [ "$HAS_DECISION" = false ]; then
            # Count existing exploration commits for this inception task (T-2195).
            # Storage commits (task-file-only edits: filing, demote, status flips,
            # frontmatter changes) are exempt. The classifier looks at each commit's
            # diff and counts only those touching files outside the task's own .md.
            # Origin: T-2186 hit the limit at commit 3 (Step 0 findings) because
            # filing + demote consumed 2/2 with zero exploration — a scoring-shaped
            # rigidity in the very system the inception was recalibrating.
            INCEPTION_COMMITS=$(_count_inception_exploration_commits "$TASK_REF")

            if [ "$INCEPTION_COMMITS" -ge "$INCEPTION_COMMIT_LIMIT" ]; then
                echo ""
                echo "BLOCKED: Inception gate — $TASK_REF has no go/no-go decision"
                echo ""
                echo "This inception task has $INCEPTION_COMMITS commits but no decision."
                echo "Inception tasks allow $INCEPTION_COMMIT_LIMIT exploration commits, then require a decision."
                echo ""
                echo "Record a decision:"
                echo "  1. Review: $(_emit_user_command "task review $TASK_REF")"
                echo "  2. Decide: $(_emit_user_command "inception decide $TASK_REF go --rationale 'reason'")"
                echo "          or: $(_emit_user_command "inception decide $TASK_REF no-go --rationale 'reason'")"
                echo ""
                echo "Bypass: git commit --no-verify"
                echo "  (In agent context, Tier 0 will prompt for approval on --no-verify.)"
                echo "  Configure: $(_emit_user_command "config set INCEPTION_COMMIT_LIMIT N")"
                exit 1
            else
                echo ""
                echo "NOTE: Inception task $TASK_REF — no decision yet (commit $((INCEPTION_COMMITS + 1))/$INCEPTION_COMMIT_LIMIT before gate)"
                echo "  After exploration:"
                echo "    $(_emit_user_command "inception decide $TASK_REF go --rationale '...'")"
                echo ""
            fi
        fi
    fi
fi

# --- Research Artifact Enforcement (C-001, C-002, G-009, T-226) ---
# Block inception commits after the first if no docs/reports/T-XXX artifact exists.
# inception-research-warnings: audit marker (C-002 OE check)
# First commit is allowed (task creation). Subsequent commits must have the artifact
# either on disk already or in the staged changes.
if [ -n "$TASK_REF" ] && [ -n "$TASK_FILE" ] && [ "$REVIEW_LEDGER_ONLY" = false ] && grep -q "^workflow_type: inception" "$TASK_FILE" 2>/dev/null; then
    # T-2195: exploration-only counter; storage commits exempt.
    INCEPTION_COMMITS=$(_count_inception_exploration_commits "$TASK_REF")
    if [ "$INCEPTION_COMMITS" -gt 0 ]; then
        # Check if docs/reports/ changes are in this commit
        HAS_STAGED_RESEARCH=$(git diff --cached --name-only | grep -c "^docs/reports/" || true)
        # Check if docs/reports/T-XXX-* already exists on disk
        HAS_EXISTING_ARTIFACT=false
        if ls "$PROJECT_ROOT/docs/reports/${TASK_REF}-"* >/dev/null 2>&1; then
            HAS_EXISTING_ARTIFACT=true
        fi

        if [ "$HAS_STAGED_RESEARCH" -eq 0 ] && [ "$HAS_EXISTING_ARTIFACT" = false ]; then
            echo ""
            echo "BLOCKED: inception commit for $TASK_REF — no research artifact (C-001/G-009)"
            echo ""
            echo "Inception tasks require a research artifact in docs/reports/"
            echo "Create the artifact BEFORE conducting research:"
            echo "  docs/reports/${TASK_REF}-<topic>.md"
            echo ""
            echo "The thinking trail IS the artifact — conversations are ephemeral, files are permanent."
            echo ""
            echo "Emergency bypass: git commit --no-verify"
            exit 1
        fi
    fi
fi

# Check if referenced task is closed (Tier 1 warning — does not block)
if [ -n "$TASK_REF" ] && ls "$PROJECT_ROOT/.tasks/completed/${TASK_REF}-"* >/dev/null 2>&1; then
    echo ""
    echo "WARNING: Task $TASK_REF is closed (in .tasks/completed/)"
    echo "  Consider: create a new task, or reopen this one."
    echo "  Commit allowed (Tier 1 warning)."
    echo ""
fi

# --- Critical YAML Shrinkage Guard (T-1243) ---
# Warn when learnings.yaml, patterns.yaml, or practices.yaml lose >50% of entries.
# Advisory only (WARN, not BLOCK) — legitimate cleanup is rare but possible.
for _yaml_file in .context/project/learnings.yaml .context/project/patterns.yaml .context/project/practices.yaml; do
    if git diff --cached --name-only | grep -q "^${_yaml_file}$"; then
        _old_lines=$(git show HEAD:"${_yaml_file}" 2>/dev/null | grep -c "^- " || true)
        _new_lines=$(git diff --cached -- "${_yaml_file}" | grep -c "^+- " || true)
        _del_lines=$(git diff --cached -- "${_yaml_file}" | grep -c "^-- " || true)
        if [ "$_old_lines" -gt 10 ] && [ "$_del_lines" -gt 0 ]; then
            _remaining=$((_old_lines - _del_lines + _new_lines))
            if [ "$_remaining" -lt $((_old_lines / 2)) ]; then
                echo ""
                echo "WARNING: ${_yaml_file} shrunk from ${_old_lines} to ~${_remaining} entries (>50% loss)"
                echo "  If intentional, proceed. If accidental: git checkout HEAD -- ${_yaml_file}"
                echo "  Use 'fw context add-learning' instead of direct file edits."
                echo ""
            fi
        fi
    fi
done

exit 0
HOOK_EOF

    chmod +x "$commit_msg_hook"
    _verify_hook_written "$commit_msg_hook" || { install_failed=true; failed_hooks+=("$commit_msg_hook"); }

    # T-1844: Create pre-commit hook for secret-scan
    # Origin: T-1828/T-1834 — Azure DevOps PAT committed at 79e3361d (T-1736
    # Spike B). GitHub mirror blocked by GH013 push protection. Framework had
    # no structural gate against secrets reaching commits. This hook delegates
    # scanning to agents/git/lib/secret-scan.sh and fails the commit on hit.
    cat > "$pre_commit_hook" << 'HOOK_EOF'
#!/bin/bash
# pre-commit hook - Master-merge-only guard (T-2396) + task-corpus guard (T-3110)
#                   + stale-index guard (T-4167) + Secret Scan (T-1844)
#                   + bats dead-negation lint on staged tests (T-4379)
#                   + task-template shipped-hash currency (T-4449)
#                   + episodic footprint prediction for closing commits (T-4690)
# Installed by: ./agents/git/git.sh install-hooks
# Part of: Agentic Engineering Framework
# VERSION=1.7

PROJECT_ROOT="$(git rev-parse --show-toplevel)"

# Resolve FRAMEWORK_ROOT — framework / consumer / vendored layouts.
FRAMEWORK_ROOT="$PROJECT_ROOT"
if [ -f "$PROJECT_ROOT/.framework.yaml" ]; then
    _fw_path=$(grep "^framework_path:" "$PROJECT_ROOT/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
    [ -n "$_fw_path" ] && [ -d "$_fw_path" ] && FRAMEWORK_ROOT="$_fw_path"
fi
[ ! -f "$FRAMEWORK_ROOT/agents/git/lib/secret-scan.sh" ] \
    && [ -f "$PROJECT_ROOT/.agentic-framework/agents/git/lib/secret-scan.sh" ] \
    && FRAMEWORK_ROOT="$PROJECT_ROOT/.agentic-framework"

# T-2396 (inception T-2394 G1): Master-as-merge-only guard. Runs FIRST so a
# direct authored commit on a protected branch is refused before any scan work.
# Default-off (config PROTECT_MASTER) → consumer-safe; opt-in per project.
# Allows merges/rebases/fast-forwards/feature-branches. Bypass: FW_ALLOW_MASTER_COMMIT=1
# (Tier-2) or git commit --no-verify (Tier-0). See agents/git/lib/master-guard.sh.
# T-2061: bash-invoke + gate on -f (exec bit irrelevant for vendored copies).
MASTER_GUARD="$FRAMEWORK_ROOT/agents/git/lib/master-guard.sh"
if [ -f "$MASTER_GUARD" ]; then
    PROJECT_ROOT="$PROJECT_ROOT" bash "$MASTER_GUARD" check || exit 1
fi

# FW-HOOK-BLOCK: t3110-corpus-guard
# T-3110 (R7 leg L1, docs/design/task-corpus-concurrency-model.md): task-corpus
# commit guard. Refuses a commit that stages any path under `.tasks/` when the
# commit is made from a LINKED WORKTREE. Silent otherwise; source-only commits
# from a worktree are the normal supported flow and are untouched.
#
# RESOLVED FROM THE AUTHORITY, DELIBERATELY NOT FROM $FRAMEWORK_ROOT.
# Every other scanner in this hook resolves off `git rev-parse --show-toplevel`,
# which in a linked worktree IS the worktree — i.e. the replica's own tracked,
# possibly months-stale copy. That is precisely the circularity R7 describes: the
# replica supplying the code meant to constrain the replica. `.git/hooks` is the
# one anchor that does not fork, so this block walks back to the main checkout
# via --git-common-dir and loads the guard from there. Do not "simplify" it to
# match its siblings; that silently deletes the only version-independent leg.
_fw_gcd=$(git rev-parse --git-common-dir 2>/dev/null)
case "$_fw_gcd" in
    "") ;;
    /*) ;;
    *)  _fw_gcd="$PROJECT_ROOT/$_fw_gcd" ;;
esac
AUTHORITY_ROOT=""
[ -n "$_fw_gcd" ] && AUTHORITY_ROOT=$(cd "$(dirname "$_fw_gcd")" 2>/dev/null && pwd)

CORPUS_GUARD=""
if [ -n "$AUTHORITY_ROOT" ]; then
    for _cand in "$AUTHORITY_ROOT/agents/git/lib/worktree-corpus-guard.sh" \
                 "$AUTHORITY_ROOT/.agentic-framework/agents/git/lib/worktree-corpus-guard.sh"; do
        if [ -f "$_cand" ]; then CORPUS_GUARD="$_cand"; break; fi
    done
    if [ -z "$CORPUS_GUARD" ] && [ -f "$AUTHORITY_ROOT/.framework.yaml" ]; then
        _afp=$(grep "^framework_path:" "$AUTHORITY_ROOT/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
        if [ -n "$_afp" ] && [ -f "$_afp/agents/git/lib/worktree-corpus-guard.sh" ]; then
            CORPUS_GUARD="$_afp/agents/git/lib/worktree-corpus-guard.sh"
        fi
    fi
fi
if [ -n "$CORPUS_GUARD" ]; then
    # T-2061 bash-invoke pattern: gate on -f, run via `bash`, so a vendored copy
    # that landed without +x still runs.
    PROJECT_ROOT="$PROJECT_ROOT" FW_AUTHORITY_ROOT="$AUTHORITY_ROOT" \
        bash "$CORPUS_GUARD" scan-staged || exit 1
elif [ -n "$AUTHORITY_ROOT" ] && [ "$AUTHORITY_ROOT" != "$PROJECT_ROOT" ] && [ -d "$AUTHORITY_ROOT/.tasks" ]; then
    # Degrade to ALLOW — a guard that failed closed on its own missing dependency
    # would block every commit in the repo. But not SILENTLY (T-2647: a control
    # that no-ops is indistinguishable from one that passed), and only where it
    # could have mattered: a linked worktree of a repo that has a task corpus.
    # The main checkout and every worktree-free consumer print nothing, ever.
    echo "WARNING: task-corpus commit guard is NOT running (T-3110) — not found at:" >&2
    echo "  $AUTHORITY_ROOT/agents/git/lib/worktree-corpus-guard.sh" >&2
    echo "Commits touching .tasks/ from this worktree are unguarded." >&2
    echo "Fix at the authority: cd $AUTHORITY_ROOT && bin/fw upgrade" >&2
    echo "  (framework repo: bin/fw vendor self)" >&2
fi

# FW-HOOK-BLOCK: t4167-stale-index-guard
# T-4167: refuse a commit whose staged .tasks/** or .context/episodic/** blob is
# an OLDER committed version of that path — a stale index entry that would
# silently revert later commits. Placed before the secret scan, which exits 0
# early when its scanner is missing. Inherits GIT_INDEX_FILE (git sets it for
# `commit --only` / scratch indexes). Override: FW_ALLOW_STALE_INDEX=1 (Tier-2,
# logged). Origin: ring20-manager T-2215.
STALE_INDEX_GUARD="$FRAMEWORK_ROOT/agents/git/lib/stale-index-guard.py"
if [ -f "$STALE_INDEX_GUARD" ] && command -v python3 >/dev/null 2>&1; then
    PROJECT_ROOT="$PROJECT_ROOT" python3 "$STALE_INDEX_GUARD" || exit 1
fi

# FW-HOOK-BLOCK: t5031-grant-file-guard
# T-5031: a commit under agent control (CLAUDECODE=1) may not change
# policy/access-grants.yaml — the file is read from HEAD, so the commit is what makes a
# grant count. The operator commits it from their own shell. Fails closed when the guard
# is missing in a project that HAS a grant file.
GRANT_GUARD="$FRAMEWORK_ROOT/agents/git/lib/grant-file-guard.sh"
if [ -f "$GRANT_GUARD" ]; then
    bash "$GRANT_GUARD" || exit 1
elif [ "${CLAUDECODE:-}" = "1" ] && git diff --cached --no-renames --name-only -- policy/access-grants.yaml policy/grants-allowed-signers 2>/dev/null | grep -q .; then
    echo "ACCESS GRANTS: grant-file guard missing ($GRANT_GUARD) and this agent commit changes policy/access-grants.yaml — refused (T-5031)." >&2
    exit 1
fi

SCANNER="$FRAMEWORK_ROOT/agents/git/lib/secret-scan.sh"
# T-2061: gate on -f not -x. We invoke via `bash "$SCANNER"` below, so the
# exec bit is irrelevant — gating on -x silently disabled the scanner when
# vendor copies landed without the exec bit (T-2052 found this hot, 2026-06-08).
# -f catches the only failure that actually matters here: file missing.
if [ ! -f "$SCANNER" ]; then
    # T-2647 (832 G-001/F4): a security control that silently no-ops is worse
    # than one that is absent — the old one-line "(skipping)" note was ignorable
    # and consumers committed for weeks with no secret scanning. Default stays
    # fail-open (a missing scanner usually means a stale vendored payload, and
    # blocking every commit on it would be hostile), but the warning is now
    # unmissable and names the fix. FW_SECRET_SCAN_STRICT=1 opts into blocking.
    echo "" >&2
    echo "WARNING: SECRET SCAN IS NOT RUNNING — scanner missing:" >&2
    echo "  $SCANNER" >&2
    echo "Every commit is going through WITHOUT secret scanning." >&2
    echo "Fix: refresh the vendored framework payload:" >&2
    echo "  cd $PROJECT_ROOT && .agentic-framework/bin/fw upgrade" >&2
    echo "  (framework repo: bin/fw vendor self)" >&2
    echo "Strict mode: set FW_SECRET_SCAN_STRICT=1 to make this block commits." >&2
    echo "" >&2
    if [ "${FW_SECRET_SCAN_STRICT:-0}" = "1" ]; then
        echo "ERROR: Commit blocked — FW_SECRET_SCAN_STRICT=1 and scanner missing." >&2
        exit 1
    fi
    exit 0
fi

# Run the scanner against the staged diff.
# T-2061: invoke via `bash` so the exec bit is irrelevant (vendor copies
# historically landed without +x and silently fail-open under the older -x gate).
_hits=$(PROJECT_ROOT="$PROJECT_ROOT" bash "$SCANNER" scan-staged 2>&1)
_rc=$?

# T-2661: a passing scan can still carry a warning (T-2656's "RUNNING WITHOUT
# PATTERNS"). The 2>&1 capture above swallowed it on rc=0, so the fail-open
# default was silent after all. Pass it through.
if [ "$_rc" -eq 0 ] && [ -n "$_hits" ]; then
    echo "$_hits" >&2
fi

if [ "$_rc" -ne 0 ]; then
    echo ""
    echo "ERROR: Commit blocked — secret-scan detected matches:" >&2
    echo "" >&2
    echo "$_hits" >&2
    echo "" >&2
    echo "If this is a real secret: remove it from the staged content and re-commit." >&2
    echo "If this is a false positive: add a regex to .secret-scan-allowlist in the project root" >&2
    echo "  ($PROJECT_ROOT/.secret-scan-allowlist — not .agentic-framework/, which fw upgrade replaces)." >&2
    echo "" >&2
    echo "Bypass: git commit --no-verify" >&2
    echo "  (Tier 0 will prompt for approval on --no-verify. Bypasses are logged.)" >&2
    echo "" >&2
    echo "Origin: T-1844 — root-cause prevention for the T-1828/T-1834 leak class." >&2
    exit 1
fi

# T-1863: Duplicate-task-ID gate — G-052 prevention at the commit boundary.
# Catches active/T-NNNN + completed/T-NNNN orphans before they land in git
# (was previously only caught at audit time, often days after the leak).
DUP_TASK_SCANNER="$FRAMEWORK_ROOT/agents/git/lib/dup-task-scan.sh"
# T-2061: see secret-scan note above — gate on -f, not -x.
if [ -f "$DUP_TASK_SCANNER" ]; then
    # T-2061: bash-invoke pattern — see secret-scan note above.
    _dt_hits=$(PROJECT_ROOT="$PROJECT_ROOT" bash "$DUP_TASK_SCANNER" scan-staged 2>&1)
    _dt_rc=$?
    if [ "$_dt_rc" -ne 0 ]; then
        echo "" >&2
        echo "ERROR: Commit blocked — duplicate task IDs in staged tree:" >&2
        echo "" >&2
        echo "$_dt_hits" >&2
        echo "" >&2
        echo "Resolve: keep the canonical version (usually .tasks/completed/),"  >&2
        echo "         git rm the orphan, and re-commit. Cross-check status:"   >&2
        echo "           grep '^status:' .tasks/{active,completed}/T-NNNN-*.md" >&2
        echo "" >&2
        echo "Bypass: git commit --no-verify   (Tier 0, logged)"                >&2
        echo "" >&2
        echo "Origin: T-1863 — T-1859 active+completed orphan caught 3 days late." >&2
        exit 1
    fi
fi

# T-1845: Large-file gate — sibling prevention to secret-scan. Blocks staged
# files >10MiB by default; allowlist exempts deliberate vendored cases.
LARGE_FILE_SCANNER="$FRAMEWORK_ROOT/agents/git/lib/large-file-scan.sh"
# T-2061: see secret-scan note above — gate on -f, not -x.
if [ -f "$LARGE_FILE_SCANNER" ]; then
    # T-2061: bash-invoke pattern — see secret-scan note above.
    _lf_hits=$(PROJECT_ROOT="$PROJECT_ROOT" bash "$LARGE_FILE_SCANNER" scan-staged 2>&1)
    _lf_rc=$?
    if [ "$_lf_rc" -ne 0 ]; then
        echo ""
        echo "ERROR: Commit blocked — large-file gate flagged staged content:" >&2
        echo "" >&2
        echo "$_lf_hits" >&2
        echo "" >&2
        echo "If this file should not be in git: unstage it (git restore --staged <path>)" >&2
        echo "                                   and add it to .gitignore." >&2
        echo "If it's a deliberate vendored artefact: add the path-prefix regex to" >&2
        echo "                                       .large-file-allowlist." >&2
        echo "If you need a one-off larger threshold:" >&2
        echo "  FW_LARGE_FILE_BLOCK_BYTES=104857600 git commit ..." >&2
        echo "" >&2
        echo "Bypass: git commit --no-verify   (Tier 0, logged)" >&2
        echo "" >&2
        echo "Origin: T-1845 — sibling prevention to T-1844 (T-1834 force-push surfaced 36MB+78MB tracked binaries)." >&2
        exit 1
    fi
fi

# FW-HOOK-BLOCK: t5663-evidence-gate
# T-5663 (T-5657 slice 3): review evidence stays small by structure. A staged
# added/changed file under .context/reviews/ that is an image outside the store
# format (.context/reviews/evidence/blobs/<sha256>.webp, lib/evidence_store.py),
# or a NEW file above EVIDENCE_FILE_CAP_MB, is refused. Only runs when such a
# path is staged, so every other commit pays one git diff.
EVIDENCE_GATE="$FRAMEWORK_ROOT/lib/evidence_gate.py"
if [ -f "$EVIDENCE_GATE" ] && command -v python3 >/dev/null 2>&1 \
    && [ -n "$(git diff --cached --name-only --diff-filter=AM -- .context/reviews/ 2>/dev/null)" ]; then
    _eg_rc=0
    _eg_out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$EVIDENCE_GATE" scan-staged --root "$PROJECT_ROOT" 2>&1) || _eg_rc=$?
    if [ "$_eg_rc" -ne 0 ]; then
        echo "" >&2
        echo "ERROR: Commit blocked — review evidence outside the store format or above the cap:" >&2
        echo "" >&2
        echo "$_eg_out" | sed 's/^/  /' >&2
        echo "" >&2
        echo "Store images through the evidence store (one lossless WebP per content):" >&2
        echo "  python3 -c 'import sys; sys.path.insert(0, \"lib\"); import evidence_store as s; print(s.put(sys.argv[1]))' <image>" >&2
        echo "then unstage the original (git restore --staged <path>) and record the store path." >&2
        echo "Per-file cap: EVIDENCE_FILE_CAP_MB (fw config set EVIDENCE_FILE_CAP_MB N)." >&2
        echo "Bypass: git commit --no-verify   (Tier 0, logged; fw audit still FAILs the tree)" >&2
        echo "Origin: T-5663 / T-5657 (1.5 GB of PNG evidence in the tree)." >&2
        exit 1
    fi
fi

# FW-HOOK-BLOCK: t4379-dead-negation
# T-4379 (T-4398 prevention): a `! cmd` that is not the last statement of a bats
# test is inert under set -e, and reads exactly like a working assertion. The lint
# ran only at pre-push and in the structure audit (T-3191), a push after the
# commit that wrote it. This runs it on the STAGED blobs of tests/**/*.bats, only
# in a repo that carries the lint (the framework repo) and only when such a file
# is staged, so every other commit pays one stat. Inherits GIT_INDEX_FILE.
DN_LINT="$PROJECT_ROOT/tools/bats-dead-negation-lint.py"
if [ -f "$DN_LINT" ] && command -v python3 >/dev/null 2>&1; then
    _dn_files=$(git diff --cached --name-only --diff-filter=ACMR -- 'tests/*.bats' 2>/dev/null)
    if [ -n "$_dn_files" ]; then
        _dn_tmp=$(mktemp -d "${TMPDIR:-/tmp}/fw-dn-lint.XXXXXX") || exit 1
        _dn_n=0
        while IFS= read -r _dn_f; do
            [ -n "$_dn_f" ] || continue
            mkdir -p "$_dn_tmp/$(dirname "$_dn_f")"
            git show ":$_dn_f" > "$_dn_tmp/$_dn_f" 2>/dev/null && _dn_n=$((_dn_n + 1))
        done <<< "$_dn_files"
        _dn_rc=0
        if [ "$_dn_n" -gt 0 ]; then
            _dn_out=$(cd "$_dn_tmp" && python3 "$DN_LINT" tests 2>&1) || _dn_rc=$?
        fi
        rm -rf "$_dn_tmp"
        if [ "$_dn_rc" -eq 1 ]; then
            echo "" >&2
            echo "ERROR: Commit blocked — dead negation in a staged bats test:" >&2
            echo "" >&2
            echo "$_dn_out" | grep 'dead negation' >&2
            echo "" >&2
            echo "A '! cmd' that is not the last statement of its test cannot fail it" >&2
            echo "(set -e ignores negated pipelines). Write it as '! cmd || false'." >&2
            echo "Bypass: git commit --no-verify   (Tier 0, logged)" >&2
            echo "Origin: T-4379 / T-4398." >&2
            exit 1
        fi
    fi
fi

# FW-HOOK-BLOCK: t4449-template-shipped
# T-4449: an edit to .tasks/templates/*.md must regenerate the shipped-hash list
# lib/upgrade_template_shipped.py (fw upgrade's KEPT/UPDATED decision reads it).
# Only test_upgrade_template_sync_t3955 noticed, in the nightly, a day later:
# T-4035, T-4213, T-4441. This compares generate_known() — reused, not reimplemented
# — against the STAGED list, only in a repo that carries both files (the framework
# repo) and only when a template is staged, so every other commit pays one stat.
TS_SYNC="$PROJECT_ROOT/lib/upgrade_template_sync.py"
if [ -f "$TS_SYNC" ] && [ -f "$PROJECT_ROOT/lib/upgrade_template_shipped.py" ] \
    && command -v python3 >/dev/null 2>&1 \
    && [ -n "$(git diff --cached --name-only -- '.tasks/templates/*.md' 2>/dev/null)" ]; then
    _ts_rc=0
    _ts_out=$(git show :lib/upgrade_template_shipped.py 2>/dev/null | python3 -c '
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1] + "/lib")
from upgrade_template_sync import generate_known
ns = {}
exec(sys.stdin.read(), ns)
shipped, known = ns.get("SHIPPED", {}), generate_known(Path(sys.argv[1]))
stale = sorted(k for k in set(shipped) | set(known) if shipped.get(k) != known.get(k))
print("\n".join(stale))
sys.exit(1 if stale else 0)
' "$PROJECT_ROOT" 2>&1) || _ts_rc=$?
    if [ "$_ts_rc" -ne 0 ]; then
        echo "" >&2
        echo "ERROR: Commit blocked — lib/upgrade_template_shipped.py is not current" >&2
        echo "for the staged task templates:" >&2
        echo "" >&2
        echo "$_ts_out" | sed 's/^/  /' >&2
        echo "" >&2
        echo "Regenerate and stage it:" >&2
        echo "  python3 lib/upgrade_template_sync.py --gen-known && git add lib/upgrade_template_shipped.py" >&2
        echo "Bypass: git commit --no-verify   (Tier 0, logged)" >&2
        echo "Origin: T-4449 (T-4035, T-4213, T-4441)." >&2
        exit 1
    fi
fi

# FW-HOOK-BLOCK: t3511-parked-merge (conflicted-merge leg)
# T-3511. A CONFLICTED merge fires no hook during `git merge`; the resolving
# `git commit` then fires pre-commit, not pre-merge-commit — measured on git
# 2.43.0. So the same guard runs from here too, otherwise a parked branch merged
# with a conflict lands unguarded while the clean-merge case is refused, and the
# gate's coverage would depend on whether the branches happened to collide.
# The guard returns immediately unless MERGE_HEAD is present, so an ordinary
# commit pays a single stat.
PARKED_GUARD="$FRAMEWORK_ROOT/agents/git/lib/parked-merge-guard.sh"
if [ -f "$PARKED_GUARD" ]; then
    PROJECT_ROOT="$PROJECT_ROOT" bash "$PARKED_GUARD" check || exit 1
fi

# FW-HOOK-BLOCK: t4690-footprint-predict
# T-4690: write the episodic footprint of a task this commit CLOSES into the
# staged episodic now, counting this commit. Post-commit used to do it one
# second after the commit, leaving the episodic modified after every close.
# Last block on purpose: only a commit every gate above let through gets here.
# Best-effort; post-commit re-checks whatever this predicted.
FOOTPRINT_LIB="$FRAMEWORK_ROOT/lib/episodic_footprint.py"
if [ -f "$FOOTPRINT_LIB" ] && command -v python3 >/dev/null 2>&1 \
    && [ -n "$(git diff --cached --name-only -- '.context/episodic/T-*.yaml' 2>/dev/null)" ]; then
    python3 "$FOOTPRINT_LIB" --predict-staged --project-root "$PROJECT_ROOT" 2>/dev/null || true
fi

exit 0
HOOK_EOF

    chmod +x "$pre_commit_hook"
    _verify_hook_written "$pre_commit_hook" || { install_failed=true; failed_hooks+=("$pre_commit_hook"); }

    # T-3511 (OBS-547 prevention leg): refuse a merge whose source branch's
    # governing task is deliberately parked.
    #
    # A SEPARATE hook and not another block in pre-commit, because git fires
    # `pre-merge-commit` INSTEAD OF `pre-commit` for a clean merge — measured on
    # 2.43.0, not assumed. That is the shape the 2026-09-26 incident used, so a
    # pre-commit-only guard would have been green, tested and unreachable (L-573).
    # The conflicted-merge shape DOES route through pre-commit, which is why the
    # same guard is invoked from both; it self-limits by checking MERGE_HEAD first,
    # so an ordinary commit pays one stat.
    cat > "$pre_merge_commit_hook" << 'HOOK_EOF'
#!/bin/bash
# pre-merge-commit hook - Parked-branch merge guard (T-3511)
# Installed by: ./agents/git/git.sh install-hooks
# Part of: Agentic Engineering Framework
# VERSION=1.0

PROJECT_ROOT="$(git rev-parse --show-toplevel)"

# Resolve FRAMEWORK_ROOT — framework / consumer / vendored layouts.
FRAMEWORK_ROOT="$PROJECT_ROOT"
if [ -f "$PROJECT_ROOT/.framework.yaml" ]; then
    _fw_path=$(grep "^framework_path:" "$PROJECT_ROOT/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
    [ -n "$_fw_path" ] && [ -d "$_fw_path" ] && FRAMEWORK_ROOT="$_fw_path"
fi
[ ! -f "$FRAMEWORK_ROOT/agents/git/lib/parked-merge-guard.sh" ] \
    && [ -f "$PROJECT_ROOT/.agentic-framework/agents/git/lib/parked-merge-guard.sh" ] \
    && FRAMEWORK_ROOT="$PROJECT_ROOT/.agentic-framework"

# T-2061 bash-invoke pattern: gate on -f and run via `bash`, so a vendored copy
# that landed without the exec bit still runs.
PARKED_GUARD="$FRAMEWORK_ROOT/agents/git/lib/parked-merge-guard.sh"
if [ -f "$PARKED_GUARD" ]; then
    PROJECT_ROOT="$PROJECT_ROOT" bash "$PARKED_GUARD" check || exit 1
elif [ -f "$PROJECT_ROOT/.framework.yaml" ] || [ -d "$PROJECT_ROOT/.tasks" ]; then
    # Degrade to ALLOW, but never silently (T-2647). The guard itself has a loud
    # degradation path, and it is UNREACHABLE when the guard file is the thing
    # missing — so the message has to exist here too. Found by the T-3511 suite's
    # broken-framework_path test, which passed the merge and said nothing.
    #
    # Scoped to projects that declare a framework or carry a task corpus: a plain
    # git repo with neither has nothing to guard, and warning there on every merge
    # is the noise that trains people to stop reading hook output.
    echo "WARNING: parked-branch merge guard is NOT running (T-3511) — not found at:" >&2
    echo "  $PARKED_GUARD" >&2
    echo "Merges of deliberately-parked branches are unguarded in this repo." >&2
    echo "Fix: cd $PROJECT_ROOT && bin/fw upgrade   (framework repo: bin/fw vendor self)" >&2
fi

# FW-HOOK-BLOCK: t5031-grant-file-guard (merge leg)
# T-5031: a clean merge commit fires pre-merge-commit INSTEAD of pre-commit, so the
# grant-file guard runs here too.
GRANT_GUARD="$FRAMEWORK_ROOT/agents/git/lib/grant-file-guard.sh"
if [ -f "$GRANT_GUARD" ]; then
    bash "$GRANT_GUARD" || exit 1
elif [ "${CLAUDECODE:-}" = "1" ] && git diff --cached --no-renames --name-only -- policy/access-grants.yaml policy/grants-allowed-signers 2>/dev/null | grep -q .; then
    echo "ACCESS GRANTS: grant-file guard missing ($GRANT_GUARD) and this agent merge changes policy/access-grants.yaml — refused (T-5031)." >&2
    exit 1
fi

exit 0
HOOK_EOF

    chmod +x "$pre_merge_commit_hook"
    _verify_hook_written "$pre_merge_commit_hook" || { install_failed=true; failed_hooks+=("$pre_merge_commit_hook"); }

    # Create post-commit hook for bypass detection + context checkpoint
    cat > "$post_commit_hook" << 'HOOK_EOF'
#!/bin/bash
# post-commit hook - Bypass Detection + Context Checkpoint
# Installed by: ./agents/git/git.sh install-hooks
# Part of: Agentic Engineering Framework
# VERSION=1.8

PROJECT_ROOT="$(git rev-parse --show-toplevel)"

# Resolve FRAMEWORK_ROOT for _emit_user_command (T-1204)
FRAMEWORK_ROOT="$PROJECT_ROOT"
if [ -f "$PROJECT_ROOT/.framework.yaml" ]; then
    _fw_path=$(grep "^framework_path:" "$PROJECT_ROOT/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
    [ -n "$_fw_path" ] && [ -d "$_fw_path" ] && FRAMEWORK_ROOT="$_fw_path"
fi
[ ! -f "$FRAMEWORK_ROOT/lib/paths.sh" ] && [ -f "$PROJECT_ROOT/.agentic-framework/lib/paths.sh" ] && FRAMEWORK_ROOT="$PROJECT_ROOT/.agentic-framework"
[ -f "$FRAMEWORK_ROOT/lib/paths.sh" ] && source "$FRAMEWORK_ROOT/lib/paths.sh"

# Get the commit message
COMMIT_MSG=$(git log -1 --format=%B HEAD)

# --- Task reference check ---
# T-5420: a WM-00N commit touching only .context/ was accepted by commit-msg; not a bypass.
_wm_ok=""
if echo "$COMMIT_MSG" | head -1 | grep -qE '^WM-00[0-9]: ' \
        && [ -z "$(git diff-tree --no-commit-id --name-only -r HEAD | grep -v '^\.context/')" ]; then
    _wm_ok=1
fi
if [ -z "$_wm_ok" ] && ! echo "$COMMIT_MSG" | grep -qE "T-[0-9]+"; then
    echo ""
    echo "WARNING: Commit made without task reference (bypass detected)"
    echo ""
    echo "Please log this bypass:"
    echo "  ./agents/git/git.sh log-bypass --commit $(git rev-parse --short HEAD) --reason \"your reason\""
    echo ""
fi

# --- Context checkpoint: reset tool counter on commit ---
COUNTER_FILE="$PROJECT_ROOT/.context/working/.tool-counter"
if [ -f "$COUNTER_FILE" ]; then
    echo "0" > "$COUNTER_FILE"
fi

# --- T-591: Reset edit counter on commit (commit cadence warning) ---
EDIT_COUNTER="$PROJECT_ROOT/.context/working/.edit-counter"
if [ -f "$EDIT_COUNTER" ]; then
    echo "0" > "$EDIT_COUNTER"
fi

# --- Fabric blast-radius note (T-236) ---
# T-3740: the location -> card map is built ONCE (one grep over all cards) and
# each changed file is looked up in it. The old loop ran one grep per changed
# file per card: a re-vendor commit (1561 files x 506 cards, 832 T-1004) sat in
# post-commit for 10+ minutes.
FABRIC_DIR="$PROJECT_ROOT/.fabric/components"
declare -A _FAB_LOC=()
if [ -d "$FABRIC_DIR" ]; then
    while IFS= read -r _fl; do
        _fcard="${_fl%%:location: *}"
        _floc="${_fl#*:location: }"
        _floc="${_floc%"${_floc##*[![:space:]]}"}"
        [ -n "$_floc" ] && [ -z "${_FAB_LOC[$_floc]+x}" ] && _FAB_LOC["$_floc"]="$_fcard"
    done < <(grep -H "^location: " "$FABRIC_DIR"/*.yaml 2>/dev/null)
fi
_FAB_DETAIL_MAX=200
if [ -d "$FABRIC_DIR" ]; then
    CHANGED_FILES=$(git diff-tree --no-commit-id --name-only -r HEAD 2>/dev/null)
    COMP_COUNT=0
    DEP_COUNT=0
    COMP_NAMES=""
    _changed_n=$(printf '%s\n' "$CHANGED_FILES" | grep -c . || true)
    while IFS= read -r file; do
        [ -z "$file" ] && continue
        case "$file" in .context/*|.fabric/*|.tasks/*|docs/*) continue ;; esac
        card="${_FAB_LOC[$file]:-}"
        [ -n "$card" ] || continue
        COMP_COUNT=$((COMP_COUNT + 1))
        [ "$_changed_n" -gt "$_FAB_DETAIL_MAX" ] && continue
        name=$({ grep "^name:" "$card" 2>/dev/null || true; } | head -1 | sed 's/^name: //')
        COMP_NAMES="${COMP_NAMES:+$COMP_NAMES, }$name"
        # Count dependents (depended_by entries)
        deps=$(grep -c "target:" "$card" 2>/dev/null || true)
        DEP_COUNT=$((DEP_COUNT + deps))
    done <<< "$CHANGED_FILES"
    if [ "$COMP_COUNT" -gt 0 ] && [ "$_changed_n" -gt "$_FAB_DETAIL_MAX" ]; then
        echo ""
        echo "FABRIC: $COMP_COUNT component(s) modified across $_changed_n changed files (detail skipped above $_FAB_DETAIL_MAX) — $(_fw_cmd 2>/dev/null || echo fw) fabric blast-radius HEAD"
        COMP_COUNT=0
    fi
    if [ "$COMP_COUNT" -gt 0 ]; then
        echo ""
        echo "FABRIC: $COMP_COUNT component(s) modified: $COMP_NAMES"
        if [ "$DEP_COUNT" -gt 5 ]; then
            echo "  High connectivity ($DEP_COUNT edges) — consider: $(_fw_cmd 2>/dev/null || echo fw) fabric blast-radius HEAD"
        fi
    fi
fi

# --- New file auto-registration advisory (T-247) ---
if [ -d "$FABRIC_DIR" ]; then
    NEW_FILES=$(git diff-tree --no-commit-id --name-only --diff-filter=A -r HEAD 2>/dev/null)
    UNREG=""
    UNREG_COUNT=0
    while IFS= read -r file; do
        [ -z "$file" ] && continue
        # T-5612: .agentic-framework/ is the vendored framework, carded upstream, not here.
        case "$file" in
            .agentic-framework/*|.context/*|.fabric/*|.tasks/*|.claude/*|.git/*|docs/*|*.md|*.yaml|*.yml|*.json) continue ;;
        esac
        if [ -z "${_FAB_LOC[$file]:-}" ]; then
            UNREG_COUNT=$((UNREG_COUNT + 1))
            UNREG="${UNREG:+$UNREG, }$file"
        fi
    done <<< "$NEW_FILES"
    if [ "$UNREG_COUNT" -gt 20 ]; then
        echo ""
        echo "FABRIC: $UNREG_COUNT new file(s) without component cards (list skipped above 20) — $(_fw_cmd 2>/dev/null || echo fw) fabric drift"
    elif [ "$UNREG_COUNT" -gt 0 ]; then
        echo ""
        echo "FABRIC: $UNREG_COUNT new file(s) without component cards: $UNREG"
        echo "  Register: $(_fw_cmd 2>/dev/null || echo fw) fabric register <path>"
    fi
fi

# --- Handover staleness check ---
LATEST="$PROJECT_ROOT/.context/handovers/LATEST.md"
if [ -f "$LATEST" ]; then
    TODO_COUNT=$(grep -c '\[TODO' "$LATEST" 2>/dev/null || true)
    if [ "${TODO_COUNT:-0}" -gt 3 ]; then
        HANDOVER_TIME=$(stat -c %Y "$LATEST" 2>/dev/null || stat -f %m "$LATEST" 2>/dev/null || echo 0)
        NOW=$(date +%s)
        ELAPSED=$(( (NOW - HANDOVER_TIME) / 60 ))
        if [ "$ELAPSED" -gt 60 ]; then
            echo ""
            echo "HANDOVER STALE: Last handover has $TODO_COUNT unfilled [TODO] sections (${ELAPSED}min old)"
            echo "  Run: $(_emit_user_command "handover --commit" 2>/dev/null || echo "fw handover --commit")"
            echo ""
        fi
    fi
fi

# --- T-3130: refresh the episodic git footprint now the commit exists ---
#
# The episodic is generated by `fw task update --status work-completed`, which
# by design runs BEFORE the commit carrying the task's work — that ordering is
# what lets the completion gate block. So `git log --grep=T-XXX` mines a history
# that does not contain the commit being described, and a task whose whole
# history lands in one completion commit records `commits: 0` beside
# `git_mining: ok`: a measured zero, true for one second, and never re-asked.
#
# This is the re-ask, and it hangs off the COMMIT rather than the completion
# because the completion is the wrong vantage point by construction.
#
# Only `git_mining: ok` episodics are touched. `skipped` ones are T-3129's
# absent measurements and are repaired by backfill — filling them from here
# would erase the evidence that generation-time mining failed.
FOOTPRINT_LIB="$FRAMEWORK_ROOT/lib/episodic_footprint.py"
if [ -f "$FOOTPRINT_LIB" ] && command -v python3 >/dev/null 2>&1; then
    _fp_sha=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
    # One refresh per distinct task id in the message; `sort -u` because a
    # message may name the same task several times. T-4690: plus the ids
    # pre-commit predicted, so a commit whose message does not name the task
    # it closed is corrected here, not left over-counted. A correct prediction
    # refreshes to `unchanged` and writes nothing.
    _fp_pred=$(git rev-parse --git-path fw-footprint-predicted 2>/dev/null)
    _fp_list=$( { echo "$COMMIT_MSG" | grep -oE 'T-[0-9]+'; [ -f "$_fp_pred" ] && cat "$_fp_pred"; } | sort -u)
    # T-4694: an id pre-commit did NOT predict (a later commit naming an
    # already-closed task) gets --leave-committed: its episodic is tracked and
    # clean, and rewriting it now could only leave the tree dirty, so its
    # footprint stays as committed. Predicted ids are re-checked as before.
    _fp_predicted=$( [ -f "$_fp_pred" ] && cat "$_fp_pred")
    rm -f "$_fp_pred" 2>/dev/null
    for _fp_task in $_fp_list; do
        [ -f "$PROJECT_ROOT/.context/episodic/$_fp_task.yaml" ] || continue
        _fp_leave="--leave-committed"
        echo "$_fp_predicted" | grep -qx "$_fp_task" && _fp_leave=""
        python3 "$FOOTPRINT_LIB" "$_fp_task" $_fp_leave \
            --project-root "$PROJECT_ROOT" --commit "$_fp_sha" 2>/dev/null || true
    done
    unset _fp_sha _fp_task _fp_pred _fp_list _fp_predicted _fp_leave
fi
HOOK_EOF

    chmod +x "$post_commit_hook"
    _verify_hook_written "$post_commit_hook" || { install_failed=true; failed_hooks+=("$post_commit_hook"); }

    # Create pre-push hook for audit enforcement
    cat > "$pre_push_hook" << 'HOOK_EOF'
#!/bin/bash
# pre-push hook - Audit Enforcement + forced-update guard + lightweight-tag rejection + VERSION monotonicity + self-vendor drift (T-1593, T-1603, T-1829, T-2240, T-3125, T-3126, T-3297, T-3594)
# Installed by: ./agents/git/git.sh install-hooks
# Part of: Agentic Engineering Framework
# VERSION=1.9

# T-1603: VERSION monotonicity check.
# Origin: T-1602 surfaced silent VERSION rollback in cc38e98f5 (1.5.463 → 1.5.19,
# ~440 patch versions dropped) as a side-effect of `git checkout` against a stale
# ref. 12 consumers paid the cost (pins ahead of HEAD for 4 days). Block any push
# whose local commit is NOT forward-in-time of the remote commit (compare via
# git merge-base --is-ancestor). T-1829 added the ancestor refinement: a pure
# sort -V comparison conflated "new commit lowers VERSION via tag-counter reset"
# (forward in time, allowed) with "HEAD reset to older commit" (the cc38e98f5
# class — local is ancestor of remote, blocked). Read git's stdin format:
# "<local-ref> <local-sha> <remote-ref> <remote-sha>"
_zero="0000000000000000000000000000000000000000"
_block_lines=""
# Need to capture stdin once; tee to FD 9 so the lightweight-tag loop below
# can re-read it via /dev/fd/9 (mkfifo not portable enough across hosts).
_stdin_buf=$(cat)

# T-3594 (T-3576 GO): forced ref updates and ref deletions need a Tier 0 ACTION
# approval (T-3593) — enforced HERE, at the ref level, so it holds for any push
# that runs this hook: typed, `bash push.sh`, make, python. The PreToolUse text
# gate only sees typed commands (T-2742); this hook sees what git is about to do.
#   delete         local sha all zeros                      → branch-delete
#   new ref        remote sha all zeros                     → allowed
#   tag moved      refs/tags/*, remote sha not all zeros    → force-push (git
#                  treats every tag update as forced; is-ancestor would peel the
#                  old tag and read a moved release tag as a fast-forward)
#   fast-forward   remote sha is an ancestor of local sha   → allowed
#   anything else  (incl. remote sha unknown locally)       → force-push
# A matching approval (same verb, same ref, same remote) is consumed and logged;
# otherwise the whole push is refused and a pending request is written for
# `fw tier0 approve`. Fails CLOSED when the approval module cannot be found.
# LIMIT, stated plainly: any path that skips client-side hooks skips this one
# too — `git push --no-verify`, a `core.hooksPath` override (`git -c
# core.hooksPath=… push`, an included file, or a config file selected by HOME,
# XDG_CONFIG_HOME, GIT_CONFIG_GLOBAL/SYSTEM, or carried by GIT_CONFIG_PARAMETERS
# / GIT_CONFIG_COUNT), another repo's own config (-C, --git-dir, GIT_DIR), and
# ref updates through plumbing (`git send-pack`) or a forge API. Typed, the text
# gate labels --no-verify and the hooksPath/config-file overrides HOOK BYPASS
# (T-3593 round 4; CLAUDE.md lists exactly which); inside a script none is seen. Server-side branch and tag protection is
# the stronger control and is the operator's decision.
_t3594_root="$(git rev-parse --show-toplevel 2>/dev/null)"
_t3594_remote="${1:-}"
_t3594_args=""
_t3594_lines=""
while IFS=' ' read -r _l_ref _l_sha _r_ref _r_sha; do
    [ -z "$_l_ref" ] && continue
    _verb=""
    if [ "$_l_sha" = "$_zero" ]; then
        [ "$_r_sha" = "$_zero" ] && continue
        _verb="branch-delete"
    elif [ "$_r_sha" = "$_zero" ] || [ "$_l_sha" = "$_r_sha" ]; then
        continue
    elif [ "${_r_ref#refs/tags/}" != "$_r_ref" ]; then
        _verb="force-push"                          # T-3594 A1: a tag was moved
    elif git cat-file -e "$_r_sha" 2>/dev/null \
         && git merge-base --is-ancestor "$_r_sha" "$_l_sha" 2>/dev/null; then
        continue
    else
        _verb="force-push"
    fi
    _t3594_args="${_t3594_args} ${_verb} ${_r_ref}"
    _t3594_lines="${_t3594_lines}${_t3594_lines:+
}  ${_verb}: ${_r_ref} on remote '${_t3594_remote}'"
done <<EOF
${_stdin_buf}
EOF
if [ -n "$_t3594_args" ]; then
    _t3594_py=""
    _t3594_fwp=$(grep "^framework_path:" "$_t3594_root/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
    for _c in "${_t3594_fwp:+$_t3594_fwp/lib/tier0_action.py}" \
              "$_t3594_root/.agentic-framework/lib/tier0_action.py" \
              "$_t3594_root/lib/tier0_action.py"; do
        [ -n "$_c" ] && [ -f "$_c" ] && { _t3594_py="$_c"; break; }
    done
    _t3594_fw="fw"
    if [ -x "$_t3594_root/bin/fw" ]; then _t3594_fw="bin/fw"
    elif [ -x "$_t3594_root/.agentic-framework/bin/fw" ]; then _t3594_fw=".agentic-framework/bin/fw"; fi
    # shellcheck disable=SC2086  # _t3594_args is a verb/ref word list by construction
    if [ -n "$_t3594_py" ] && _t3594_ok=$(PROJECT_ROOT="$_t3594_root" python3 "$_t3594_py" prepush "$_t3594_remote" $_t3594_args 2>&1); then
        echo "Tier 0 action approval consumed (T-3594):" >&2
        printf '%s\n' "$_t3594_ok" | sed 's/^/  /' >&2
    else
        echo "" >&2
        echo "ERROR: Push blocked — forced update or ref deletion without a Tier 0 approval (T-3594):" >&2
        printf '%s\n' "$_t3594_lines" >&2
        echo "" >&2
        if [ -z "$_t3594_py" ]; then
            echo "  The approval module (lib/tier0_action.py) was not found, so no approval" >&2
            echo "  can be checked — refusing (fail closed). Run 'fw upgrade' / 'fw vendor'." >&2
        else
            echo "  This is enforced at git pre-push, so it applies however the push was" >&2
            echo "  launched (typed, script, make). A request has been recorded; to approve" >&2
            echo "  it, the operator (human-only) runs:" >&2
            echo "    cd $_t3594_root && $_t3594_fw tier0 approve" >&2
            echo "  then push again. One approval covers one ref update, once, for a bounded time." >&2
        fi
        echo "" >&2
        echo "  Limit: any path that skips client-side hooks skips this one too —" >&2
        echo "  'git push --no-verify', a core.hooksPath override (-c, an included file, or" >&2
        echo "  a config file chosen by HOME / XDG_CONFIG_HOME / GIT_CONFIG_*), plumbing (send-pack) or" >&2
        echo "  forge-API ref updates. Typed, --no-verify and core.hooksPath are Tier 0;" >&2
        echo "  inside a script none of them is seen. Server-side branch and tag" >&2
        echo "  protection (e.g. OneDev) is the stronger control — an operator decision." >&2
        echo "" >&2
        exit 1
    fi
fi

while IFS=' ' read -r _local_ref _local_sha _remote_ref _remote_sha; do
    [ -z "$_local_ref" ] && continue
    # Skip deletions (local_sha is all zeros)
    [ "$_local_sha" = "$_zero" ] && continue
    # Only check branch refs — tags carry their own version meaning
    case "$_local_ref" in refs/heads/*) ;; *) continue ;; esac
    # Read VERSION from local commit being pushed
    _local_ver=$(git show "$_local_sha:VERSION" 2>/dev/null | tr -d '[:space:]')
    [ -z "$_local_ver" ] && continue
    # Read VERSION from remote tip if known; if remote_sha is zero, this is a
    # new branch — fall back to comparing against $_local_sha~1's VERSION.
    if [ "$_remote_sha" = "$_zero" ]; then
        _remote_ver=$(git show "$_local_sha~1:VERSION" 2>/dev/null | tr -d '[:space:]')
    else
        _remote_ver=$(git show "$_remote_sha:VERSION" 2>/dev/null | tr -d '[:space:]')
    fi
    [ -z "$_remote_ver" ] && continue
    # Equal is OK — no change. Higher is OK — bump.
    [ "$_local_ver" = "$_remote_ver" ] && continue
    # Lower fails: sort -V says first is lower-or-equal; if remote sorts BEFORE
    # local, local is higher → ok. If local sorts before remote, local is lower
    # → check forward-in-time via ancestor relation (T-1829).
    _first=$(printf '%s\n%s\n' "$_local_ver" "$_remote_ver" | sort -V | head -1)
    if [ "$_first" = "$_local_ver" ] && [ "$_local_ver" != "$_remote_ver" ]; then
        # T-1829: tag-counter reset (e.g. v1.6.2 created after v1.5.X stamping)
        # drops <commits-since-tag> back to 0, making local-VERSION numerically
        # less than remote-VERSION despite local being forward in commit time.
        # If the remote sha is locally known AND is an ancestor of local sha,
        # the push is genuinely forward — allow. Otherwise fall back to the
        # strict-block behaviour that T-1602 motivated (HEAD-reset rollback,
        # local-is-ancestor-of-remote shape).
        if [ "$_remote_sha" != "$_zero" ] \
           && git cat-file -e "$_remote_sha" 2>/dev/null \
           && git merge-base --is-ancestor "$_remote_sha" "$_local_sha" 2>/dev/null; then
            :   # forward in commit time despite VERSION decrease — allow
        else
            _block_lines="${_block_lines}${_block_lines:+
}  ${_local_ref#refs/heads/}: VERSION ${_local_ver} < remote ${_remote_ver}"
        fi
    fi
done <<EOF
${_stdin_buf}
EOF
if [ -n "$_block_lines" ]; then
    echo "" >&2
    echo "ERROR: Push blocked — VERSION monotonicity violation:" >&2
    printf '%s\n' "$_block_lines" >&2
    echo "" >&2
    echo "VERSION rolled back without authorization (T-1603)." >&2
    echo "Origin: T-1602 surfaced cc38e98f5 silent rollback (1.5.463 → 1.5.19)." >&2
    echo "" >&2
    echo "If this is intentional (rare — major-version reset, etc.):" >&2
    echo "  Bypass: git push --no-verify (Tier 0 protected, logged)" >&2
    echo "" >&2
    exit 1
fi

# T-1593 (T-1591/T-1592 RCA Prevention #2): Reject lightweight tag pushes.
# Annotated-vs-lightweight tag SHA mismatch caused 22h+ of broken AEF→GitHub
# mirror builds (T-1591 RCA). Lightweight tags are commits; annotated tags are
# tag objects with their own SHA. Mixing them across remotes guarantees mirror
# failure on force=false, and silent SHA-drift even on force=true.
# Read git's stdin format: "<local-ref> <local-sha> <remote-ref> <remote-sha>"
# stdin already consumed into $_stdin_buf above (T-1603); re-feed via heredoc.
_lw_tags=""
while IFS=' ' read -r _local_ref _local_sha _remote_ref _remote_sha; do
    [ -z "$_local_ref" ] && continue
    case "$_local_ref" in
        refs/tags/*)
            # Skip deletions (local_sha is all zeros)
            case "$_local_sha" in 0000000000000000000000000000000000000000) continue ;; esac
            _tag_type=$(git cat-file -t "$_local_sha" 2>/dev/null || echo "")
            if [ "$_tag_type" = "commit" ]; then
                _lw_tags="${_lw_tags} ${_local_ref#refs/tags/}"
            fi
            ;;
    esac
done <<EOF
${_stdin_buf}
EOF

if [ -n "$_lw_tags" ]; then
    echo "" >&2
    echo "ERROR: Push blocked — lightweight tag(s) detected:" >&2
    for _t in $_lw_tags; do
        echo "  - $_t" >&2
    done
    echo "" >&2
    echo "Lightweight tags break OneDev→GitHub mirror (T-1591/T-1592)." >&2
    echo "Recreate as annotated:" >&2
    for _t in $_lw_tags; do
        echo "  git tag -d $_t && git tag -a $_t -m \"Release $_t\"" >&2
    done
    echo "" >&2
    echo "Bypass: git push --no-verify (Tier 0 protected)" >&2
    exit 1
fi

# Find project root (where .git is) and export for audit script
PROJECT_ROOT="$(git rev-parse --show-toplevel)"
export PROJECT_ROOT

# T-1610: YAML well-formedness gate for tracked .context/project/*.yaml.
# Origin: T-1599 surfaced concerns.yaml corruption (consumer-local writer landed
# `- id: G-XXX` outside parent mapping) — survived all gates until downstream
# loaders failed silently. Block at push so corruption can't cross-fan-out to
# consumers. yaml.safe_load with sys.argv path (not f-string interpolation) so
# odd characters in paths don't break the check.
_yaml_failures=""
for _y in "$PROJECT_ROOT"/.context/project/*.yaml; do
    [ -f "$_y" ] || continue
    if ! python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" "$_y" 2>/dev/null; then
        _err=$(python3 -c "
import yaml, sys
try:
    yaml.safe_load(open(sys.argv[1]))
except yaml.YAMLError as e:
    msg = str(e).splitlines()[0] if str(e) else 'unknown YAML error'
    print(msg)
" "$_y" 2>&1 | head -1)
        _yaml_failures="${_yaml_failures}
  - ${_y##*/}: ${_err}"
    fi
done
if [ -n "$_yaml_failures" ]; then
    echo "" >&2
    echo "ERROR: Push blocked — YAML parse failure in tracked project file(s):" >&2
    printf '%s\n' "$_yaml_failures" >&2
    echo "" >&2
    echo "Origin: T-1599/T-1610 — silent .context/project/*.yaml corruption" >&2
    echo "must not cross-fan-out to consumer projects." >&2
    echo "" >&2
    echo "Fix the YAML, then push again." >&2
    echo "Bypass: git push --no-verify (Tier 0 protected, logged)" >&2
    exit 1
fi

# T-2240: Self-vendor drift gate (F2 N×M closure).
# Origin: T-2095 extracted _self_vendor_libs() into `fw vendor self`; T-2232 made
# the in-consumer upgrade path durable via .upstream sentinel; T-2239 split the
# dry-run wording ("would sync" vs "synced"). The gap T-2240 closes: editing
# lib/*.sh without running `fw vendor self` leaves the vendored copy at
# .agentic-framework/lib/ stale. `fw upgrade` is the only flow that catches it,
# and upgrade is not part of the push flow — so consumers that vendor from
# origin/master inherit the stale lib/ silently.
#
# Guard 1: only run in the framework repo (consumers have no root-level bin/fw —
# their fw lives at .agentic-framework/bin/fw and they don't have a vendored
# .agentic-framework/lib/ to drift). Consumer-safe by construction.
# Guard 2: FW_SKIP_SELF_VENDOR_CHECK=1 bypass for legitimate skip scenarios
# (e.g. release prep where vendor refresh is the next commit). Tier-2 visibility
# via stderr WARN — matches existing hook pattern (no separate log writes).
# T-3125: the detector above judges the WORKING TREE; the property this gate
# protects is about the PUSHED REF. `fw vendor self --dry-run` compares
# working-tree source against working-tree vendored copies, so ANY session with
# an uncommitted edit to a vendored-class file blocked EVERY other session's
# push, with no exit but a Tier-2 or Tier-0 bypass. Observed live 2026-08-23: 19
# commits held for hours by a concurrent session's uncommitted bin/fw and
# agents/audit/audit.sh — for both, `git show HEAD:<src>` was byte-identical to
# the vendored blob. The ref being pushed was clean; the block was false.
#
# So the dry-run stays as the cheap DETECTOR, and these two helpers decide
# whether the drift it found actually exists in the COMMITTED tree.
#
# _t3125_vendor_class mirrors the subtrees `fw vendor self --check` syncs. T-5823:
# bin/ lib/ agents/ web/ policy/ tools/ count whole, minus the do_vendor excludes
# lib/self-vendor-files.sh honours; the extension lists that stood here let a
# committed-stale web/requirements.txt through. It stays a MIRROR because it judges
# paths in a ref, not files on disk. A class listed here that vendor-self does not
# sync could hold a real push, so keep it conservative. VERSION is excluded on
# purpose: it is sync-only, outside --check, and is rewritten on every commit.
_t3125_vendor_class() {
    case "$1" in
        *.pyc|*/.DS_Store|*/__pycache__/*|*/node_modules/*) return 1 ;;
        lib/ts/src/*|lib/ts/tsconfig.json|lib/ts/package.json|lib/ts/package-lock.json) return 1 ;;
        bin/*|lib/*|agents/*|web/*|policy/*|tools/*) return 0 ;;
        .tasks/templates/*.md)                      return 0 ;;
    esac
    # Designer class: only the build the ref's own pin names. The vendored tree
    # deliberately prunes superseded builds, so matching vendor/designer/*.html
    # would report 8 permanent phantoms and never let the gate downgrade.
    [ -n "$_t3125_pinned_designer" ] && [ "$1" = "$_t3125_pinned_designer" ] && return 0
    return 1
}

# Prints every class-matching source path whose vendored counterpart in $1 is
# missing or different. Walks SOURCE paths (not the vendored tree) because that
# is what vendor-self iterates: it syncs when the destination is absent OR
# differs, so a newly committed lib/foo.sh that was never vendored is drift and
# must still BLOCK. One `git ls-tree` fork, compared in-memory by blob sha.
_t3125_committed_drift() {
    local _ref="$1" _line _meta _path _sha
    declare -A _t3125_blob
    while IFS= read -r -d '' _line; do
        _meta="${_line%%$'\t'*}"
        _path="${_line#*$'\t'}"
        _sha="${_meta##* }"
        _t3125_blob["$_path"]="$_sha"
    done < <(git -C "$PROJECT_ROOT" ls-tree -r -z "$_ref" 2>/dev/null)
    _t3125_pinned_designer=$(git -C "$PROJECT_ROOT" show "$_ref:policy/designer-pin.yaml" 2>/dev/null \
        | grep -E '^vendored_path:' | head -1 \
        | sed -e 's/^vendored_path:[[:space:]]*//' -e 's/#.*//' -e 's/^"//' -e 's/"[[:space:]]*$//' -e 's/[[:space:]]*$//')
    for _path in "${!_t3125_blob[@]}"; do
        case "$_path" in .agentic-framework/*) continue ;; esac
        _t3125_vendor_class "$_path" || continue
        if [ "${_t3125_blob[.agentic-framework/$_path]:-}" != "${_t3125_blob[$_path]}" ]; then
            # T-5823: a copy the ref lacks because .gitignore covers it (*.png and
            # web/static/logo.png) is never committed by a sync, so it would hold
            # every push. Not drift.
            if [ -z "${_t3125_blob[.agentic-framework/$_path]:-}" ] \
                && git -C "$PROJECT_ROOT" check-ignore -q ".agentic-framework/$_path" 2>/dev/null; then
                continue
            fi
            printf '%s\n' "$_path"
        fi
    done
}

if [ -x "$PROJECT_ROOT/bin/fw" ] && [ -d "$PROJECT_ROOT/.agentic-framework/lib" ]; then
    if [ "${FW_SKIP_SELF_VENDOR_CHECK:-0}" = "1" ]; then
        echo "" >&2
        echo "WARN: Self-vendor drift check skipped (FW_SKIP_SELF_VENDOR_CHECK=1)" >&2
        echo "  Class: T-2240/T-2241 — vendored .agentic-framework/ may diverge from source" >&2
        echo "" >&2
    else
        _sv_out=$("$PROJECT_ROOT/bin/fw" vendor self --dry-run 2>&1 || true)
        if echo "$_sv_out" | grep -q "would sync"; then
            # T-3125: which ref is actually being pushed? git feeds pre-push
            # "<local-ref> <local-sha> <remote-ref> <remote-sha>" on stdin, already
            # buffered into $_stdin_buf by the T-1603 block above. Take the first
            # non-deletion branch sha — that is the tree consumers will vendor.
            # Fall back to HEAD when stdin carried nothing usable (manual
            # invocation, tag-only push, deletion): HEAD is the closest committed
            # approximation, and it is still strictly better than the working
            # tree, which is what the false positive was made of.
            _t3125_ref=""
            while IFS=' ' read -r _t3125_lref _t3125_lsha _t3125_rref _t3125_rsha; do
                [ -z "$_t3125_lref" ] && continue
                [ "$_t3125_lsha" = "$_zero" ] && continue
                case "$_t3125_lref" in refs/heads/*) ;; *) continue ;; esac
                _t3125_ref="$_t3125_lsha"
                break
            done <<EOF
$_stdin_buf
EOF
            [ -n "$_t3125_ref" ] || _t3125_ref="HEAD"
            _sv_committed=$(_t3125_committed_drift "$_t3125_ref")

            if [ -n "$_sv_committed" ]; then
                echo "" >&2
                echo "ERROR: Push blocked — self-vendor drift detected (T-2240):" >&2
                echo "" >&2
                echo "$_sv_out" | grep "would sync" | head -3 >&2
                echo "" >&2
                echo "Vendored .agentic-framework/ is stale; see the 'would sync' line(s)" >&2
                echo "above for the affected class(es). Consumers that vendor from origin" >&2
                echo "would inherit the divergence silently." >&2
                echo "" >&2
                echo "Stale in the COMMITTED tree being pushed (T-3125), first 5:" >&2
                printf '%s\n' "$_sv_committed" | head -5 | sed 's/^/  /' >&2
                echo "" >&2
                echo "Fix:" >&2
                echo "  cd $PROJECT_ROOT && bin/fw vendor self && git add .agentic-framework/ && git commit -m 'T-XXX: refresh vendored copies'" >&2
                echo "" >&2
                echo "Bypass (logged Tier-2):" >&2
                echo "  FW_SKIP_SELF_VENDOR_CHECK=1 git push" >&2
                echo "Bypass (Tier 0):" >&2
                echo "  git push --no-verify" >&2
                echo "" >&2
                exit 1
            fi

            echo "" >&2
            echo "WARN: Self-vendor drift is working-tree-only — push allowed (T-3125)" >&2
            echo "  Affected class(es):" >&2
            echo "$_sv_out" | grep "would sync" | head -3 | sed 's/^ */    /' >&2
            echo "  The tree being pushed ($_t3125_ref) is IN SYNC: every vendored-class" >&2
            echo "  file matches its vendored copy in that commit, so consumers vendoring" >&2
            echo "  from origin inherit nothing stale. The drift above lives only in" >&2
            echo "  uncommitted edits — yours or a concurrent session's." >&2
            # T-3165: point at the NARROWED invocation. The bare form used to sweep
            # every dirty vendored-class file, including a concurrent task's, so this
            # remedy for your drift silently staged someone else's unfinished work.
            # `fw vendor self` now withholds those by default and names them; naming
            # your own paths is what actually clears the gate.
            echo "  Before COMMITTING your edits, sync only YOUR files:" >&2
            echo "    FW_VENDOR_ONLY=\"<your-path> <your-path>\" bin/fw vendor self" >&2
            echo "  The bare form withholds any dirty file you did not name and lists it," >&2
            echo "  so you no longer have to already know which files are someone else's." >&2
            echo "" >&2
        fi
    fi
fi

# T-2294: MCP manifest drift gate (arc-010 sibling to T-2240).
# Origin: T-2293 commit 7e647bd1e leaked a bats artefact (fake_drift_tool_t2290)
# into agents/mcp/framework-mcp-manifest.json because the test's prior crash had
# polluted tool-set.yaml. The push went through clean — no manifest drift gate
# existed. This block runs `fw mcp check` (T-2293) and refuses push on non-zero
# exit. Catches both real edit-drift (developer forgot `fw mcp emit-manifest`)
# and test-artefact leaks.
#
# Guard: framework repo only (consumers have no agents/mcp/manifest.py source).
# Bypass: FW_SKIP_MCP_DRIFT_CHECK=1 (sibling to FW_SKIP_SELF_VENDOR_CHECK) and
# --no-verify per L-399 producer/consumer-parity discipline. Block message
# names both mechanisms (T-1890).
if [ -x "$PROJECT_ROOT/bin/fw" ] && [ -f "$PROJECT_ROOT/agents/mcp/manifest.py" ]; then
    if [ "${FW_SKIP_MCP_DRIFT_CHECK:-0}" = "1" ]; then
        echo "" >&2
        echo "WARN: MCP manifest drift check skipped (FW_SKIP_MCP_DRIFT_CHECK=1)" >&2
        echo "  Class: T-2294 — agents/mcp/framework-mcp-manifest.json may diverge from tool-set.yaml" >&2
        echo "" >&2
    else
        _mcp_out=$("$PROJECT_ROOT/bin/fw" mcp check 2>&1 || true)
        _mcp_exit=$("$PROJECT_ROOT/bin/fw" mcp check >/dev/null 2>&1; echo $?)
        if [ "$_mcp_exit" != "0" ]; then
            echo "" >&2
            echo "ERROR: Push blocked — MCP manifest drift detected (T-2294):" >&2
            echo "" >&2
            echo "$_mcp_out" | head -3 >&2
            echo "" >&2
            echo "agents/mcp/framework-mcp-manifest.json is out of sync with" >&2
            echo "policy/capability-overlay/tool-set.yaml. Consumers reading the" >&2
            echo "manifest as a capability gate would see the stale tool catalogue." >&2
            echo "" >&2
            echo "Fix:" >&2
            echo "  cd $PROJECT_ROOT && bin/fw mcp emit-manifest && git add agents/mcp/framework-mcp-manifest.json && git commit -m 'T-XXX: refresh MCP manifest'" >&2
            echo "" >&2
            echo "Bypass (logged Tier-2):" >&2
            echo "  FW_SKIP_MCP_DRIFT_CHECK=1 git push" >&2
            echo "Bypass (Tier 0):" >&2
            echo "  git push --no-verify" >&2
            echo "" >&2
            exit 1
        fi
    fi
fi

# Resolve audit script. Priority (T-1396):
#   1. .framework.yaml -> framework_path (explicit consumer config)
#   2. $PROJECT_ROOT/agents/audit/audit.sh (framework repo: source-of-truth)
#   3. $PROJECT_ROOT/.agentic-framework/agents/audit/audit.sh (vendored bootstrap fallback)
# Root-level agents/ only exists in the framework repo itself; preferring it when
# present ensures the framework-repo pre-push hook runs HEAD's audit, not the
# stale vendored bootstrap copy.
AUDIT_SCRIPT=""
if [ -f "$PROJECT_ROOT/.framework.yaml" ]; then
    FW_PATH=$(grep "^framework_path:" "$PROJECT_ROOT/.framework.yaml" 2>/dev/null | sed 's/framework_path:[[:space:]]*//')
    if [ -n "$FW_PATH" ] && [ -f "$FW_PATH/agents/audit/audit.sh" ]; then
        AUDIT_SCRIPT="$FW_PATH/agents/audit/audit.sh"
    fi
fi
if [ -z "$AUDIT_SCRIPT" ] && [ -f "$PROJECT_ROOT/agents/audit/audit.sh" ]; then
    AUDIT_SCRIPT="$PROJECT_ROOT/agents/audit/audit.sh"
fi
if [ -z "$AUDIT_SCRIPT" ] && [ -f "$PROJECT_ROOT/.agentic-framework/agents/audit/audit.sh" ]; then
    AUDIT_SCRIPT="$PROJECT_ROOT/.agentic-framework/agents/audit/audit.sh"
fi

# Skip if audit script not found anywhere
if [ -z "$AUDIT_SCRIPT" ]; then
    echo "ERROR: Audit script not found"
    echo "  Checked: .framework.yaml -> framework_path"
    echo "  Checked: $PROJECT_ROOT/agents/audit/audit.sh"
    echo "  Checked: $PROJECT_ROOT/.agentic-framework/agents/audit/audit.sh"
    echo "  Push blocked — fix framework path or install audit agent"
    exit 1
fi

# Stamp VERSION file from git describe (T-648: git-derived versioning)
#
# T-3821: only an UNTRACKED (generated) VERSION is stamped. A tracked VERSION
# has exactly one writer, `fw release` (tag-as-canonical, T-3242). Stamping it
# here rewrote the working tree to <major.minor>.<commits> on every push, so
# after any push it disagreed with the commit, the release's reconcile commit
# went empty, and v1.8.0 attempt 2 refused. `fw version` does not need the
# file in a git checkout — it derives the same string from git describe.
_version=""
if git -C "$PROJECT_ROOT" ls-files --error-unmatch VERSION >/dev/null 2>&1; then
    echo "VERSION is tracked — not stamped (fw release is its only writer, T-3821)"
else
    # T-4431: same exclude as lib/release-tags.sh — a -be tag is not a release
    _version=$(git describe --tags --match 'v[0-9]*' --exclude '*-be.*' 2>/dev/null) || true
fi
if [ -n "$_version" ]; then
    _version="${_version#v}"
    # T-2961: same grammar as bin/fw _derive_version (T-4055) — v1.8.9-92-gabc
    # → 1.8.9+92.gabc. The old <major.minor>.<commits> form dropped the tag's
    # patch, so the third field was a distance that reset at every tag and
    # 1.8.92 read "newer" than 1.8.10 (T-2925).
    if [[ "$_version" =~ ^([0-9]+\.[0-9]+\.[0-9]+)-([0-9]+)-(g[0-9a-f]+)$ ]]; then
        _stamped="${BASH_REMATCH[1]}+${BASH_REMATCH[2]}.${BASH_REMATCH[3]}"
    else
        _stamped="$_version"
    fi
    echo "$_stamped" > "$PROJECT_ROOT/VERSION"
    # T-1252 (G-006): do NOT stamp .agentic-framework/VERSION — the vendored
    # framework's VERSION must reflect the framework release that was vendored,
    # not the consumer project's version.
    echo "VERSION stamped: $_stamped"
fi

echo ""
echo "=== Pre-Push Audit Check ==="
echo ""

# T-5342 (G-138): hand the audit the pushed range, so it can run the unit test
# files those commits touch. One A..B per pushed branch update; tags and
# deletions are skipped. A new branch ranges from the parent of its oldest
# commit no remote has.
FW_PUSH_RANGE=""
while IFS=' ' read -r _pr_lref _pr_lsha _pr_rref _pr_rsha; do
    [ -n "$_pr_lsha" ] || continue
    [ "$_pr_lsha" = "$_zero" ] && continue
    case "$_pr_lref" in refs/tags/*) continue ;; esac
    if [ "$_pr_rsha" != "$_zero" ] && git cat-file -e "$_pr_rsha^{commit}" 2>/dev/null; then
        FW_PUSH_RANGE="$FW_PUSH_RANGE $_pr_rsha..$_pr_lsha"
    else
        _pr_first=$(git rev-list --reverse "$_pr_lsha" --not --remotes 2>/dev/null | head -n 1)
        if [ -n "$_pr_first" ] && git cat-file -e "$_pr_first^" 2>/dev/null; then
            FW_PUSH_RANGE="$FW_PUSH_RANGE $_pr_first^..$_pr_lsha"
        fi
    fi
done <<EOF
${_stdin_buf}
EOF
FW_PUSH_RANGE="${FW_PUSH_RANGE# }"
export FW_PUSH_RANGE

# T-862: Run fast audit subset for pre-push (full audit takes >90s with 100+ tasks)
# Structure checks: dirs exist, YAML parses, fabric valid — fast and catches real breaks
#
# T-3126: the output is captured as well as shown, because the FAIL verdict alone
# does not say WHICH TREE the failure lives in. The audit reads the working tree;
# this gate decides a REF operation. `tee` keeps the run streaming to the operator
# (it takes tens of seconds) while PIPESTATUS preserves the audit's own exit code —
# the whole point of the exit-75 branch below is that the pipeline's exit code must
# not be substituted for the audit's.
_t3126_out=$(mktemp -t fw-prepush-audit-XXXXXX 2>/dev/null || echo "")
# T-4526: an interrupted push (Ctrl-C mid-audit) skipped every rm below and left
# the capture behind. The rm calls stay; this covers the paths that miss them.
# $BASHPID, not $$: the hook body runs in a ( ... ) subshell (T-4515).
if [ -n "$_t3126_out" ]; then
    trap 'rm -f "$_t3126_out"' EXIT
    trap 'rm -f "$_t3126_out"; trap - INT; kill -INT $BASHPID' INT
    trap 'rm -f "$_t3126_out"; trap - TERM; kill -TERM $BASHPID' TERM
fi

# T-3297: one audit attempt — shared by the first run and the bounded-wait
# retries below. Sets $audit_exit; captures to $_t3126_out when available.
_t3297_run_audit() {
    if [ -n "$_t3126_out" ]; then
        "$AUDIT_SCRIPT" --section structure 2>&1 | tee "$_t3126_out"
        audit_exit=${PIPESTATUS[0]}
    else
        # mktemp unavailable: run exactly as before. No capture means no scope line,
        # and the gate below treats a missing scope line as "block" — degraded to the
        # pre-T-3126 behaviour, never to something weaker.
        "$AUDIT_SCRIPT" --section structure
        audit_exit=$?
    fi
}
_t3297_run_audit

# T-3297 / OBS-305: bounded wait for the audit lock before giving up.
# The exit-75 BLOCK below is correct (a gate that did not run is not a gate that
# passed — T-2930), but its original premise ("the cron audit finishes within a
# minute or two") decayed: structural-30m cron audits stack when a run overlaps
# the next trigger, so the lock can stay held for many minutes and every push
# contends (observed 2026-08-16: 3 concurrent framework audits + 2 from another
# project). Waiting a bounded window converts most contention hits into a short
# pause instead of a failed push, without weakening the no-false-pass rule:
# window exhausted → the same BLOCK as before, verbatim in effect.
# T-3421: the 90s default decayed the same way T-3297's "minute or two" did —
# the structure audit this gate runs measures ~292s in the timing ledger, so a
# 90s window expired before the audit it waited for could finish, and every
# contended push failed and re-ran a fresh 292s audit against the next pusher.
# The default is now DERIVED from the last measured structure duration
# (lib/prepush-lock-wait.sh: 1.25x, clamped [90,600], 360 without a ledger).
# An explicit FW_PREPUSH_LOCK_WAIT still wins, exactly as before.
_t3297_wait_source="FW_PREPUSH_LOCK_WAIT"
if [ -n "${FW_PREPUSH_LOCK_WAIT:-}" ]; then
    _t3297_wait="$FW_PREPUSH_LOCK_WAIT"
else
    _t3297_wait=""
    if [ -f "$FRAMEWORK_ROOT/lib/prepush-lock-wait.sh" ]; then
        # shellcheck source=/dev/null
        . "$FRAMEWORK_ROOT/lib/prepush-lock-wait.sh"
        _t3297_wait="$(fw_prepush_lock_wait_default "$PROJECT_ROOT" 2>/dev/null)"
        _t3297_wait_source="derived from .context/audits/full-audit-timing.yaml (T-3421)"
    fi
    if [ -z "$_t3297_wait" ]; then
        _t3297_wait=360
        _t3297_wait_source="fallback default (T-3421)"
    fi
fi
case "$_t3297_wait" in ''|*[!0-9]*) _t3297_wait=360; _t3297_wait_source="fallback default (T-3421)" ;; esac
_t3297_lock_file="$PROJECT_ROOT/.context/locks/audit.lock"
# Probe mirrors audit.sh's own arm selection: flock when available, else the
# fallback lock file's existence. The flock arm never unlinks the lock file
# (T-3298: flock binds an inode, the path is a permanent rendezvous point), so a
# transient `flock -n <file> -c true` is a safe held/free probe.
_t3297_lock_free() {
    if command -v flock >/dev/null 2>&1; then
        [ -e "$_t3297_lock_file" ] || return 0
        flock -n "$_t3297_lock_file" -c true 2>/dev/null
    else
        [ ! -f "$_t3297_lock_file" ]
    fi
}
# T-4542: name the holder. audit.sh writes pid/since/job to audit.lock.holder when
# it takes the lock; the record counts only while that pid is alive. Without this
# a contended push read as a silent hang (field report from 1409-sprind).
_t4542_holder_desc() {
    _t4542_hf="$PROJECT_ROOT/.context/locks/audit.lock.holder"
    _t4542_hpid=$(sed -n 's/^pid=//p' "$_t4542_hf" 2>/dev/null | head -1)
    case "$_t4542_hpid" in ''|*[!0-9]*) echo "holder unknown (no holder record)"; return 0 ;; esac
    if ! kill -0 "$_t4542_hpid" 2>/dev/null; then
        echo "holder unknown (recorded pid $_t4542_hpid has exited)"
        return 0
    fi
    _t4542_hsince=$(sed -n 's/^since=//p' "$_t4542_hf" 2>/dev/null | head -1)
    _t4542_hjob=$(sed -n 's/^job=//p' "$_t4542_hf" 2>/dev/null | head -1)
    case "$_t4542_hsince" in ''|*[!0-9]*) _t4542_hage="?" ;; *) _t4542_hage=$(( $(date +%s) - _t4542_hsince )) ;; esac
    echo "held by pid $_t4542_hpid (${_t4542_hjob:-job unknown}) for ${_t4542_hage}s"
}
# T-4542: progress cadence while waiting (seconds); the first line prints at once.
_t4542_progress="${FW_PREPUSH_LOCK_PROGRESS:-30}"
case "$_t4542_progress" in ''|*[!0-9]*|0) _t4542_progress=30 ;; esac
_t4542_waiting_file="$PROJECT_ROOT/.context/locks/push-waiting"
_t3297_waited=0
if [ "$audit_exit" -eq 75 ] && [ "$_t3297_wait" -gt 0 ]; then
    # stderr is unbuffered and is what git shows for a hook; say it there first.
    echo "" >&2
    echo "Audit lock held — waiting up to ${_t3297_wait}s for it to free (FW_PREPUSH_LOCK_WAIT=$_t3297_wait, 0 disables)..." >&2
    echo "  lock $(_t4542_holder_desc)" >&2
    # T-4542: while this marker names a live pid, cron audits yield instead of
    # re-taking the lock (agents/audit/audit.sh), so the push cannot be starved by
    # back-to-back cron runs. Removed when the wait ends, or on any exit.
    mkdir -p "$PROJECT_ROOT/.context/locks" 2>/dev/null
    printf 'pid=%s\nsince=%s\n' "$$" "$(date +%s)" > "$_t4542_waiting_file" 2>/dev/null
    # ($$ is the hook process — alive for the whole push; the body is a subshell.)
    trap 'rm -f "$_t4542_waiting_file" ${_t3126_out:+"$_t3126_out"}' EXIT
    trap 'rm -f "$_t4542_waiting_file" ${_t3126_out:+"$_t3126_out"}; trap - INT; kill -INT $BASHPID' INT
    trap 'rm -f "$_t4542_waiting_file" ${_t3126_out:+"$_t3126_out"}; trap - TERM; kill -TERM $BASHPID' TERM
    _t3297_start=$(date +%s)
    _t3297_deadline=$(( _t3297_start + _t3297_wait ))
    _t4542_next_note=$(( _t3297_start + _t4542_progress ))
    _t3297_blind=0
    while [ "$audit_exit" -eq 75 ] && [ "$(date +%s)" -lt "$_t3297_deadline" ]; do
        if [ "$(date +%s)" -ge "$_t4542_next_note" ]; then
            echo "  still waiting ($(( $(date +%s) - _t3297_start ))s of ${_t3297_wait}s) — lock $(_t4542_holder_desc)" >&2
            _t4542_next_note=$(( _t4542_next_note + _t4542_progress ))
        fi
        if _t3297_lock_free; then
            # Lock looks free — retry now. The retry may still lose the
            # re-acquire race and return 75 again; keep waiting if so.
            _t3297_run_audit
            if [ "$audit_exit" -eq 75 ]; then
                _t3297_blind=$(( _t3297_blind + 1 ))
                # Probe says free yet the audit still reports contention: the
                # contended lock is not one this probe can observe (a vendored
                # audit resolving a different CONTEXT_DIR, an exotic host).
                # Waiting blind burns the window for nothing — give up after 2
                # consecutive blind retries and fall through to the BLOCK.
                [ "$_t3297_blind" -ge 2 ] && break
            fi
        else
            _t3297_blind=0
        fi
        [ "$audit_exit" -eq 75 ] && sleep 1
    done
    _t3297_waited=$(( $(date +%s) - _t3297_start ))
    rm -f "$_t4542_waiting_file"
fi

# T-3297: Tier-2 log writer for the contention-only bypass (same entry shape as
# lib/review.sh:_log_empty_recommendation_bypass and the other gate writers).
_t3297_log_bypass() {
    _t3297_log_dir="$PROJECT_ROOT/.context/working"
    mkdir -p "$_t3297_log_dir" 2>/dev/null || return 0
    _t3297_task=$(sed -n 's/^current_task:[[:space:]]*//p' "$_t3297_log_dir/focus.yaml" 2>/dev/null | head -1)
    {
        echo "- timestamp: '$(date -u +'%Y-%m-%dT%H:%M:%SZ')'"
        echo "  task: '${_t3297_task:-unknown}'"
        echo "  flag: 'FW_PUSH_SKIP_AUDIT_ON_CONTENTION=1'"
        echo "  caller: 'pre-push audit gate (T-3297)'"
        echo "  reason: 'audit lock contention (exit 75) — no verdict produced; contention-only Tier-2 skip after ${_t3297_waited:-0}s wait'"
    } >> "$_t3297_log_dir/.gate-bypass-log.yaml" 2>/dev/null || true
}

# Parse the T-3126 partition. Absent line, unparseable count, or no capture at all
# → _t3126_ref_fails stays empty → the FAILURES branch blocks, exactly as before.
_t3126_ref_fails=""
_t3126_wt_fails=""
if [ -n "$_t3126_out" ] && [ -f "$_t3126_out" ]; then
    _t3126_scope_line=$(grep -E '^AUDIT-SCOPE: ' "$_t3126_out" 2>/dev/null | tail -1)
    if [ -n "$_t3126_scope_line" ]; then
        _t3126_ref_fails=$(printf '%s\n' "$_t3126_scope_line" | sed -n 's/.*[[:space:]]ref=\([0-9][0-9]*\).*/\1/p')
        _t3126_wt_fails=$(printf '%s\n' "$_t3126_scope_line" | sed -n 's/.*[[:space:]]worktree=\([0-9][0-9]*\).*/\1/p')
    fi
fi

if [ $audit_exit -eq 75 ]; then
    # T-2930 / OBS-221: 75 = EX_TEMPFAIL = the audit DID NOT RUN (lock contention).
    # This is not a pass. Before this branch existed, contention exited 0 and landed
    # in the "no failures" path, so a push during the daily audit cron was waved
    # through with the gate never having evaluated anything — observed live
    # 2026-08-11 with an invariant RED at the time.
    #
    # BLOCK rather than warn. The asymmetry is what decides it: a push blocked on
    # contention costs seconds — wait for the other audit and push again — whereas a
    # push waved through on an unevaluated gate costs whatever the unaudited commit
    # does downstream, discovered later and attributed elsewhere.
    #
    # T-3297: contention-only Tier-2 bypass. It is checked HERE, inside the
    # exit-75 branch, and nowhere else — so a real FAIL (exit 2) still blocks
    # with the env set. Skipping a gate that produced NO verdict is a logged
    # Tier-2 call; skipping one that produced a FAIL verdict would be a false
    # pass, and no env var buys that.
    if [ "${FW_PUSH_SKIP_AUDIT_ON_CONTENTION:-0}" = "1" ]; then
        _t3297_log_bypass
        echo ""
        echo "WARNING: audit COULD NOT RUN (lock contention) — push allowed by"
        echo "  FW_PUSH_SKIP_AUDIT_ON_CONTENTION=1 (Tier-2, logged to"
        echo "  .context/working/.gate-bypass-log.yaml)."
        echo "  No audit verdict exists for this push; run 'fw audit' once the lock frees."
        echo ""
    else
        echo ""
        echo "ERROR: Push blocked - audit COULD NOT RUN (another audit holds the lock)"
        echo ""
        echo "This is not an audit failure. No verdict was produced, so the gate has"
        echo "nothing to pass you on."
        echo ""
        echo "The gate waited ${_t3297_waited:-0}s of its ${_t3297_wait:-0}s window (${_t3297_wait_source:-FW_PREPUSH_LOCK_WAIT})"
        echo "for the lock to free. Cron audits can stack when a run overlaps the next"
        echo "trigger, so the lock may stay held for many minutes (T-3297); the window"
        echo "is sized from the last measured structure audit, so more than one queued"
        echo "pusher can still outlast it (T-3421)."
        echo "  Lock: $(_t4542_holder_desc)"
        echo "  Check: ls -l $PROJECT_ROOT/.context/locks/audit.lock; pgrep -af audit.sh"
        echo ""
        echo "What to do — each command works as-is from this blocked state:"
        echo "  1. Wait for the running audit(s) to finish, then push again."
        echo "  2. Wait longer in-gate:  FW_PREPUSH_LOCK_WAIT=600 git push"
        echo "       (seconds to wait for the lock; 0 disables the wait)"
        echo "  3. Tier-2 bypass, CONTENTION ONLY:  FW_PUSH_SKIP_AUDIT_ON_CONTENTION=1 git push"
        echo "       Applies only when the audit could not run (exit 75) — a real audit"
        echo "       FAIL still blocks. Logged to .context/working/.gate-bypass-log.yaml."
        echo ""
        echo "Last resort: git push --no-verify"
        echo "  (Tier 0 — prompts for human approval in agent context. Prefer 2 or 3.)"
        echo ""
        [ -n "$_t3126_out" ] && rm -f "$_t3126_out"
        exit 1
    fi
elif [ $audit_exit -eq 2 ]; then
    # T-3126: block only on REF-scoped failures.
    #
    # A worktree-scoped FAIL is real — the audit is right to report it — but it is
    # a property of uncommitted edits, untracked files, or host state, none of
    # which any git ref contains. Refusing the push does not fix it, and it is
    # routinely somebody ELSE's in-flight work: on 2026-08-23 a concurrent
    # session's uncommitted bin/fw + agents/audit/audit.sh and two untracked
    # tests/lint/*.bats files held a push of a ref containing neither.
    #
    # The downgrade requires PROOF: a scope line saying ref=0 with at least one
    # worktree-scoped failure. Anything else — no line (audit predates T-3126, or
    # the capture failed), a non-numeric count, or ref>0 — blocks.
    if [ "$_t3126_ref_fails" = "0" ] && [ -n "$_t3126_wt_fails" ] && [ "$_t3126_wt_fails" != "0" ]; then
        echo ""
        echo "WARNING: Audit FAILED, but every failure is in the WORKING TREE (T-3126)"
        echo ""
        echo "  Worktree-scoped failure(s):"
        grep -E '^AUDIT-SCOPE-WORKTREE: ' "$_t3126_out" 2>/dev/null \
            | sed -e 's/^AUDIT-SCOPE-WORKTREE: /    - /'
        echo ""
        echo "  These findings are in the WORKING TREE: uncommitted edits, untracked"
        echo "  files, or host state such as /etc/cron.d."
        echo "  They are NOT in the ref being pushed — a clean checkout of that commit"
        echo "  does not contain them."
        echo "  They are therefore NOT BLOCKING THIS PUSH."
        echo ""
        echo "  They are still real. Fix them before COMMITTING the edits that caused"
        echo "  them — or, if they are a concurrent session's, leave them to that"
        echo "  session. Details: the [FAIL] blocks above, each with a 'Scope:' line."
        echo ""
    else
        echo ""
        echo "ERROR: Push blocked - audit has FAILURES"
        echo ""
        if [ -n "$_t3126_ref_fails" ]; then
            echo "  $_t3126_ref_fails failure(s) are REF-scoped — present in the commit being"
            echo "  pushed, not just in your working tree."
        else
            echo "  Failure scope could not be determined (no AUDIT-SCOPE line — the audit"
            echo "  predates T-3126, or its output could not be captured). Blocking:"
            echo "  an undetermined scope is not a determination that the ref is clean."
        fi
        echo ""
        # T-4789 / OBS-274: name the failing checks HERE. The [FAIL] blocks are
        # ~200 lines up, so `git push | tail` showed a refusal with no cause.
        # Read back from the capture: title, first Evidence line (cut short), and
        # a worktree tag where the audit scoped it so. ANSI colour is stripped.
        if [ -n "$_t3126_out" ] && [ -f "$_t3126_out" ] && grep -q '\[FAIL\]' "$_t3126_out" 2>/dev/null; then
            echo "Failing check(s):"
            awk '
                function flush() {
                    if (t == "") return
                    n++
                    if (n <= 10) {
                        print "  - " t (wt ? "  [worktree]" : "")
                        if (e != "") print "      " e
                    }
                    t = ""; e = ""; wt = 0
                }
                { gsub(/\033\[[0-9;]*m/, "") }
                /^\[FAIL\] / { flush(); t = substr($0, 8); next }
                t != "" && e == "" && /^[[:space:]]*Evidence: / {
                    e = $0; sub(/^[[:space:]]*/, "", e)
                    if (length(e) > 140) e = substr(e, 1, 137) "..."
                    next
                }
                t != "" && /^[[:space:]]*Scope: worktree/ { wt = 1; next }
                END { flush(); if (n > 10) print "  ... and " n - 10 " more (see the audit output above)" }
            ' "$_t3126_out"
            echo ""
            echo "Fix the failing check(s) listed above before pushing"
            echo "(full Evidence and Mitigation for each are in the audit output)."
        else
            echo "Fix the issues above before pushing."
        fi
        echo ""
        echo "Bypass: git push --no-verify"
        echo "  (In agent context, Tier 0 will prompt for approval on --no-verify.)"
        echo ""
        [ -n "$_t3126_out" ] && rm -f "$_t3126_out"
        exit 1
    fi
elif [ $audit_exit -eq 1 ]; then
    echo ""
    echo "WARNING: Audit has warnings (push allowed)"
    echo "Consider addressing the issues above."
    echo ""
fi

[ -n "$_t3126_out" ] && rm -f "$_t3126_out"
exit 0
HOOK_EOF

    chmod +x "$pre_push_hook"
    _verify_hook_written "$pre_push_hook" || { install_failed=true; failed_hooks+=("$pre_push_hook"); }

    # T-3998: compare the staged hooks with the installed ones; deploy what differs.
    # T-4403: only the framework BLOCK is compared and replaced — lines outside it
    # are the consumer's (see _fw_hook_compose).
    # T-4268: an absent hook is not a differing one — a first install used to
    # print "content differs — reinstalling" for all five.
    local _names="commit-msg pre-commit pre-merge-commit post-commit pre-push" _n _differ="" _absent="" _changed=""
    if [ "$install_failed" = false ]; then
        for _n in $_names; do
            _fw_hook_block "$stage_dir/$_n" > "$stage_dir/$_n.block"
            if [ "$force" != true ] && [ ! -e "$hooks_dir/$_n" ]; then
                _differ="$_differ $_n"; _absent="$_absent $_n"
            elif [ "$force" = true ] || [ ! -x "$hooks_dir/$_n" ] \
                || ! _fw_hook_installed_block "$hooks_dir/$_n" | cmp -s "$stage_dir/$_n.block" -; then
                _differ="$_differ $_n"; _changed="$_changed $_n"
            fi
        done
        if [ -z "$_differ" ]; then
            echo -e "${GREEN}Hooks already installed (version $COMMIT_MSG_HOOK_VERSION, content identical)${NC}"
            echo "Use --force to reinstall"
            exit 0
        fi
        local existing_version
        existing_version=$(grep "^# VERSION=" "$hooks_dir/commit-msg" 2>/dev/null | cut -d= -f2)
        [ -n "$_absent" ] && echo -e "${YELLOW}Hooks not present:${_absent} — installing${NC}"
        # State the difference, not a direction (T-2852): nothing here compares ordering.
        [ "$force" = true ] || [ -z "$_changed" ] || echo -e "${YELLOW}Hook content differs:${_changed} (marker installed: ${existing_version:-none}, template: $COMMIT_MSG_HOOK_VERSION) — reinstalling${NC}"
        failed_hooks=()
        local _refused="" _rc
        for _n in $_differ; do
            _rc=0
            _fw_hook_compose "$hooks_dir/$_n" "$stage_dir/$_n.block" "$stage_dir/$_n.new" || _rc=$?
            if [ "$_rc" -eq 2 ]; then
                _refused="$_refused $_n"   # T-4515: left as it is, never disabled
            elif [ "$_rc" -eq 0 ] \
                && cp "$stage_dir/$_n.new" "$hooks_dir/$_n" 2>/dev/null && chmod +x "$hooks_dir/$_n" \
                && _fw_hook_installed_block "$hooks_dir/$_n" | cmp -s "$stage_dir/$_n.block" -; then
                :
            else
                install_failed=true; failed_hooks+=("$hooks_dir/$_n")
            fi
        done
        if [ -n "$_refused" ] && [ "$install_failed" = false ]; then
            echo -e "${RED}ERROR: hook(s) not installed:${_refused} — merging would have disabled lines that are not the framework's (see REFUSED above). They were left unchanged.${NC}" >&2
            exit 1
        fi
    fi
    commit_msg_hook="$hooks_dir/commit-msg"; pre_commit_hook="$hooks_dir/pre-commit"
    post_commit_hook="$hooks_dir/post-commit"; pre_push_hook="$hooks_dir/pre-push"
    pre_merge_commit_hook="$hooks_dir/pre-merge-commit"

    # T-2813: report actual disk state, not the write that was attempted.
    # A hook is only listed as installed once _verify_hook_written confirmed
    # it exists and is executable — a hook whose write failed is reported as
    # a failure, never silently folded into a success banner.
    if [ "$install_failed" = true ]; then
        echo -e "${RED}ERROR: hook installation failed — ${#failed_hooks[@]} of 5 hook(s) were not written:${NC}" >&2
        echo "" >&2
        for _fh in "${failed_hooks[@]}"; do
            echo "  - $_fh" >&2
        done
        echo "" >&2
        echo "Cause: the target file does not exist (or is not executable) after the" >&2
        echo "write, which means the write to the hooks directory did not complete —" >&2
        echo "most commonly because the hooks directory itself does not exist or is" >&2
        echo "not writable." >&2
        echo "" >&2
        echo "Fix:" >&2
        echo "  1. Check the resolved hooks dir exists and is writable:" >&2
        echo "       git rev-parse --git-path hooks" >&2
        echo "  2. Re-run: $(_emit_user_command "git install-hooks" 2>/dev/null || echo "fw git install-hooks")" >&2
        echo "" >&2
        exit 1
    fi

    echo -e "${GREEN}=== Hooks Installed ===${NC}"
    echo ""
    # T-4268: list the hooks this run wrote, not a fixed four.
    echo "Installed:"
    for _n in $_differ; do
        case "$_n" in
            commit-msg)       echo "  - $commit_msg_hook (task reference validation)" ;;
            pre-commit)       echo "  - $pre_commit_hook (secret-scan — T-1844)" ;;
            pre-merge-commit) echo "  - $pre_merge_commit_hook (parked-branch merge guard)" ;;
            post-commit)      echo "  - $post_commit_hook (bypass detection)" ;;
            pre-push)         echo "  - $pre_push_hook (audit before push)" ;;
        esac
    done
    echo ""
    echo "Hook behavior:"
    echo "  - Blocks commits without task references (T-XXX)"
    echo "  - Blocks commits introducing secrets (T-1844 — Azure PAT, AWS keys, SSH keys, etc.)"
    echo "  - Allows merge commits and rebases"
    echo "  - Runs audit before push (blocks on FAIL, blocks if audit could not run, warns on WARN)"
    echo "  - Bypass: $(_emit_user_command "tier0 approve") (Tier 0 protected)"
    echo "           then: git commit/push --no-verify"
}

show_hooks_help() {
    cat << EOF
Git Agent - Install Hooks Command

Usage: git.sh install-hooks [options]

Options:
  -f, --force   Force reinstall even if same version
  -h, --help    Show this help

Installs:
  - commit-msg hook: Validates task reference in commit message
  - pre-commit hook: Master-merge-only guard, task-corpus guard, secret scan,
                     and the parked-branch merge guard's conflicted-merge leg
  - post-commit hook: Detects bypasses and reminds to log them
  - pre-merge-commit hook: Refuses a merge whose source branch's governing task
                     is parked (T-3511). Does NOT fire on a fast-forward — git
                     creates no commit there, so that shape is unguarded.
  - pre-push hook: Runs audit before push (blocks on FAIL, and on could-not-run)

The hooks enforce task traceability (P-002: Structural Enforcement).

Each hook file holds the framework's checks between the markers
"# >>> agentic-framework hook" and "# <<< agentic-framework hook <<<" (T-4403).
Only that block is compared and replaced; lines you add above or below it are
kept across install-hooks and fw upgrade, and lines below it run after the
framework checks pass.

Pre-push behavior:
  - Audit FAIL (exit 2): Push blocked
  - Audit WARN (exit 1): Push allowed with warning
  - Audit PASS (exit 0): Push allowed
  - Bypass: fw tier0 approve && git push --no-verify (Tier 0 protected)
EOF
}
