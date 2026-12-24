#!/usr/bin/env bash
# lib/doctor-trusted-read-scripts.sh — T-5855
#
# `fw doctor` check: the read-only scripts a project declares in .trusted-read-scripts, which
# the no-task gate admits (agents/context/lib/safe-commands.sh, _fw_is_declared_read_script).
# Lists each entry and flags the ones the gate will refuse: missing, untracked, modified,
# reached through a symlink, or outside the project. Uses the gate's own functions, so the
# two cannot disagree. Prints nothing for a project that declares none. WARN, never FAIL.
#
# doctor_trusted_read_scripts <project_root>
#   Adds to do_doctor's `warnings` counter (dynamic scope). Always returns 0.
doctor_trusted_read_scripts() {
    local root="$1" file=".trusted-read-scripts" fr rows state entry good="" bad=0 n=0 dirty=0
    fr="${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
    [ -d "$root" ] || return 0
    # Subshell: safe-commands.sh defines many functions the doctor does not need. Rows are
    # `<state>\t<entry>`; `list` rows describe the declaration file itself.
    rows=$(
        source "$fr/agents/context/lib/safe-commands.sh" 2>/dev/null || { printf 'list\tunavailable\n'; exit 0; }
        if ! entries=$(_fw_declared_read_scripts "$root"); then
            [ -f "$root/$file" ] && printf 'list\tuncommitted\n'
            exit 0
        fi
        _fw_trust_git "$root" diff --quiet --no-ext-diff HEAD -- "$file" || printf 'list\tdirty\n'
        while IFS= read -r e; do
            [ -n "$e" ] || continue
            printf '%s\t%s\n' "$(_fw_read_script_state "$root" "$e")" "$e"
        done <<< "$entries"
    ) || true
    [ -n "$rows" ] || return 0
    while IFS=$'\t' read -r state entry; do
        case "$state:$entry" in
            list:unavailable)
                echo -e "  ${YELLOW:-}WARN${NC:-}  Trusted read scripts: check could not run (safe-commands.sh did not load)"
                warnings=$((${warnings:-0} + 1)); return 0 ;;
            list:uncommitted)
                echo -e "  ${YELLOW:-}WARN${NC:-}  Trusted read scripts: $file is not committed, so the no-task gate trusts nothing in it"
                echo "         Commit it under a task; the gate reads the version at HEAD"
                warnings=$((${warnings:-0} + 1)); return 0 ;;
            list:dirty) dirty=1; continue ;;
        esac
        n=$((n + 1))
        if [ "$state" = ok ]; then good="${good:+$good, }$entry"; else bad=$((bad + 1)); fi
    done <<< "$rows"
    if [ "$bad" -gt 0 ]; then
        echo -e "  ${YELLOW:-}WARN${NC:-}  Trusted read scripts: $bad of $n declared in $file will be refused with no task"
        while IFS=$'\t' read -r state entry; do
            case "$state" in list|ok) ;; *) echo "         - $entry: $state" ;; esac
        done <<< "$rows"
        [ -n "$good" ] && echo "         Trusted: $good"
        echo "         Commit the script unchanged, or remove its line from $file"
        warnings=$((${warnings:-0} + 1))
    elif [ "$n" -gt 0 ]; then
        echo -e "  ${GREEN:-}OK${NC:-}  Trusted read scripts ($n): $good"
    fi
    if [ "$dirty" -eq 1 ]; then
        echo -e "  ${YELLOW:-}WARN${NC:-}  Trusted read scripts: $file has uncommitted edits, which the gate ignores until committed"
        warnings=$((${warnings:-0} + 1))
    fi
    return 0
}
