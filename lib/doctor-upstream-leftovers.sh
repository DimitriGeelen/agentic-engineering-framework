#!/usr/bin/env bash
# lib/doctor-upstream-leftovers.sh — T-5623
#
# `fw doctor` check: <file>.upstream template copies left in the project by
# earlier `fw upgrade` runs (lib/upgrade_template_sync.py writes them beside a
# consumer-customised template). 150-skills-manager had be.94 and be.97 copies
# sit unmerged until they were committed by accident.
#
# Binds consumer projects: the framework repo never has these files, so there
# the check prints nothing. Advisory: WARN, never FAIL.
#
# doctor_upstream_leftovers <project_root> <days>
#   WARN (and warnings+1, do_doctor's counter via dynamic scope) when any copy is
#   older than <days>; INFO when all are newer; nothing when there are none.
#   Always returns 0.
doctor_upstream_leftovers() {
    local root="$1" days="$2" out rc=0 _fr
    _fr="${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
    case "${days:-}" in ''|*[!0-9]*) days=14 ;; esac
    [ -d "$root" ] || return 0
    # T-5855: the project's trusted read scripts are reported from here because this function
    # already runs for every project; silent when none are declared.
    if [ -f "$_fr/lib/doctor-trusted-read-scripts.sh" ]; then
        source "$_fr/lib/doctor-trusted-read-scripts.sh"
        doctor_trusted_read_scripts "$root"
    fi
    out=$(python3 "$_fr/lib/upstream_leftovers.py" doctor "$root" --days "$days" 2>&1) || rc=$?
    case "$rc" in
        0) [ -n "$out" ] && echo -e "  ${CYAN:-}INFO${NC:-}  ${out#*$'\t'}" ;;
        1) echo -e "  ${YELLOW:-}WARN${NC:-}  ${out#*$'\t'}"
           echo "         Compare each with the file beside it, keep or merge, then delete the .upstream (threshold: UPSTREAM_LEFTOVER_WARN_DAYS=$days)"
           warnings=$((${warnings:-0} + 1)) ;;
        *) echo -e "  ${YELLOW:-}WARN${NC:-}  .upstream leftover check could not run: $(printf '%s\n' "$out" | tail -1)"
           warnings=$((${warnings:-0} + 1)) ;;
    esac
    return 0
}
