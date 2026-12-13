#!/usr/bin/env bash
# agents/audit/unit-suite.sh — T-3302: scheduled tests/unit corpus run.
#
# Nothing ran tests/unit on a schedule: the daily audit's invariant-suite line
# covers tests/lint ONLY, so unit reds sat invisible until an adjacent run
# tripped over them (two found by accident on 2026-09-06 — OBS-359/OBS-360).
# This runner executes both legs of the unit corpus nightly and writes a
# machine-readable report that `fw audit` surfaces (check_unit_suite_report).
#
# Locking (A1): the runner takes its OWN overlap lock and skips (logged,
# exit 0) when it is already held. It must NEVER take the audit lock
# (.context/locks/audit.lock): tests/unit contains suites that spawn
# `audit.sh --section structure`, so a runner holding the audit lock would
# deadlock-starve the very suites it is running.
#
# Env overrides (used by tests/unit/t3302_unit_suite_schedule.bats to stay
# hermetic — the real corpus is NEVER run from the test):
#   FW_UNIT_SUITE_DIR         corpus dir      (default: <framework>/tests/unit). A dir that
#                             does not exist or holds no test files exits 3, NOT EVALUATED,
#                             and writes no report (T-4896).
#   FW_UNIT_SUITE_REPORT_DIR  report dir      (default: .context/audits/unit-suite)
#   FW_UNIT_SUITE_LOCK        lock file       (default: .context/locks/unit-suite.lock)
#   FW_UNIT_SUITE_TIMEOUT     total seconds   (default: 7200)
#   FW_UNIT_SUITE_PY_RESERVE  seconds reserved for the pytest leg (default: 1800)
#   FW_UNIT_SUITE_JOBS        files run concurrently (default: nproc/2, max 12)
#   FW_UNIT_SUITE_FILE_TIMEOUT per-file seconds cap (default: 900)
#   FW_UNIT_SUITE_TIER        fast | slow | perf (T-4377). Unset with a manifest
#                             (tests/unit/tiers.yaml) present = run all three in turn.
#   FW_UNIT_SUITE_FAST_FILE_TIMEOUT  fast tier's per-file cap (default: 120)
#
# Tiers (T-4377). fast is graded by the pre-push ratchet and writes the root
# LATEST.yaml; slow and perf write <report-dir>/slow/ and <report-dir>/perf/.
# In the fast tier a skipped test makes its file NOT DETERMINED, like a timeout.
# perf runs serially. Membership is declared in tests/unit/tiers.yaml; see
# agents/audit/unit_tier.py.
#
# Per-file execution (T-3602, OBS-587). The run used to be ONE `bats tests/unit`
# process under one 5400s cap. It hit the cap on every nightly from 2026-09-08
# (23/23), and a killed process says nothing about which file ate the time or
# which files it never reached. Now every file is its own job in a parallel
# pool, with its own timeout, and the report records per file: duration,
# completed / timed out / never reached. One pathological file costs its own
# cap, not the corpus, and it is NAMED in the report instead of silently
# swallowing the tail of the run. Each leg's deadline still bounds the pool:
# a job that would start past it is recorded as not run, never skipped silently.
#
# Budget split (T-3359). The two legs run sequentially against one wall-clock
# window, so leg 1 overrunning used to starve leg 2 down to the 1-second floor of
# _remaining(). Measured: four consecutive nightlies (2026-09-08..11) recorded
# `pytest: files: 201, tests: 0, exit: 124` — 2706 collected tests handed a
# 1-second budget, reported as a leg with zero failures. The reserve carves leg
# 2's share out of leg 1's cap up front, so starvation is not reachable.
#
# Exit: 0 clean (or skipped on held lock), 1 test failures, 2 leg could not run.
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# T-5775: in a consumer the runner lives in <project>/.agentic-framework/. Its project is the
# parent (reports go where fw audit reads them, not into the vendored copy), and its
# tests/ — not vendored, never refreshed by fw upgrade — is a stale leftover, never graded
# by default (150, be.119: a March tree failed against current code and blocked every push).
_t5775_consumer=""
if [ "$(basename "$FRAMEWORK_ROOT")" = ".agentic-framework" ] && [ -f "$(dirname "$FRAMEWORK_ROOT")/.framework.yaml" ]; then
    _t5775_consumer="$(dirname "$FRAMEWORK_ROOT")"
fi
PROJECT_ROOT="${PROJECT_ROOT:-${_t5775_consumer:-$FRAMEWORK_ROOT}}"
if [ -n "$_t5775_consumer" ] && [ -z "${FW_UNIT_SUITE_DIR:-}" ]; then
    if [ -d "$FRAMEWORK_ROOT/tests" ]; then
        _t5775_age="$(git -C "$_t5775_consumer" log -1 --format=%cs -- .agentic-framework/tests 2>/dev/null)"
        echo "unit-suite: NOT EVALUATED — $FRAMEWORK_ROOT/tests is a stale leftover: tests/ is not vendored and fw upgrade never refreshes it${_t5775_age:+ (last changed $_t5775_age)}, so grading it against the current framework code is meaningless. Nothing ran; no report written." >&2
        echo "  Run your project's own tests with FW_UNIT_SUITE_DIR=<your tests dir>; the stale tree is safe to remove (operator's call)." >&2
    else
        echo "unit-suite: NOT EVALUATED — in a consumer project the framework's own tests are not shipped. Set FW_UNIT_SUITE_DIR to your own tests, as your cron registry line does." >&2
    fi
    exit 3
fi
unset _t5775_age

SUITE_DIR="${FW_UNIT_SUITE_DIR:-$FRAMEWORK_ROOT/tests/unit}"
REPORT_DIR="${FW_UNIT_SUITE_REPORT_DIR:-$PROJECT_ROOT/.context/audits/unit-suite}"

# ── T-4896: a run with nothing to run is NOT EVALUATED, never green ─────────
# In a consumer the default suite dir (<vendored framework>/tests/unit) does not
# exist; a hand run without FW_UNIT_SUITE_DIR ran 0 files, reported runner_exit=0
# and overwrote LATEST.yaml, and pre-push then graded that empty run as clean
# (055, 2026-10-29). Refuse before any lock or report is written, so the last
# real LATEST.yaml stays the one the ratchet reads.
_t4896_has_tests=""
if [ -d "$SUITE_DIR" ]; then
    _t4896_has_tests="$(find "$SUITE_DIR" -maxdepth 2 -type f \
        \( -name '*.bats' -o -name 'test_*.py' -o -name '*_test.py' \) -print -quit 2>/dev/null)"
fi
if [ -z "$_t4896_has_tests" ]; then
    if [ -d "$SUITE_DIR" ]; then _t4896_why="contains no test files (*.bats, test_*.py, *_test.py)"
    else _t4896_why="does not exist"; fi
    echo "unit-suite: NOT EVALUATED — suite dir $SUITE_DIR $_t4896_why. Nothing ran; no report written (the last LATEST.yaml is kept)." >&2
    echo "  In a consumer project, set FW_UNIT_SUITE_DIR to your own tests, as your cron registry line does." >&2
    exit 3
fi
unset _t4896_has_tests _t4896_why
LOCK_FILE="${FW_UNIT_SUITE_LOCK:-$PROJECT_ROOT/.context/locks/unit-suite.lock}"
TREE_GUARD_REPORT_ROOT="$REPORT_DIR"   # T-4523: the runner's own writes, before tier subdirs
TOTAL_TIMEOUT="${FW_UNIT_SUITE_TIMEOUT:-7200}"
PY_RESERVE="${FW_UNIT_SUITE_PY_RESERVE:-1800}"
# Degenerate configs must not invert the split: never reserve the whole window.
if [ "$PY_RESERVE" -ge "$TOTAL_TIMEOUT" ]; then
    PY_RESERVE=$(( TOTAL_TIMEOUT / 2 ))
fi
[ "$PY_RESERVE" -lt 1 ] && PY_RESERVE=1

# ── T-4377: tiers ───────────────────────────────────────────────────────────
# A manifest (tests/unit/tiers.yaml) splits the corpus into fast | slow | perf.
# Tier unset + manifest present = run all three in turn, one child run each (its
# own report and lock). A named tier runs only that tier. A manifest that does
# not cover every discovered file exactly once refuses the run: exit 2, nothing
# written, so no tier can silently grade a corpus it did not fully assign.
TIER="${FW_UNIT_SUITE_TIER:-}"
case "$TIER" in
    ""|fast|slow|perf) ;;
    *) echo "unit-suite: FW_UNIT_SUITE_TIER must be fast, slow or perf (got '$TIER')" >&2; exit 2 ;;
esac
if [ -f "$SUITE_DIR/tiers.yaml" ]; then
    if [ -z "$TIER" ]; then
        # T-4523: was the tree clean before ANY tier wrote? Each tier grades its own
        # changes against this, not against what an earlier tier left behind.
        _tg="$(mktemp)"
        python3 -I "$SCRIPT_DIR/unit_tree_guard.py" snapshot "$SUITE_DIR" "$_tg" \
            --exclude "$TREE_GUARD_REPORT_ROOT" --exclude "$LOCK_FILE" 2>/dev/null
        FW_UNIT_SUITE_TREE_START="$(python3 -I "$SCRIPT_DIR/unit_tree_guard.py" state "$_tg" 2>/dev/null)"
        export FW_UNIT_SUITE_TREE_START="${FW_UNIT_SUITE_TREE_START:-unknown}"
        rm -f "$_tg"
        ALL_RC=0
        for _t in fast slow perf; do
            FW_UNIT_SUITE_TIER="$_t" bash "${BASH_SOURCE[0]}"; _rc=$?
            [ "$_rc" -gt "$ALL_RC" ] && ALL_RC=$_rc
        done
        exit "$ALL_RC"
    fi
    if ! _tier_check="$(python3 -I "$SCRIPT_DIR/unit_tier.py" check --dir "$SUITE_DIR" 2>&1)"; then
        echo "unit-suite: tiers.yaml does not cover the corpus; refusing to run:" >&2
        echo "$_tier_check" >&2
        exit 2
    fi
    # Tier reports: fast keeps the root (the pre-push ratchet's files).
    if [ "$TIER" != fast ]; then REPORT_DIR="$REPORT_DIR/$TIER"; fi
elif [ -n "$TIER" ]; then
    echo "unit-suite: FW_UNIT_SUITE_TIER=$TIER needs $SUITE_DIR/tiers.yaml" >&2
    exit 2
fi

mkdir -p "$REPORT_DIR" "$(dirname "$LOCK_FILE")"
RUN_LOG="$REPORT_DIR/runs.log"

# ── Overlap lock: skip-if-held, logged, exit 0 ──────────────────────────────
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    echo "$(date -u +%FT%TZ) SKIP lock-held $LOCK_FILE" >> "$RUN_LOG"
    echo "unit-suite: overlap lock held ($LOCK_FILE) — another run in progress; skipping"
    exit 0
fi

STARTED="$(date -u +%FT%TZ)"
START_EPOCH="$(date +%s)"

# T-4381: the revision this run measures — HEAD and tree state of the repo
# holding the suite, taken BEFORE any test runs (tests write into the tree).
# Without it no red can be joined to the code it ran against. Outside a git
# repo both are recorded as unknown rather than omitted.
REV_COMMIT="$(git -C "$SUITE_DIR" rev-parse --verify -q HEAD 2>/dev/null)" || REV_COMMIT=""
REV_TREE=unknown
if [ -n "$REV_COMMIT" ] && _rev_status="$(git -C "$SUITE_DIR" status --porcelain 2>/dev/null)"; then
    if [ -n "$_rev_status" ]; then REV_TREE=dirty; else REV_TREE=clean; fi
fi
echo "$STARTED START suite=$SUITE_DIR timeout=${TOTAL_TIMEOUT}s commit=${REV_COMMIT:-unknown} tree=$REV_TREE" >> "$RUN_LOG"

# BEGIN _discover_pytest
# _discover_pytest <dir> — the pytest leg's files (T-4381). pytest's own names
# (test_*.py, *_test.py) always run: the name claims tests, so a file that
# collects none is graded red (exit 5), not skipped. Any other module runs when
# it defines a test (`def test…` / `class Test…`) — t2974_*.py-style files
# held ~700 tests the old test_*.py glob never ran. conftest.py and _-prefixed
# helpers never run; a helper module with no test definitions is not a test file.
_discover_pytest() {
    local f b
    for f in "$1"/*.py; do
        [ -f "$f" ] || continue
        b="$(basename "$f")"
        case "$b" in conftest.py|_*) continue ;; esac
        case "$b" in
            test_*.py|*_test.py) echo "$f" ;;
            *) grep -qE '^[[:space:]]*(async[[:space:]]+)?def[[:space:]]+test|^class[[:space:]]+Test' "$f" \
                   && echo "$f" ;;
        esac
    done
    return 0
}
# END _discover_pytest

# _suite_files <bats|pytest> — this run's files of one leg: the whole corpus when
# untiered, else the manifest's files for FW_UNIT_SUITE_TIER (T-4377).
_suite_files() {
    if [ -z "$TIER" ]; then
        if [ "$1" = bats ]; then ls "$SUITE_DIR"/*.bats 2>/dev/null; else _discover_pytest "$SUITE_DIR"; fi
        return 0
    fi
    if [ "$1" = bats ]; then
        python3 -I "$SCRIPT_DIR/unit_tier.py" files --tier "$TIER" --dir "$SUITE_DIR" | grep '\.bats$'
    else
        python3 -I "$SCRIPT_DIR/unit_tier.py" files --tier "$TIER" --dir "$SUITE_DIR" | grep -v '\.bats$'
    fi
    return 0
}

_remaining() {
    local _left=$(( TOTAL_TIMEOUT - ( $(date +%s) - START_EPOCH ) ))
    [ "$_left" -lt 1 ] && _left=1
    echo "$_left"
}

# Leg 1's cap: the window MINUS the reserve held back for leg 2. This is the
# whole fix — leg 1 is never handed a budget it could spend on leg 2's behalf.
_remaining_reserved() {
    local _left=$(( TOTAL_TIMEOUT - PY_RESERVE - ( $(date +%s) - START_EPOCH ) ))
    [ "$_left" -lt 1 ] && _left=1
    echo "$_left"
}

JOBS="${FW_UNIT_SUITE_JOBS:-}"
if [ -z "$JOBS" ]; then
    JOBS=$(( $(nproc 2>/dev/null || echo 2) / 2 ))
    [ "$JOBS" -gt 12 ] && JOBS=12
fi
[ "$JOBS" -lt 1 ] && JOBS=1
FILE_TIMEOUT="${FW_UNIT_SUITE_FILE_TIMEOUT:-900}"
# T-4377: the fast tier's own low cap; perf measures wall clock, so it runs alone.
if [ "$TIER" = fast ]; then FILE_TIMEOUT="${FW_UNIT_SUITE_FAST_FILE_TIMEOUT:-120}"; fi
if [ "$TIER" = perf ]; then JOBS=1; fi
[ "$FILE_TIMEOUT" -lt 1 ] && FILE_TIMEOUT=1
# T-4875: files with a NEW red retried once per run (registry key
# UNIT_SUITE_FLAKE_RETRY_MAX; 0 = never retry). The baseline the NEW is judged
# against is the ratchet's own: <report-dir>/baseline.yaml.
FLAKE_RETRY_MAX="${FW_UNIT_SUITE_FLAKE_RETRY_MAX:-}"
[ -n "$FLAKE_RETRY_MAX" ] || FLAKE_RETRY_MAX="$( . "$FRAMEWORK_ROOT/lib/config.sh" 2>/dev/null \
    && fw_config UNIT_SUITE_FLAKE_RETRY_MAX 5 2>/dev/null)"
case "$FLAKE_RETRY_MAX" in ''|*[!0-9]*) FLAKE_RETRY_MAX=5 ;; esac
FLAKE_BASELINE="$REPORT_DIR/baseline.yaml"
FLAKE_LOG="$REPORT_DIR/flakes.jsonl"

BATS_BUDGET=0 PY_BUDGET=0
RESULTS="$(mktemp -d)"
mkdir -p "$RESULTS/bats" "$RESULTS/pytest" "$RESULTS/t"
: > "$RESULTS/tmp-leaked"
trap 'rm -rf "$RESULTS"' EXIT

# T-4526: the run must leave no new aef-*/fw-* entry in the temp dir. ~406 of
# them (1.7 GB) piled up on the shared host, each from a creator that cleaned up
# on its happy path only. Snapshot before, diff in _finish, name them in the report.
# Other processes on the host can add entries during the run, so this reports;
# it does not change the exit code.
TMP_ROOT="${TMPDIR:-/tmp}"
_tmp_names() {
    find "$TMP_ROOT" -mindepth 1 -maxdepth 1 \( -name 'aef-*' -o -name 'fw-*' \) \
        -printf '%f\n' 2>/dev/null | LC_ALL=C sort
}
_tmp_names > "$RESULTS/tmp-before"

# _run_one <leg> <deadline-epoch> <file> — one pool job. Writes
# $RESULTS/<leg>/<basename>.out (tool output) and .meta, one line:
#   <status> <rc> <seconds>   status: done | file-timeout | run-ceiling | not-run
# "file-timeout" = killed by the per-file cap; "run-ceiling" = killed because
# the leg's deadline arrived first. Both are named in the report.
# _has_skip <leg> <out> — did this file's output report a skipped test? bats TAP
# marks one `ok N name # skip …`; pytest's summary counts `N skipped`.
_has_skip() {
    if [ "$1" = bats ]; then
        grep -qE '^ok [0-9]+ .*# skip' "$2"
    else
        grep -qE '^(=+ )?([0-9]+ [a-z]+, )*[0-9]+ skipped( in |, |$)' "$2"
    fi
}

_run_one() {
    local leg="$1" deadline="$2" file="$3"
    local base out meta now left cap t0 rc st
    base="$(basename "$file")"
    out="$RESULTS/$leg/$base.out"; meta="$RESULTS/$leg/$base.meta"
    now=$(date +%s); left=$(( deadline - now ))
    if [ "$left" -lt 1 ]; then
        echo "not-run 0 0" > "$meta"; return 0
    fi
    cap="$FILE_TIMEOUT"; [ "$left" -lt "$cap" ] && cap="$left"
    # T-4450: the runner's own knobs (FW_UNIT_SUITE_TIER, _DIR, _REPORT, ...) are
    # read into its variables at startup; a test must see the environment it gets
    # when run alone. Leaked, a nested runner on a fixture corpus inherited
    # tier=fast and refused (no tiers.yaml) — t4058 red 5/5 every nightly.
    # T-4524: nor an agent session's variables. Launched from a Claude Code
    # session (ring20's clean-room run), every test inherited CLAUDECODE=1 and
    # each agent-refusal path took its agent branch. A test that needs one sets it.
    # T-4523: nor the caller's PROJECT_ROOT. Exported by a session in another
    # checkout, it sent every test that runs bin/fw from this checkout to write
    # into THAT project (handovers, arcs, counters landed in the live repo from a
    # run in a clone). Run alone, a test sees no PROJECT_ROOT.
    local v; for v in $(compgen -e); do
        case "$v" in
            FW_UNIT_SUITE_*|CLAUDECODE|CLAUDE_*|TERMLINK_SESSION_ID|PROJECT_ROOT) unset "$v" ;;
            FW_DISPATCHED_WORKER|FW_SIDECAR_*|FW_FOCUS_SESSION_KEY) unset "$v" ;;
            FW_SESSION_SCOPED_FOCUS|FW_CLAUDE_FW_*) unset "$v" ;;
        esac
    done
    # T-4215: each file gets its own TMPDIR under $RESULTS (removed on EXIT), and
    # it is removed when the file ends. A file killed at its cap never runs its
    # teardown, so bats-run-*, pytest-of-* and every mktemp it made used to stay
    # in the shared /tmp (12,962 dirs / 9.1 GB on dimitri-mint-dev, P-015).
    local ftmp; ftmp="$(mktemp -d "$RESULTS/t/XXXXXX")"
    t0=$(date +%s); rc=0
    if [ "$leg" = bats ]; then
        ( cd "$FRAMEWORK_ROOT" && TMPDIR="$ftmp" BATS_TMPDIR="$ftmp" timeout -k 10 "$cap" bats --tap "$file" ) \
            < /dev/null > "$out" 2>&1 || rc=$?
    else
        # --color=no + env scrub: FORCE_COLOR/PY_COLORS make pytest write ANSI into
        # the redirected file, and the ^FAILED name-parse finds nothing
        # (OBS-374 class — reproduced live under FORCE_COLOR=3, T-3302).
        # T-4609: PYTHONDONTWRITEBYTECODE — importing the test file wrote
        # __pycache__/*.pyc next to it, inside the tree the T-4523 guard grades;
        # a corpus without a .gitignore for it read as a leak (t4381 red).
        ( cd "$FRAMEWORK_ROOT" && TMPDIR="$ftmp" timeout -k 10 "$cap" \
            env -u FORCE_COLOR PY_COLORS=0 NO_COLOR=1 PYTHONDONTWRITEBYTECODE=1 \
            python3 -m pytest "$file" -q -rf -p no:cacheprovider --color=no ) \
            < /dev/null > "$out" 2>&1 || rc=$?
        # T-4381: pytest exits 5 both for "no tests collected" (red) and for a
        # module-level skip (`pytest.skip(..., allow_module_level=True)`, an
        # optional dependency absent). Only the second reports skips; it is a
        # measured skip, counted as such, not a failure.
        if [ "$rc" -eq 5 ] && grep -qE '^(=+ )?[0-9]+ skipped( in |, )' "$out"; then rc=0; fi
    fi
    # T-4526 still names an aef-*/fw-* entry a test left behind: its creator has
    # the bug, even though the host no longer keeps the entry.
    find "$ftmp" -mindepth 1 -maxdepth 1 \( -name 'aef-*' -o -name 'fw-*' \) \
        -printf '%f\n' 2>/dev/null >> "$RESULTS/tmp-leaked"
    rm -rf "$ftmp"
    st=done
    # 143 = TERM from outside (the runner's signal trap stopping the pool).
    if [ "$rc" -eq 143 ]; then st=interrupted
    elif [ "$rc" -eq 124 ] || [ "$rc" -eq 137 ]; then
        if [ "$cap" -lt "$FILE_TIMEOUT" ]; then st=run-ceiling; else st=file-timeout; fi
    fi
    # T-4377: in the fast tier a skip is NOT DETERMINED, like a timeout. It
    # measured nothing about that test; a skip that reads as ok is the hazard
    # T-4382 found (audit.bats, fabric_coverage: skips reported as passes).
    if [ "$TIER" = fast ] && [ "$st" = done ] && _has_skip "$leg" "$out"; then st=not-determined; fi
    echo "$st $rc $(( $(date +%s) - t0 ))" > "$meta"
}
export -f _run_one _has_skip
export RESULTS FRAMEWORK_ROOT FILE_TIMEOUT TIER
# T-3915: no test may start a real Watchtower for its fixture project — 13 leaked
# servers were found (up to 5 h old), and a detached one held bats' fd 3 open.
export FW_WATCHTOWER_ENSURE=0
# T-3933: doctor tests must not sweep the live Watchtower with the smoke probe.
export FW_DOCTOR_SMOKE=0
# T-4523: doctor's hook exercise runs every hook against the checkout, bumping the
# tracked .hook-counter and .loop-detect.json. doctor_hook_exercise.bats unsets it.
export FW_DOCTOR_HOOK_EXERCISE=0
# T-4523: every bin/fw call a test makes from this checkout bumped the TRACKED
# .context/working/.verb-counter (usage data the BVP usage axis ranks by). A
# test that measures the counter sets its own (test_bvp_usage_axis.py pops it).
export FW_VERB_TELEMETRY=0

# _run_leg <leg> <deadline-epoch> <files...> — the pool. Files are fed
# longest-first when the previous report measured them (LPT scheduling: a
# 300s file started last would set the leg's wall time on its own).
_run_leg() {
    local leg="$1" deadline="$2"; shift 2
    printf '%s\n' "$@" \
    | T3602_PREV="$REPORT_DIR/LATEST.yaml" T3602_LEG="$leg" python3 -c '
import os, sys, yaml
files = [l.rstrip("\n") for l in sys.stdin if l.strip()]
dur = {}
try:
    d = yaml.safe_load(open(os.environ["T3602_PREV"])) or {}
    dur = ((d.get("legs") or {}).get(os.environ["T3602_LEG"]) or {}).get("file_durations") or {}
except Exception:
    pass
files.sort(key=lambda f: -float(dur.get(os.path.basename(f), 0) or 0))
sys.stdout.write("".join(f + "\n" for f in files))
' \
    | xargs -d '\n' -r -P "$JOBS" -n 1 bash -c '_run_one "$0" "$1" "$2"' "$leg" "$deadline" 9>&-
    # 9>&- : the jobs must not inherit the overlap-lock fd. A test that leaks a
    # daemon (measured: 10 fixture watchtowers orphaned by one run) would
    # otherwise hold the lock after the runner exits, and every later nightly
    # would SKIP as "lock held" — silently, forever (T-3602).
}

# _descendants <pid> — every descendant pid, parents before children.
_descendants() {
    local c
    for c in $(ps -o pid= --ppid "$1" 2>/dev/null); do echo "$c"; _descendants "$c"; done
}

# _stop_pool — stop a running leg the way its own timeouts would. Order
# matters: xargs first, so it cannot start the next file; then each per-file
# `timeout` wrapper, which forwards TERM to its whole process group. Killing the
# bats processes one by one instead lets bats' formatter report the in-flight
# test as `not ok` — a false red. Measured: under a real `timeout` kill bats
# prints no line for the in-flight test.
_stop_pool() {
    local all p comm
    all=$(_descendants "$1")
    for p in $all; do
        comm=$(ps -o comm= -p "$p" 2>/dev/null)
        [ "$comm" = xargs ] && kill -TERM "$p" 2>/dev/null
    done
    kill -TERM "$1" 2>/dev/null
    for p in $all; do
        comm=$(ps -o comm= -p "$p" 2>/dev/null)
        [ "$comm" = timeout ] && kill -TERM "$p" 2>/dev/null
    done
    # Let each _run_one write its record (timeout -k 10 bounds this).
    local i=0
    for p in $all; do
        while kill -0 "$p" 2>/dev/null && [ "$i" -lt 150 ]; do sleep 0.2; i=$((i+1)); done
    done
}

INTERRUPTED=0
LEG_PID=""
BATS_FILES=0 BATS_RC=0 BATS_ERROR="" PY_FILES=0 PY_RC=0 PY_ERROR=""
BATS_LIST=() PY_LIST=()
_on_signal() {
    trap '' TERM INT
    INTERRUPTED=1
    [ -n "$LEG_PID" ] && _stop_pool "$LEG_PID"
    wait 2>/dev/null
    # Every file with no verdict record was never reached (or was in flight):
    # record it as not-run so the report names it.
    local f leg
    while IFS= read -r f; do
        [ -f "$f" ] || continue
        case "$f" in *.bats) leg=bats ;; *) leg=pytest ;; esac
        [ -f "$RESULTS/$leg/$(basename "$f").meta" ] || echo "not-run 0 0" > "$RESULTS/$leg/$(basename "$f").meta"
    done < <(_suite_files bats; _suite_files pytest)
    BATS_FILES=$(_suite_files bats | wc -l | tr -d ' ')
    PY_FILES=$(_suite_files pytest | wc -l | tr -d ' ')
    echo "$(date -u +%FT%TZ) INTERRUPTED by signal — writing partial report" >> "$RUN_LOG"
    _finish
}
trap _on_signal TERM INT

# _finish — aggregate per-file records, write the report, exit. Runs at the
# end of a normal run AND from the signal trap (T-3602): a run killed from
# outside (operator, harness, OOM) still leaves a report naming what it did
# not reach, instead of silently leaving yesterday's report as LATEST.
_finish() {
# Leg exit codes from the per-file records: 124 when any file produced no
# verdict (timed out or never reached), else 1 on any failing file, else 0.
_leg_rc() {
    local dir="$1" m st rc any_fail=0 any_to=0
    for m in "$dir"/*.meta; do
        [ -f "$m" ] || continue
        read -r st rc _ < "$m"
        case "$st" in
            # T-4381: pytest 5 (nothing collected) is red — a discovered file
            # that runs no test measured nothing, it did not pass.
            done) [ "$rc" -ne 0 ] && any_fail=1 ;;
            *) any_to=1 ;;
        esac
    done
    if [ "$any_to" -eq 1 ]; then echo 124; elif [ "$any_fail" -eq 1 ]; then echo 1; else echo 0; fi
}
[ -z "$BATS_ERROR" ] && BATS_RC=$(_leg_rc "$RESULTS/bats")
[ -z "$PY_ERROR" ] && PY_RC=$(_leg_rc "$RESULTS/pytest")

# T-4875 (T-4866): retry each file holding a NEW red (not in the ratchet
# baseline) once, alone, through the same _run_one (per-file TMPDIR, cap, env
# scrub). Leg exit codes and the `failed` list stay the first run's: a flake is
# still a red. A pass on the retry is recorded as suspected_flaky (the pre-push
# grade WARNs it), a second red changes nothing. Bounded by FLAKE_RETRY_MAX; no
# baseline (slow/perf tiers, the integration suite) means no retry. Runs before
# the tree guard's after-snapshot, so the retries' writes are graded too.
: > "$RESULTS/flake-retry-files"
printf '%s\n' "${BATS_LIST[@]}" > "$RESULTS/bats-list" 2>/dev/null
printf '%s\n' "${PY_LIST[@]}" > "$RESULTS/pytest-list" 2>/dev/null
python3 -I "$SCRIPT_DIR/unit_suite_flaky.py" plan --results "$RESULTS" --baseline "$FLAKE_BASELINE" \
    --max "$FLAKE_RETRY_MAX" --bats-list "$RESULTS/bats-list" --pytest-list "$RESULTS/pytest-list" \
    $([ "$INTERRUPTED" -eq 1 ] && echo --interrupted) > "$RESULTS/flake-retry-files" 2>/dev/null || :
if [ -s "$RESULTS/flake-retry-files" ]; then
    mkdir -p "$RESULTS/retry/bats" "$RESULTS/retry/pytest" "$RESULTS/retry/t"
    : > "$RESULTS/retry/tmp-leaked"
    while IFS=$'\t' read -r _leg _file; do
        [ -n "$_file" ] || continue
        echo "$(date -u +%FT%TZ) RETRY $_leg $(basename "$_file") (NEW red, T-4875)" >> "$RUN_LOG"
        # Subshell: _run_one scrubs the environment, which must not reach the runner.
        ( RESULTS="$RESULTS/retry" _run_one "$_leg" $(( $(date +%s) + FILE_TIMEOUT )) "$_file" ) 9>&-
    done < "$RESULTS/flake-retry-files"
    cat "$RESULTS/retry/tmp-leaked" >> "$RESULTS/tmp-leaked" 2>/dev/null
fi

# T-4523: what the run changed in the checkout (before the report is written, so
# the runner's own writes never count). Leaked = enforced red on a clean start.
TREE_LEAKED=""
if [ -f "$RESULTS/tree-before.json" ]; then
    python3 -I "$SCRIPT_DIR/unit_tree_guard.py" snapshot "$SUITE_DIR" "$RESULTS/tree-after.json" \
        --exclude "$TREE_GUARD_REPORT_ROOT" --exclude "$LOCK_FILE" 2>/dev/null \
        && python3 -I "$SCRIPT_DIR/unit_tree_guard.py" diff "$RESULTS/tree-before.json" \
            "$RESULTS/tree-after.json" > "$RESULTS/tree-changed" 2>/dev/null
fi
[ -f "$RESULTS/tree-changed" ] || : > "$RESULTS/tree-changed"
TREE_CHANGED=$(wc -l < "$RESULTS/tree-changed" | tr -d ' ')
[ "${TREE_START:-unknown}" = clean ] && [ "$TREE_CHANGED" -gt 0 ] && TREE_LEAKED=1

# T-4058: the EXIT trap removes $RESULTS, and with it every per-file .out — the
# only place a red test's assertion text lives. Keep the output of each red file
# under failures/<run STARTED>/<leg>/ before that happens. Best effort: a copy or
# rotation failure must never change the exit code or the report.
FAILURES_KEPT=""
_keep_failures() {
    local keep_root="$REPORT_DIR/failures" run_dir="$REPORT_DIR/failures/$STARTED"
    local leg m rc st kept=0 d n=0
    for leg in bats pytest; do
        for m in "$RESULTS/$leg"/*.meta; do
            [ -f "$m" ] || continue
            read -r st rc _ < "$m" 2>/dev/null || continue
            [ "${rc:-0}" -ne 0 ] 2>/dev/null || continue
            mkdir -p "$run_dir/$leg" 2>/dev/null || continue
            cp -- "${m%.meta}.out" "$m" "$run_dir/$leg/" 2>/dev/null && kept=1
        done
    done
    [ "$kept" -eq 1 ] && FAILURES_KEPT="failures/$STARTED"
    # Newest 14 run dirs survive. ISO stamps sort lexically = chronologically.
    if [ -d "$keep_root" ]; then
        while IFS= read -r d; do
            n=$(( n + 1 ))
            [ "$n" -gt 14 ] && rm -rf -- "$d"
        done < <(find "$keep_root" -mindepth 1 -maxdepth 1 -type d | sort -r)
    fi
    return 0
}
_keep_failures

# T-4875: grade the retries (writes $RESULTS/flaky.json, appends flakes.jsonl).
python3 -I "$SCRIPT_DIR/unit_suite_flaky.py" record --results "$RESULTS" --report-dir "$REPORT_DIR" \
    --failures-dir "$FAILURES_KEPT" --started "$STARTED" --commit "$REV_COMMIT" --log "$FLAKE_LOG" || :

# T-4526: new aef-*/fw-* temp entries since the run started.
_tmp_names | LC_ALL=C comm -13 "$RESULTS/tmp-before" - > "$RESULTS/tmp-new" 2>/dev/null || : > "$RESULTS/tmp-new"
# T-4215: plus those a test left in its own per-file TMPDIR (removed since).
LC_ALL=C sort -u -o "$RESULTS/tmp-new" "$RESULTS/tmp-new" "$RESULTS/tmp-leaked" 2>/dev/null || :
TMP_LEFTOVERS=$(wc -l < "$RESULTS/tmp-new" | tr -d ' ')

FINISHED="$(date -u +%FT%TZ)"

# ── Report (A2): parse both legs, emit LATEST.yaml + dated sibling ──────────
# An empty fixture leg ("no files") is a measured-zero, not an error — only a
# missing TOOL or a non-zero leg exit makes the runner exit non-zero.
RUNNER_EXIT=0
{ [ "$BATS_RC" -ne 0 ] || [ "$PY_RC" -ne 0 ]; } && RUNNER_EXIT=1
{ [ "$BATS_ERROR" = "bats not installed" ] || [ "$PY_ERROR" = "pytest not installed" ]; } && RUNNER_EXIT=2
# T-4523: a run that changed a clean checkout is red even when every test passed.
[ -n "$TREE_LEAKED" ] && [ "$RUNNER_EXIT" -eq 0 ] && RUNNER_EXIT=1

T3302_STARTED="$STARTED" T3302_FINISHED="$FINISHED" \
T3302_SUITE_DIR="$SUITE_DIR" T3302_TIMEOUT="$TOTAL_TIMEOUT" \
T3302_RUNNER_EXIT="$RUNNER_EXIT" \
T3302_BATS_FILES="$BATS_FILES" T3302_BATS_RC="$BATS_RC" T3302_BATS_ERROR="$BATS_ERROR" \
T3302_PY_FILES="$PY_FILES" T3302_PY_RC="$PY_RC" T3302_PY_ERROR="$PY_ERROR" \
T3302_BATS_BUDGET="$BATS_BUDGET" T3302_PY_BUDGET="$PY_BUDGET" \
T3302_PY_RESERVE="$PY_RESERVE" T3602_JOBS="$JOBS" T3602_FILE_TIMEOUT="$FILE_TIMEOUT" \
T3302_REPORT_DIR="$REPORT_DIR" T3602_INTERRUPTED="$INTERRUPTED" T3602_WALL=$(( $(date +%s) - START_EPOCH )) \
T4058_FAILURES="$FAILURES_KEPT" \
T4381_REV_COMMIT="$REV_COMMIT" T4381_REV_TREE="$REV_TREE" T4377_TIER="$TIER" \
T4523_TREE_START="${TREE_START:-unknown}" T4523_TREE_LEAKED="$TREE_LEAKED" \
T4526_TMP_ROOT="$TMP_ROOT" \
python3 - "$RESULTS" <<'PY'
import glob, os, re, sys, yaml, datetime

results = sys.argv[1]
env = os.environ

def _int(name):
    return int(env.get(name) or 0)

def _leg(leg):
    """Per-file records -> leg summary (T-3602 schema v2)."""
    s = {"tests": 0, "failed": [], "skipped": 0, "completed": 0,
         "timed_out": [], "not_run": [], "not_determined": [], "durations": {}}
    for meta in sorted(glob.glob(os.path.join(results, leg, "*.meta"))):
        name = os.path.basename(meta)[:-len(".meta")]
        st, rc, secs = (open(meta).read().split() + ["", "0", "0"])[:3]
        rc, secs = int(rc), int(secs)
        if st == "not-run":
            s["not_run"].append(name)
            continue
        s["durations"][name] = secs
        if st == "file-timeout":
            s["timed_out"].append(name)
        elif st == "run-ceiling":
            s["timed_out"].append(name + " (killed at run ceiling)")
        elif st == "interrupted":
            s["timed_out"].append(name + " (interrupted)")
        elif st == "not-determined":
            # T-4377: a skip in the fast tier is NOT DETERMINED, like a timeout.
            # It is listed as a plain timeout too, so the ratchet's completeness
            # rule (done + timed-out == files) counts it the same way; the plain
            # name (no ")" suffix) is what that rule tolerates. Its tests still
            # count below.
            s["not_determined"].append(name)
            s["timed_out"].append(name)
        else:
            s["completed"] += 1
        try:
            out = open(os.path.join(results, leg, name + ".out"), errors="replace").read()
        except OSError:
            out = ""
        before = len(s["failed"])
        if leg == "bats":
            # bats TAP: 'ok N name', 'not ok N name', skips 'ok N name # skip …'.
            # A test killed by a timeout never prints 'not ok': every recorded
            # failure finished and failed (T-3602 — the premise of the audit fix).
            lines = out.splitlines()
            s["tests"] += sum(1 for l in lines if re.match(r"^(not )?ok ", l))
            s["skipped"] += sum(1 for l in lines if re.match(r"^ok .*# skip", l))
            s["failed"] += ["%s: %s" % (name, re.sub(r"^not ok \d+ ", "", l).strip())
                            for l in lines if l.startswith("not ok ")]
        else:
            # pytest -q -rf: 'N passed, M failed, K skipped in …'; failures as
            # 'FAILED path::test' (and collection 'ERROR path…').
            def _count(word):
                m = re.search(r"(\d+) " + word, out)
                return int(m.group(1)) if m else 0
            c = [_count("passed"), _count("failed"), _count("skipped"), _count("error")]
            s["tests"] += sum(c)
            s["skipped"] += c[2]
            s["failed"] += [l.split(" - ")[0].split(None, 1)[1].strip()
                            for l in out.splitlines()
                            if l.startswith(("FAILED ", "ERROR "))]
        # A file that exited non-zero on its own but recorded no failing test
        # (setup_file error, syntax error, import error) is still red.
        if st == "done" and rc != 0 and len(s["failed"]) == before:
            if leg == "pytest" and rc == 5:
                # T-4381: pytest's "no tests collected" — red, not green.
                s["failed"].append("%s: collected no tests (pytest exit 5)" % name)
            else:
                s["failed"].append("%s: exited rc=%d with no failing test recorded" % (name, rc))
    return s

B, P = _leg("bats"), _leg("pytest")

# timed_out = the RUN ceiling cut something off (a file killed by it, or never
# reached). A per-file cap alone is not a run timeout; it is named per file.
timed_out = any(B["not_run"] or P["not_run"]) or any(
    t.endswith(("(killed at run ceiling)", "(interrupted)"))
    for t in B["timed_out"] + P["timed_out"])

def _tree_guard():
    try:
        changed = [l.rstrip("\n") for l in open(os.path.join(results, "tree-changed")) if l.strip()]
    except OSError:
        changed = []
    return {"start": env.get("T4523_TREE_START") or "unknown",
            "changed_count": len(changed), "changed": changed[:200],
            "leaked": env.get("T4523_TREE_LEAKED") == "1"}

def _leg_report(s, leg):
    return {
        "files": _int("T3302_%s_FILES" % leg),
        "files_completed": s["completed"],
        "files_timed_out": s["timed_out"],
        "files_not_run": len(s["not_run"]),
        "files_not_run_names": s["not_run"],
        # T-4377: fast-tier files whose skips leave them undetermined (empty elsewhere).
        "files_not_determined": s["not_determined"],
        "budget_seconds": _int("T3302_%s_BUDGET" % leg),
        "tests": s["tests"],
        "failed_count": len(s["failed"]),
        "skipped": s["skipped"],
        "exit": _int("T3302_%s_RC" % leg),
        "failed": s["failed"],
        "error": env.get("T3302_%s_ERROR" % leg) or None,
        # T-3602: where the time goes. Also feeds next run's LPT ordering.
        "file_durations": dict(sorted(s["durations"].items(), key=lambda kv: -kv[1])),
    }

report = {
    "schema": "unit-suite-report-v2",
    "task": "T-3302",
    # T-4377: which tier this report grades (None = untiered run, the whole corpus).
    "tier": env.get("T4377_TIER") or None,
    "started": env["T3302_STARTED"],
    "finished": env["T3302_FINISHED"],
    "suite_dir": env["T3302_SUITE_DIR"],
    "timeout_seconds": _int("T3302_TIMEOUT"),
    # T-3359: the reserve carved out for leg 2 up front. Recorded so a reader can
    # tell which split produced the numbers below.
    "pytest_reserve_seconds": _int("T3302_PY_RESERVE"),
    # T-3602: pool shape and measured wall time, so the budget trend is visible.
    "jobs": _int("T3602_JOBS"),
    "file_timeout_seconds": _int("T3602_FILE_TIMEOUT"),
    "wall_seconds": _int("T3602_WALL"),
    "timed_out": timed_out,
    # T-3602: killed from outside before it could finish (signal trap).
    "interrupted": env.get("T3602_INTERRUPTED") == "1",
    "runner_exit": _int("T3302_RUNNER_EXIT"),
    # T-4058: where the failing files' output was kept (relative to the report
    # dir), or None when this run had no red file. The audit names it.
    "failures_dir": env.get("T4058_FAILURES") or None,
    # T-4381: the code this run measured (taken before any test ran). tree is
    # clean | dirty | unknown; commit is None outside a git repo.
    "revision": {
        "commit": env.get("T4381_REV_COMMIT") or None,
        "tree": env.get("T4381_REV_TREE") or "unknown",
    },
    # T-4523: paths the run changed in the checkout (first 200 named, "XY path"
    # as git status prints them; "->" = restored to the committed state).
    # leaked is true when the tree was clean at the start: then the suite did it.
    "tree_guard": _tree_guard(),
    "legs": {
        "bats": _leg_report(B, "BATS"),
        "pytest": _leg_report(P, "PY"),
    },
}
# T-4526: aef-*/fw-* entries the temp dir gained during the run (first 50 named).
try:
    _new = [l.strip() for l in open(os.path.join(results, "tmp-new")) if l.strip()]
except OSError:
    _new = []
report["tmp_leftovers"] = {"dir": env.get("T4526_TMP_ROOT") or "/tmp",
                           "count": len(_new), "names": _new[:50]}
# T-4875: the retry of files with a NEW red. suspected_flaky = first-run reds
# whose file passed on its retry; they stay in `failed` above. The pre-push
# ratchet grades them WARN, every other scope still FAILs them.
try:
    _fl = __import__("json").load(open(os.path.join(results, "flaky.json")))
except Exception:
    _fl = {}
report["flake_retry"] = _fl.get("flake_retry") or None
report["suspected_flaky"] = _fl.get("suspected_flaky") or []

report_dir = env["T3302_REPORT_DIR"]
dated = os.path.join(
    report_dir, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d") + ".yaml")
latest = os.path.join(report_dir, "LATEST.yaml")
text = yaml.safe_dump(report, sort_keys=False, default_flow_style=False)
paths = [dated, latest]
# T-3794: keep the last COMPLETE run beside LATEST. An interrupted run still
# overwrites LATEST (and today's dated report); the pre-push ratchet grades
# this file instead of a run that measured only part of the corpus. The audit
# re-checks completeness itself; this is the runner's conservative half.
# T-4381: a file killed by its own per-file cap has no verdict either, so a run
# with any per-file timeout is not complete (the audit's tolerance for a few
# timeouts still applies when it grades LATEST or a dated report directly).
if (not report["interrupted"] and not timed_out and not B["not_run"] and not P["not_run"]
        and not B["timed_out"] and not P["timed_out"]):
    paths.append(os.path.join(report_dir, "LAST-COMPLETE.yaml"))
for path in paths:
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        fh.write(text)
    os.replace(tmp, path)
PY
WRITE_RC=$?
if [ "$WRITE_RC" -ne 0 ]; then
    echo "$FINISHED ERROR report-write-failed rc=$WRITE_RC" >> "$RUN_LOG"
    echo "unit-suite: report write FAILED (rc=$WRITE_RC)" >&2
    exit 2
fi

echo "$FINISHED DONE runner_exit=$RUNNER_EXIT bats_rc=$BATS_RC pytest_rc=$PY_RC wall=$(( $(date +%s) - START_EPOCH ))s jobs=$JOBS tmp_leftovers=$TMP_LEFTOVERS" >> "$RUN_LOG"
if [ "$TMP_LEFTOVERS" -gt 0 ]; then
    echo "unit-suite: WARN $TMP_LEFTOVERS new aef-*/fw-* entr(y/ies) left in $TMP_ROOT or a test's TMPDIR (T-4526) — see tmp_leftovers in the report" >&2
fi
if [ -n "$TREE_LEAKED" ]; then
    echo "$FINISHED TREE-LEAK changed=$TREE_CHANGED (T-4523)" >> "$RUN_LOG"
    echo "unit-suite: FAIL the run changed $TREE_CHANGED path(s) in the checkout it ran in (T-4523) — tests must write to temp copies; see tree_guard in the report:" >&2
    head -20 "$RESULTS/tree-changed" | sed 's/^/  /' >&2
elif [ "${TREE_CHANGED:-0}" -gt 0 ]; then
    echo "unit-suite: WARN $TREE_CHANGED path(s) changed in the checkout during the run (tree was ${TREE_START:-unknown} at start, so other writers may share the blame; T-4523) — see tree_guard in the report" >&2
fi
echo "unit-suite: done runner_exit=$RUNNER_EXIT (bats: $BATS_FILES file(s) rc=$BATS_RC; pytest: $PY_FILES file(s) rc=$PY_RC) — report: $REPORT_DIR/LATEST.yaml"
exit "$RUNNER_EXIT"
}

# ── T-4523: tree guard — the checkout's state before any test runs ──────────
# Tests must write to temp copies, never the tree they run in. A clean-room run
# left ~146 tracked files changed. The run is graded on what it changed (diffed
# in _finish): a red when the tree was clean at the start, since nothing but the
# suite can have changed it; reported only when it was already dirty (a live
# checkout with other writers). The runner's own report dir and lock are excluded.
TREE_START="${FW_UNIT_SUITE_TREE_START:-}"
python3 -I "$SCRIPT_DIR/unit_tree_guard.py" snapshot "$SUITE_DIR" "$RESULTS/tree-before.json" \
    --exclude "$TREE_GUARD_REPORT_ROOT" --exclude "$LOCK_FILE" 2>/dev/null \
    || echo '{"git": false}' > "$RESULTS/tree-before.json"
[ -n "$TREE_START" ] || TREE_START="$(python3 -I "$SCRIPT_DIR/unit_tree_guard.py" state "$RESULTS/tree-before.json" 2>/dev/null || echo unknown)"

# ── Leg 1: bats (tests/unit/*.bats) ─────────────────────────────────────────
BATS_LIST=()
while IFS= read -r _f; do BATS_LIST+=("$_f"); done < <(_suite_files bats)
BATS_FILES=${#BATS_LIST[@]}
BATS_RC=0 BATS_ERROR=""
if [ "$BATS_FILES" -eq 0 ]; then
    BATS_ERROR="no *.bats files in $SUITE_DIR"
elif ! command -v bats >/dev/null 2>&1; then
    BATS_ERROR="bats not installed"
else
    BATS_BUDGET="$(_remaining_reserved)"
    _run_leg bats $(( $(date +%s) + BATS_BUDGET )) "${BATS_LIST[@]}" &
    LEG_PID=$!; wait "$LEG_PID"; LEG_PID=""
fi

# ── Leg 2: pytest (tests/unit/*.py per _discover_pytest) ────────────────────
PY_LIST=()
while IFS= read -r _f; do PY_LIST+=("$_f"); done < <(_suite_files pytest)
PY_FILES=${#PY_LIST[@]}
PY_RC=0 PY_ERROR=""
if [ "$PY_FILES" -eq 0 ]; then
    PY_ERROR="no pytest files in $SUITE_DIR"
elif ! python3 -c 'import pytest' >/dev/null 2>&1; then
    PY_ERROR="pytest not installed"
else
    PY_BUDGET="$(_remaining)"
    _run_leg pytest $(( $(date +%s) + PY_BUDGET )) "${PY_LIST[@]}" &
    LEG_PID=$!; wait "$LEG_PID"; LEG_PID=""
fi

_finish
