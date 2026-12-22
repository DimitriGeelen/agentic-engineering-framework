#!/usr/bin/env bats
# T-5049 (R-58) — an outside contributor's commit on bleeding-edge that did not arrive
# through a PR the operator merged raises an alarm by name; internal and operator-merged
# commits stay silent; an unverifiable PR is WARN, never OK.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export TEST_TEMP_DIR
    export FRAMEWORK_ROOT
    CHECK="$FRAMEWORK_ROOT/lib/outside_commits.py"

    R="$TEST_TEMP_DIR/repo"
    git init -q -b bleeding-edge "$R"
    git -C "$R" config user.email op@internal.invalid
    git -C "$R" config user.name op
    git -C "$R" config core.hooksPath /dev/null
    # Pre-baseline outside commit: must never be judged.
    _commit "Old Outsider" old@outside.invalid "T-0000: before the check existed"
    _commit op op@internal.invalid "T-0000: baseline"
    BASE=$(git -C "$R" rev-parse HEAD)

    cat > "$TEST_TEMP_DIR/policy.yaml" <<EOF
# test policy
baseline_commit: $BASE
operator_github_login: DimitriGeelen
internal_authors:
  - op@internal.invalid
  - "dispatch+*@aef.local"
EOF
    export FW_INTERNAL_IDENTITIES="$TEST_TEMP_DIR/policy.yaml"
    export FW_GITHUB_REPO="owner/repo"
    export PROJECT_ROOT="$R"

    cat > "$TEST_TEMP_DIR/gh" <<'EOF'
#!/bin/bash
echo "$*" >> "$TEST_TEMP_DIR/gh.calls"
[ -n "$STUB_GH_FAIL" ] && { echo "gh: not authenticated" >&2; exit 4; }
# T-5803: fail only the first call (a transient error the retry absorbs)
if [ -n "$STUB_GH_FAIL_ONCE" ] && [ ! -f "$TEST_TEMP_DIR/gh.failed-once" ]; then
    : > "$TEST_TEMP_DIR/gh.failed-once"; echo "gh: timeout" >&2; exit 1
fi
path=""; for a in "$@"; do case "$a" in repos/*) path="$a"; break ;; esac; done
case "$path" in
    # T-5155: "which merged PRs contain this commit" answers its own list (default: none)
    */commits/*/pulls) echo "${STUB_COMMIT_PRS:-}"; exit 0 ;;
    # T-5580: the PR's own commit list (membership), default empty
    */pulls/*/commits) for s in ${STUB_PR_COMMITS:-}; do echo "$s"; done; exit 0 ;;
    # T-5580: does GitHub hold the commit object? only shas in STUB_GH_KNOWN
    */commits/*) sha="${path##*/}"
        [ -n "$STUB_GH_ODD" ] && { echo "gh: Server Error (HTTP 502)" >&2; exit 1; }
        case " ${STUB_GH_KNOWN:-} " in *" $sha "*) echo "$sha"; exit 0 ;; esac
        echo "gh: No commit found for SHA: $sha (HTTP 422)" >&2; exit 1 ;;
esac
# pulls/N: "<merged_by login> <merge_commit_sha>"
echo "$STUB_MERGED_BY ${STUB_MERGE_SHA:-}"
EOF
    chmod +x "$TEST_TEMP_DIR/gh"
    export FW_GH_BIN="$TEST_TEMP_DIR/gh"
    export STUB_MERGED_BY=DimitriGeelen
    export FW_GH_RETRY_PAUSE=0   # T-5803: no sleep between the retry in tests
    unset STUB_GH_FAIL STUB_GH_FAIL_ONCE
}

teardown() {
    rm -rf "$TEST_TEMP_DIR"
}

_commit() {  # name email subject [file]
    local f="${4:-f.txt}"
    echo "$3" >> "$R/$f"
    git -C "$R" add "$f"
    GIT_AUTHOR_NAME="$1" GIT_AUTHOR_EMAIL="$2" git -C "$R" commit -q -m "$3"
}

@test "internal commits only: exit 0, silent, no gh call" {
    _commit op op@internal.invalid "T-0001: internal"
    _commit worker "dispatch+w1@aef.local" "T-0002: worker"
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" == *"no outside commits"* ]]
    [[ "$output" != *"FAIL outside"* ]]
    [ ! -f "$TEST_TEMP_DIR/gh.calls" ]
}

@test "outside commit pushed directly: exit 2 naming sha and author" {
    _commit "Eve Outside" eve@outside.invalid "T-0003: direct push"
    sha=$(git -C "$R" rev-parse --short=9 HEAD)
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"FAIL outside commit $sha by Eve Outside <eve@outside.invalid>"* ]]
    [[ "$output" == *"pushed directly, not through a PR"* ]]
}

@test "outside squash commit (#7) merged by the operator: exit 0" {
    _commit "Eve Outside" eve@outside.invalid "T-0004 (#3): fix thing (#7)"
    export STUB_MERGE_SHA=$(git -C "$R" rev-parse HEAD)   # T-5580: GitHub binds it to #7
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" != *"FAIL outside"* ]]
    grep -q "repos/owner/repo/pulls/7" "$TEST_TEMP_DIR/gh.calls"
}

@test "outside squash commit (#7) merged by someone else: exit 2 naming PR #7" {
    export STUB_MERGED_BY=someone
    _commit "Eve Outside" eve@outside.invalid "T-0004 (#3): fix thing (#7)"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"PR #7 merged by someone, not an approved merger"* ]]
}

@test "gh failing: exit 1 unverified, never OK" {
    export STUB_GH_FAIL=1
    _commit "Eve Outside" eve@outside.invalid "T-0004 (#3): fix thing (#7)"
    run python3 "$CHECK" audit
    [ "$status" -eq 1 ]
    [[ "$output" == *"WARN outside commit"* ]]
    [[ "$output" == *"unverified"* ]]
}

@test "outside commit before the baseline is ignored" {
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" != *old@outside.invalid* ]]
}

@test "merge-commit form with outside second parent and operator merger: exit 0" {
    git -C "$R" checkout -q -b contrib
    _commit "Eve Outside" eve@outside.invalid "T-0005 (#4): contributed change"
    export STUB_PR_COMMITS=$(git -C "$R" rev-parse HEAD)  # T-5580: GitHub lists it in #8
    git -C "$R" checkout -q bleeding-edge
    _commit op op@internal.invalid "T-0006: meanwhile" g.txt
    git -C "$R" merge -q --no-ff contrib -m "Merge pull request #8 from x/y"
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" != *"FAIL outside"* ]]
    grep -q "repos/owner/repo/pulls/8" "$TEST_TEMP_DIR/gh.calls"
}

@test "merge-commit form merged by someone else: exit 2 naming PR #8" {
    export STUB_MERGED_BY=someone
    git -C "$R" checkout -q -b contrib
    _commit "Eve Outside" eve@outside.invalid "T-0005 (#4): contributed change"
    git -C "$R" checkout -q bleeding-edge
    git -C "$R" merge -q --no-ff contrib -m "Merge pull request #8 from x/y"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"PR #8 merged by someone"* ]]
}

@test "no policy file: not configured, exit 0" {
    export FW_INTERNAL_IDENTITIES="$TEST_TEMP_DIR/absent.yaml"
    _commit "Eve Outside" eve@outside.invalid "T-0003: direct push"
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" == *"not configured"* ]]
}

@test "operator pending lists an open FAIL alarm with commit and author" {
    _commit "Eve Outside" eve@outside.invalid "T-0003: direct push"
    sha=$(git -C "$R" rev-parse --short=9 HEAD)
    run python3 -c "import sys; sys.path.insert(0, '$FRAMEWORK_ROOT/lib'); import operator_pending as o; d={'inceptions':[],'reviews':[],'runmes':[],'paid_proposals':[],'waiting_on_agent':0,'outside_commits':o.outside_commit_alarms()}; print(o.render(d))"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Outside commits"* ]]
    [[ "$output" == *"$sha"* ]]
    [[ "$output" == *"eve@outside.invalid"* ]]
}

# ── T-5155: a PR merged with a custom merge subject is found through GitHub ─────────────────

@test "T-5155: outside commit in a PR merged by the operator under a custom subject: exit 0" {
    export STUB_COMMIT_PRS=115
    _commit "Eve Outside" eve@outside.invalid "T-5006 (#114): docs fix"
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 operator-merged"* ]]
    grep -q "commits/.*/pulls" "$TEST_TEMP_DIR/gh.calls"
    grep -q "repos/owner/repo/pulls/115" "$TEST_TEMP_DIR/gh.calls"
}

@test "T-5155: the PR that contains it was merged by someone else: exit 2 naming the PR" {
    export STUB_COMMIT_PRS=115 STUB_MERGED_BY=someone
    _commit "Eve Outside" eve@outside.invalid "T-5006 (#114): docs fix"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"PR #115 merged by someone, not an approved merger"* ]]
}

@test "T-5155: GitHub cannot be asked: still FAIL, with the reason" {
    export STUB_GH_FAIL=1
    _commit "Eve Outside" eve@outside.invalid "T-0003: direct push"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    # T-5803: still FAIL (T-5155), but worded as what is known, with a retry remedy
    [[ "$output" == *"could not confirm it came through a PR"* ]]
    [[ "$output" == *"GitHub could not be asked"* ]]
    [[ "$output" == *"retry the push"* ]]
    [[ "$output" != *"pushed directly"* ]]
}

@test "T-5803: a PR named mid-subject is a hint: GitHub unreachable gives WARN unverified, not FAIL" {
    export STUB_GH_FAIL=1
    _commit "Eve Outside" eve@outside.invalid "T-5301 (#68): doctor: remedy text"
    run python3 "$CHECK" audit
    [ "$status" -eq 1 ]
    [[ "$output" == *"WARN outside commit"* ]]
    [[ "$output" == *"PR #68 unverified"* ]]
}

@test "T-5803: one transient gh failure is retried and the commit verifies" {
    export STUB_GH_FAIL_ONCE=1 STUB_COMMIT_PRS=115
    _commit "Eve Outside" eve@outside.invalid "T-5006 (#114): docs fix"
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 operator-merged"* ]]
    [ -f "$TEST_TEMP_DIR/gh.failed-once" ]
}

# ── T-5580: PR membership is verified, and pushed commits are judged by provenance ─────────

@test "T-5580: subject naming an operator-merged PR the commit is not in: exit 2" {
    _commit "Eve Outside" eve@outside.invalid "T-0007: harmless looking (#7)"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"GitHub does not place this commit in PR #7"* ]]
}

@test "T-5580: merge titled for an operator-merged PR the second parent is not in: exit 2" {
    git -C "$R" checkout -q -b contrib
    _commit "Eve Outside" eve@outside.invalid "T-0005: contributed change"
    git -C "$R" checkout -q bleeding-edge
    git -C "$R" merge -q --no-ff contrib -m "Merge pull request #8 from x/y"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"does not place this commit in PR #8"* ]]
}

_pushed() {  # push range from BASE to the tip of bleeding-edge
    echo "$BASE..$(git -C "$R" rev-parse refs/heads/bleeding-edge)"
}

@test "T-5580: pushed PR content with an internal-looking e-mail: exit 2 (e-mail plays no part)" {
    _commit worker "dispatch+w9@aef.local" "T-0008: looks internal"
    sha=$(git -C "$R" rev-parse HEAD)
    export STUB_GH_KNOWN="$sha" STUB_MERGED_BY=""      # GitHub holds it; no PR merged it
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"FAIL outside commit ${sha:0:9} by worker <dispatch+w9@aef.local>"* ]]
    [[ "$output" == *"already on GitHub but not in a PR the operator merged"* ]]
}

@test "T-5580: pushed commit with a (#N) subject for an operator-merged PR it is not in: exit 2" {
    _commit op op@internal.invalid "T-0009: tidy (#7)"
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)"
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"does not place this commit in PR #7"* ]]
}

@test "T-5580: FW_PUSH_RANGE from the pre-push hook is honoured" {
    _commit op op@internal.invalid "T-0008: looks internal"
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_MERGED_BY=""
    FW_PUSH_RANGE="$(_pushed)" run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"already on GitHub"* ]]
}

@test "T-5580: GitHub unreachable during a push: exit 2 (blocks), not a WARN" {
    _commit op op@internal.invalid "T-0010: own work"
    export STUB_GH_FAIL=1
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"unverifiable"* ]]
    [[ "$output" == *"gh auth status"* ]]
    [[ "$output" != *"WARN outside"* ]]
}

@test "T-5580: unexpected GitHub answer during a push: exit 2" {
    _commit op op@internal.invalid "T-0010: own work"
    export STUB_GH_ODD=1
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"unverifiable"* ]]
}

@test "T-5580: an unverified branch alarm blocks at push time (WARN becomes FAIL)" {
    _commit "Eve Outside" eve@outside.invalid "T-0004: fix thing (#7)"
    export STUB_GH_FAIL=1
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"blocks the push: unverifiable"* ]]
}

@test "T-5580: malformed push range: exit 3 (could not run, the audit FAILs)" {
    run python3 "$CHECK" audit --push-range "nonsense"
    [ "$status" -eq 3 ]
    run python3 "$CHECK" audit --push-range "$BASE..0000000000000000000000000000000000000001"
    [ "$status" -eq 3 ]
}

@test "T-5580 control: own commits GitHub has never seen push clean" {
    _commit op op@internal.invalid "T-0011: own work"
    _commit worker "dispatch+w1@aef.local" "T-0012: worker"
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"2 made here"* ]]
}

@test "T-5580 control: pushed commit in a PR the operator merged: exit 0" {
    _commit op op@internal.invalid "T-0013: landed via PR"
    sha=$(git -C "$R" rev-parse HEAD)
    export STUB_GH_KNOWN="$sha" STUB_COMMIT_PRS=21
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 in an operator-merged PR"* ]]
}

@test "T-5580 control: commits on a trusted remote branch are not re-judged; fork and PR-mirror refs are" {
    _commit op op@internal.invalid "T-0014: already published"
    pub=$(git -C "$R" rev-parse HEAD)
    git -C "$R" remote add origin https://github.com/owner/repo.git
    git -C "$R" update-ref refs/remotes/origin/bleeding-edge "$pub"
    export STUB_GH_KNOWN="$pub" STUB_MERGED_BY=""
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"no commit new to the remote"* ]]
    git -C "$R" update-ref -d refs/remotes/origin/bleeding-edge
    git -C "$R" update-ref refs/remotes/origin/pr/5 "$pub"
    git -C "$R" remote add eve https://github.com/eve/repo.git
    git -C "$R" update-ref refs/remotes/eve/feature "$pub"
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"already on GitHub"* ]]
}

@test "T-5580 control: empty push range is clean" {
    head=$(git -C "$R" rev-parse HEAD)
    run python3 "$CHECK" audit --push-range "$head..$head"
    [ "$status" -eq 0 ]
    [[ "$output" == *"no commit new to the remote"* ]]
}

@test "T-5580 control: signed by a key in the AEF allowed-signers file passes without asking GitHub" {
    command -v ssh-keygen >/dev/null
    ssh-keygen -q -t ed25519 -N "" -f "$TEST_TEMP_DIR/aef" >/dev/null
    echo "aef@aef.local $(cat "$TEST_TEMP_DIR/aef.pub")" > "$TEST_TEMP_DIR/signers"
    export FW_AEF_ALLOWED_SIGNERS="$TEST_TEMP_DIR/signers"
    echo signed >> "$R/f.txt"; git -C "$R" add f.txt
    git -C "$R" -c gpg.format=ssh -c user.signingkey="$TEST_TEMP_DIR/aef" commit -q -S -m "T-0015: signed"
    sha=$(git -C "$R" rev-parse HEAD)
    export STUB_GH_KNOWN="$sha" STUB_MERGED_BY=""      # even though GitHub holds it
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 AEF-signed"* ]]
    ! grep -q "commits/$sha " "$TEST_TEMP_DIR/gh.calls" 2>/dev/null || false
    # a key NOT in the file does not count
    ssh-keygen -q -t ed25519 -N "" -f "$TEST_TEMP_DIR/other" >/dev/null
    echo again >> "$R/f.txt"; git -C "$R" add f.txt
    git -C "$R" -c gpg.format=ssh -c user.signingkey="$TEST_TEMP_DIR/other" commit -q -S -m "T-0016: other key"
    export STUB_GH_KNOWN="$sha $(git -C "$R" rev-parse HEAD)"
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"1 AEF-signed"* ]]
}

# T-5606: a commit published only by our own tag on a trusted remote (be-tag pushed ahead of
# its branch) is published content, the same trust as a remote branch.
_tag_fixture() {  # commit published via an annotated tag on a local bare "origin"
    _commit op op@internal.invalid "T-0020: published by a tag only"
    TAGGED=$(git -C "$R" rev-parse HEAD)
    git -C "$R" tag -a v9.9.9-be.1 -m be "$TAGGED"
    git init -q --bare "$TEST_TEMP_DIR/origin.git"
    git -C "$R" remote add origin "$TEST_TEMP_DIR/origin.git"
    export STUB_GH_KNOWN="$TAGGED" STUB_MERGED_BY=""   # GitHub holds it, no PR merged it
}

@test "T-5606: commit reachable only from a tag on the trusted remote at the same commit passes" {
    _tag_fixture
    git -C "$R" push -q origin refs/tags/v9.9.9-be.1
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"no commit new to the remote"* ]]
    # a later own commit on top is still judged on its own (made here)
    _commit op op@internal.invalid "T-0021: next"
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 made here"* ]]
}

@test "T-5606: lightweight tag on the trusted remote at the same commit also passes" {
    _commit op op@internal.invalid "T-0022: light"
    sha=$(git -C "$R" rev-parse HEAD)
    git -C "$R" tag light "$sha"
    git init -q --bare "$TEST_TEMP_DIR/origin.git"
    git -C "$R" remote add origin "$TEST_TEMP_DIR/origin.git"
    git -C "$R" push -q origin refs/tags/light
    export STUB_GH_KNOWN="$sha" STUB_MERGED_BY=""
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 0 ]
}

@test "T-5606: the tag only local still FAILs" {
    _tag_fixture
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"already on GitHub"* ]]
}

@test "T-5606: the remote tag pointing at another commit still FAILs" {
    _tag_fixture
    git -C "$R" tag -a other -m o "$BASE"
    git -C "$R" push -q origin refs/tags/other:refs/tags/v9.9.9-be.1
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"already on GitHub"* ]]
}

@test "T-5606: the tag on an untrusted (fork) remote still FAILs" {
    _tag_fixture
    git -C "$R" remote remove origin
    git -C "$R" remote add eve https://github.com/eve/repo.git
    git -C "$R" push -q "$TEST_TEMP_DIR/origin.git" refs/tags/v9.9.9-be.1
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"already on GitHub"* ]]
}

@test "T-5606: remote tags unreadable: today's verdict (FAIL) and the summary says so" {
    _tag_fixture
    git -C "$R" push -q origin refs/tags/v9.9.9-be.1
    git -C "$R" remote set-url origin "$TEST_TEMP_DIR/gone.git"
    run python3 "$CHECK" audit --push-range "$(_pushed)"
    [ "$status" -eq 2 ]
    [[ "$output" == *"already on GitHub"* ]]
    [[ "$output" == *"tags not trusted from origin (could not be read)"* ]]
}

# ── T-5821: a second approved merger (operator ruling D-1249: MikeEchoVoid is a maintainer) ──

_approve() {  # append an approved_mergers list to the test policy
    printf 'approved_mergers:\n' >> "$TEST_TEMP_DIR/policy.yaml"
    for m in "$@"; do printf '  - %s\n' "$m" >> "$TEST_TEMP_DIR/policy.yaml"; done
}

@test "T-5821: a PR merged by a listed second maintainer is accepted" {
    _approve MikeEchoVoid
    export STUB_MERGED_BY=MikeEchoVoid STUB_COMMIT_PRS=118
    _commit "Mehdi Outside" mehdi@outside.invalid "T-5797 (#117): cap mcp"
    run python3 "$CHECK" audit
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 operator-merged"* ]]
}

@test "T-5821: a PR merged by an unlisted login still FAILs, naming the approved mergers" {
    _approve MikeEchoVoid
    export STUB_MERGED_BY=someone-else STUB_COMMIT_PRS=118
    _commit "Mehdi Outside" mehdi@outside.invalid "T-5797 (#117): cap mcp"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"merged by someone-else, not an approved merger (DimitriGeelen, MikeEchoVoid)"* ]]
}

@test "T-5821: without an approved_mergers list only the operator counts, as before" {
    export STUB_MERGED_BY=MikeEchoVoid STUB_COMMIT_PRS=118
    _commit "Mehdi Outside" mehdi@outside.invalid "T-5797 (#117): cap mcp"
    run python3 "$CHECK" audit
    [ "$status" -eq 2 ]
    [[ "$output" == *"not an approved merger (DimitriGeelen)"* ]]
}
