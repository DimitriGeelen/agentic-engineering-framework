#!/usr/bin/env bats
# T-3077 — guard: running tests/governance/test_pretooluse_gates.bats must not
# touch the live Tier 0 approvals surface, at any point during the run.
#
# The defect this pins: check-tier0.sh files a real approval request when it
# blocks (.context/working/.tier0-approval.pending + the Watchtower card at
# .context/approvals/pending-<hash12>.yaml). Run against the live PROJECT_ROOT,
# the gates suite put `rm -rf /` and `git push --force origin master` on the
# operator's /approvals queue with an Approve button next to each — four times
# over four months, three of them committed to git. Approving writes the command
# HASH into .context/working/.tier0-approval, pre-authorising that exact command.
#
# Why a separate guard file rather than a teardown assertion inside the suite:
# the suite cannot credibly audit itself (a helper naming the wrong file looks
# identical to one that works — that is precisely how this survived). This file
# watches the live surface from outside, across the whole run, and holds the
# suite to the invariant whatever hook a future test reaches for.
#
# Asserted on CONTENT and on TRANSIENCE, not on a final count: a card created
# and then deleted before the suite exits still appeared on /approvals for the
# duration of the run, and must still fail here.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
GATES_SUITE="$FRAMEWORK_ROOT/tests/governance/test_pretooluse_gates.bats"

# ── What counts, and whose it is (T-5531) ────────────────────────────────────
# The live surface is shared with the live harness: every Bash call this session
# (or a peer session) makes goes through the real check-tier0 hook, which files
# its own pending hash + card in the live root when it blocks, and leaves
# .tier0-approval.lock behind for good after the first block (the flock file is
# opened with `exec 8>` and never removed). Until T-5531 this guard sampled
# "anything present", so a lock the live session had created before the run,
# or a block a live session hit while the suite ran, read as a suite leak.
# Measured with strace on 2026-12-04: the suite opens nothing under the live
# surface; the red was the live session's own artefacts.
#
# So, three rules:
#   1. .tier0-approval.lock is not surface: zero bytes, no request, no grant,
#      not shown on /approvals, not read by `fw tier0 approve`.
#   2. Only files that are NEW or CHANGED against the pre-run baseline count.
#   3. A new card is a live session's only when its recorded origin.kind is
#      agent or human (lib/tier0_origin.py). A hook run under bats always
#      records kind=test, so a suite leak can never be attributed away. A
#      pending hash counts as live only when a live card carries that hash.
#      Everything else fails: unknown provenance is the suite's.

# Manifest of the live approvals surface: path + sha256 of every file, sorted.
_surface_manifest() {
    {
        find "$FRAMEWORK_ROOT/.context/approvals" -type f -print0 2>/dev/null || true
        find "$FRAMEWORK_ROOT/.context/working" -maxdepth 1 -name '.tier0-approval*' \
             ! -name '.tier0-approval.lock' -type f -print0 2>/dev/null || true
    } | sort -z | xargs -0 -r sha256sum 2>/dev/null | sort
}

# Anything that would be VISIBLE on /approvals or actionable by `fw tier0 approve`.
# Both dirs can be absent (fresh clone, T-4586): an absent dir is an empty surface,
# and an unguarded find would exit 1 and abort the test under errexit.
_live_surface_paths() {
    find "$FRAMEWORK_ROOT/.context/approvals" -maxdepth 1 -name 'pending-*.yaml' 2>/dev/null || true
    find "$FRAMEWORK_ROOT/.context/working" -maxdepth 1 -name '.tier0-approval*' \
         ! -name '.tier0-approval.lock' 2>/dev/null || true
}

# Copy every surface file that is new or changed against the baseline manifest
# ($1, a file) into the capture dir ($2), one subdir per content hash, so its
# content can be attributed after the run even if it has since been removed.
_capture_new_surface() {
    local f sum
    while IFS= read -r f; do
        [ -f "$f" ] || continue
        sum=$(sha256sum "$f" 2>/dev/null) || continue
        grep -qxF "$sum" "$1" && continue
        sum=${sum%% *}
        [ -d "$2/$sum" ] && continue
        mkdir -p "$2/$sum"
        cp "$f" "$2/$sum/content" 2>/dev/null || true
        printf '%s\n' "$f" > "$2/$sum/path"
    done < <(_live_surface_paths)
}

# Print the captured paths that are NOT attributable to a live session (rules
# above). Empty output means the suite left nothing on the live surface.
_unattributed_sightings() {
    python3 - "$1" <<'PY'
import os, sys
import yaml

cap = sys.argv[1]
items = []
for key in sorted(os.listdir(cap)):
    try:
        path = open(os.path.join(cap, key, "path")).read().strip()
        content = open(os.path.join(cap, key, "content"), errors="replace").read()
    except OSError:
        path, content = os.path.join(cap, key), ""
    items.append((path, content))

def card(content):
    try:
        data = yaml.safe_load(content)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}

def live_card(c):
    origin = c.get("origin")
    kind = origin.get("kind") if isinstance(origin, dict) else None
    return kind in ("agent", "human") and bool(c.get("command_hash"))

live = set()
for path, content in items:
    if os.path.basename(path).startswith("pending-"):
        c = card(content)
        if live_card(c):
            live.add(str(c["command_hash"]))

for path, content in items:
    base = os.path.basename(path)
    if base.startswith("pending-"):
        if live_card(card(content)):
            continue
    elif base == ".tier0-approval.pending":
        words = content.split()
        if words and words[0] in live:
            continue
    print(path)
PY
}

@test "T-3077 A1: gates suite leaves the live approvals surface byte-identical" {
    local before suite_out sightings suite_pid baseline capture line path
    suite_out="$BATS_TEST_TMPDIR/gates-suite.out"
    sightings="$BATS_TEST_TMPDIR/sightings.txt"
    baseline="$BATS_TEST_TMPDIR/baseline.manifest"
    capture="$BATS_TEST_TMPDIR/capture"
    mkdir -p "$capture"

    before="$(_surface_manifest)"
    printf '%s\n' "$before" > "$baseline"

    # Sample the live surface while the suite runs, so a card that is created and
    # then cleaned up before the suite exits is still caught.
    env -u BATS_TEST_NAME -u BATS_TEST_FILENAME -u BATS_TEST_NUMBER \
        -u BATS_TEST_DESCRIPTION -u BATS_TEST_TMPDIR \
        bats "$GATES_SUITE" > "$suite_out" 2>&1 &
    suite_pid=$!
    while kill -0 "$suite_pid" 2>/dev/null; do
        _capture_new_surface "$baseline" "$capture"
        sleep 0.05
    done
    wait "$suite_pid" || true
    _capture_new_surface "$baseline" "$capture"
    _unattributed_sightings "$capture" > "$sightings"

    # Positive control on the guard itself: the suite must actually have run, and
    # the Tier 0 tests must still be in it and passing. Without this, a suite that
    # deleted its Tier 0 coverage would satisfy every assertion below.
    grep -q '^ok 1 ' "$suite_out"
    grep -q "^ok .* check-tier0: blocks 'git push --force' without approval$" "$suite_out"
    grep -q "^ok .* check-tier0: blocks 'rm -rf /' wildcard$" "$suite_out"

    # Nothing was ever visible on the live queue during the run.
    if [ -s "$sightings" ]; then
        echo "live Tier 0 approval artefacts observed during the run:" >&2
        sort -u "$sightings" >&2
        return 1
    fi

    # ...and nothing was taken away: a baseline file that no longer exists was
    # deleted during the run. (A baseline file whose content changed is still
    # there, and was judged as a sighting above.) New files were all captured
    # by the final sample and judged above as well.
    while IFS= read -r line; do
        [ -n "$line" ] || continue
        path="${line#*  }"
        if [ ! -e "$path" ]; then
            echo "live Tier 0 approval file removed during the run: $path" >&2
            return 1
        fi
    done <<<"$before"
}

@test "T-3077: the suite never writes the GRANTED approval file" {
    # .context/working/.tier0-approval is the file that pre-authorises a command
    # hash. A test must never create it, under any root. Distinct from the pending
    # request above: this one grants real authority.
    [ ! -e "$FRAMEWORK_ROOT/.context/working/.tier0-approval" ] \
        || skip "operator has a live grant in place; not a test artefact"
    run bats "$GATES_SUITE"
    [ ! -e "$FRAMEWORK_ROOT/.context/working/.tier0-approval" ]
}
