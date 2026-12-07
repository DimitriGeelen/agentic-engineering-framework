#!/usr/bin/env bats
# T-5595 — a be-tag that carries a merged outside change to protected files is not announced to
# field projects until one credential-free throwaway run of it has passed (operator ruling
# 2026-12-05, T-5577 decision 2). Fixture repos and a stubbed gh / container engine only: nothing
# here calls GitHub, runs a container, tags or pushes the framework repo.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export TEST_TEMP_DIR FRAMEWORK_ROOT
    GATE="$FRAMEWORK_ROOT/lib/be_tag_gate.py"

    R="$TEST_TEMP_DIR/repo"
    git init -q -b bleeding-edge "$R"
    git -C "$R" config user.email op@internal.invalid
    git -C "$R" config user.name op
    git -C "$R" config core.hooksPath /dev/null
    _commit op op@internal.invalid "T-0000: base" README.md
    git -C "$R" tag -a v1.0.0 -m release

    cat > "$TEST_TEMP_DIR/policy.yaml" <<EOF
baseline_commit: $(git -C "$R" rev-parse HEAD)
operator_github_login: DimitriGeelen
internal_authors:
  - op@internal.invalid
EOF
    export FW_INTERNAL_IDENTITIES="$TEST_TEMP_DIR/policy.yaml"
    export FW_GITHUB_REPO="owner/repo"
    export PROJECT_ROOT="$R"
    export FW_THROWAWAY_LEDGER="$TEST_TEMP_DIR/runs.jsonl"
    unset CLAUDECODE

    # Same stub shape as t5049_outside_commits.bats.
    cat > "$TEST_TEMP_DIR/gh" <<'EOF'
#!/bin/bash
echo "$*" >> "$TEST_TEMP_DIR/gh.calls"
[ -n "$STUB_GH_FAIL" ] && { echo "gh: not authenticated" >&2; exit 4; }
path=""; for a in "$@"; do case "$a" in repos/*) path="$a"; break ;; esac; done
case "$path" in
    */commits/*/pulls) echo "${STUB_COMMIT_PRS:-}"; exit 0 ;;
    */pulls/*/commits) for s in ${STUB_PR_COMMITS:-}; do echo "$s"; done; exit 0 ;;
    */commits/*) sha="${path##*/}"
        case " ${STUB_GH_KNOWN:-} " in *" $sha "*) echo "$sha"; exit 0 ;; esac
        echo "gh: No commit found for SHA: $sha (HTTP 422)" >&2; exit 1 ;;
esac
echo "${STUB_MERGED_BY:-DimitriGeelen} ${STUB_MERGE_SHA:-}"
EOF
    chmod +x "$TEST_TEMP_DIR/gh"
    export FW_GH_BIN="$TEST_TEMP_DIR/gh"
    unset STUB_GH_FAIL STUB_COMMIT_PRS STUB_PR_COMMITS STUB_GH_KNOWN STUB_MERGE_SHA STUB_MERGED_BY
}

teardown() { rm -rf "$TEST_TEMP_DIR"; }

_commit() {  # name email subject file
    mkdir -p "$(dirname "$R/$4")"
    echo "$3" >> "$R/$4"
    git -C "$R" add "$4"
    GIT_AUTHOR_NAME="$1" GIT_AUTHOR_EMAIL="$2" git -C "$R" commit -q -m "$3"
}
_tag() { git -C "$R" tag -a "$1" -m be; }
gate() { python3 "$GATE" "$@"; }

@test "reproduction: merged outside change to a protected file holds the announcement" {
    _commit "Out Sider" out@outside.invalid "change the upgrade code" lib/upgrade.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="7"
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 1 ]
    [[ "$output" == *"HELD"* ]]
    [[ "$output" == *"PR #7"* ]]
    [[ "$output" == *"lib/upgrade.sh"* ]]
    [[ "$output" == *"throwaway-run v1.0.1-be.1"* ]]
    [[ "$output" == *"--bypass"* ]]
}

@test "reproduction via the release verb: be-announce prints no field-project notice" {
    _commit "Out Sider" out@outside.invalid "change the upgrade code" lib/upgrade.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="7"
    _tag v1.0.1-be.1
    run bash -c 'cd "$1"; source "$2/lib/release.sh"; release_be_announce v1.0.1-be.1' _ "$R" "$FRAMEWORK_ROOT"
    [ "$status" -eq 1 ]
    [[ "$output" != *"Field projects"* ]]
}

@test "be-tag on such a range tags, holds the notice, exits 3" {
    _commit "Out Sider" out@outside.invalid "change the upgrade code" lib/upgrade.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="7"
    run bash -c 'cd "$1"; source "$2/lib/release.sh"; release_be_tag' _ "$R" "$FRAMEWORK_ROOT"
    [ "$status" -eq 3 ]
    [[ "$output" == *"Tagged"* ]]
    [[ "$output" == *"HELD"* ]]
    [[ "$output" != *"Field projects"* ]]
    git -C "$R" rev-parse -q --verify refs/tags/v1.0.1-be.1
}

@test "merge-commit binding by PR merge sha (subject hint only) is detected" {
    _commit "Out Sider" out@outside.invalid "outside change (#9)" bin/fw
    local sha; sha="$(git -C "$R" rev-parse HEAD)"
    export STUB_GH_KNOWN="$sha" STUB_COMMIT_PRS="" STUB_MERGE_SHA="$sha"
    _tag v1.0.1-be.1
    run gate scan v1.0.1-be.1
    [ "$status" -eq 1 ]
    [[ "$output" == *"merged pull request #9"* ]]
}

@test "author e-mail plays no part: an internal-looking author in a merged PR is still held" {
    _commit op op@internal.invalid "looks internal" agents/x.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="3"
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 1 ]
}

@test "fails closed: GitHub cannot be asked about a protected commit -> held, cannot decide" {
    _commit op op@internal.invalid "T-0001: internal code" lib/x.py
    export STUB_GH_FAIL=1
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 2 ]
    [[ "$output" == *"cannot decide"* ]]
    [[ "$output" == *"gh auth status"* ]]
}

@test "fails closed: no github repository to ask while the intake policy exists -> held" {
    _commit op op@internal.invalid "T-0001: internal code" lib/x.py
    unset FW_GITHUB_REPO
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 2 ]
}

@test "fails closed: unknown tag and no earlier tag are cannot-decide, never allowed" {
    run gate announce v9.9.9-be.1
    [ "$status" -eq 2 ]
    run gate announce v1.0.0
    [ "$status" -eq 2 ]
    [[ "$output" == *"--since"* ]]
}

@test "negative control: documentation-only outside change is announced, no GitHub call" {
    _commit "Out Sider" out@outside.invalid "docs fix" docs/guide.md
    export STUB_COMMIT_PRS="1"
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 0 ]
    [[ "$output" == *"No throwaway run needed"* ]]
    [ ! -f "$TEST_TEMP_DIR/gh.calls" ]
}

@test "negative control: internal commits made here (GitHub never saw them) are announced" {
    _commit op op@internal.invalid "T-0001: internal code" lib/x.py
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 0 ]
}

@test "negative control: internal commits pushed directly (on GitHub, no merged PR) are announced" {
    _commit op op@internal.invalid "T-0001: internal code" lib/x.py
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS=""
    _tag v1.0.1-be.1
    run gate announce v1.0.1-be.1
    [ "$status" -eq 0 ]
}

@test "negative control: no outside-intake policy -> not configured, announced (be-tag prints notice)" {
    rm -f "$TEST_TEMP_DIR/policy.yaml"
    _commit "Out Sider" out@outside.invalid "change" lib/upgrade.sh
    run bash -c 'cd "$1"; source "$2/lib/release.sh"; release_be_tag' _ "$R" "$FRAMEWORK_ROOT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Field projects"* ]]
}

@test "only the range since the previous be-tag is judged" {
    _commit "Out Sider" out@outside.invalid "change" lib/upgrade.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="7"
    _tag v1.0.1-be.1
    _commit op op@internal.invalid "T-0002: docs" docs/a.md
    _tag v1.0.1-be.2
    run gate announce v1.0.1-be.2
    [ "$status" -eq 0 ]
}

@test "a passing record for the tag's commit releases the hold; fail or another commit does not" {
    _commit "Out Sider" out@outside.invalid "change" lib/upgrade.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="7"
    _tag v1.0.1-be.1
    run gate record v1.0.1-be.1 --result fail --engine docker --image i --tests t
    [ "$status" -eq 1 ]
    run gate announce v1.0.1-be.1
    [ "$status" -eq 1 ]
    # a pass row naming a different commit does not count
    echo '{"tag":"v1.0.1-be.1","commit":"0000000000000000000000000000000000000000","result":"pass","network":"none"}' >> "$FW_THROWAWAY_LEDGER"
    run gate announce v1.0.1-be.1
    [ "$status" -eq 1 ]
    run gate record v1.0.1-be.1 --result pass --engine docker --image i --tests t
    [ "$status" -eq 0 ]
    grep -q '"does_not_prove"' "$FW_THROWAWAY_LEDGER"
    run gate announce v1.0.1-be.1
    [ "$status" -eq 0 ]
    [[ "$output" == *"Throwaway run passed"* ]]
}

@test "bypass: refused under agent control, operator use logged Tier 2" {
    _commit "Out Sider" out@outside.invalid "change" lib/upgrade.sh
    export STUB_GH_KNOWN="$(git -C "$R" rev-parse HEAD)" STUB_COMMIT_PRS="7"
    _tag v1.0.1-be.1
    run env CLAUDECODE=1 python3 "$GATE" announce v1.0.1-be.1 --bypass --reason "x"
    [ "$status" -eq 3 ]
    [[ "$output" == *"refused under agent control"* ]]
    [ ! -f "$R/.context/working/.gate-bypass-log.yaml" ]
    run gate announce v1.0.1-be.1 --bypass
    [ "$status" -eq 3 ]
    run gate announce v1.0.1-be.1 --bypass --reason "operator ran it by hand"
    [ "$status" -eq 0 ]
    grep -q "be-tag-throwaway-run" "$R/.context/working/.gate-bypass-log.yaml"
    grep -q "tier: 2" "$R/.context/working/.gate-bypass-log.yaml"
}

_stub_engine() {  # $1 = rc the tests step reports
    cat > "$TEST_TEMP_DIR/engine" <<EOF
#!/bin/bash
echo "\$*" >> "$TEST_TEMP_DIR/engine.calls"
[ "\$1" = image ] && exit \${STUB_NO_IMAGE:+1}0
out=""; prev=""
for a in "\$@"; do [ "\$prev" = -v ] && case "\$a" in *:/out) out="\${a%:/out}" ;; esac; prev="\$a"; done
for s in env init upgrade; do echo 0 > "\$out/\$s.rc"; done
echo $1 > "\$out/tests.rc"; printf 'ok 1 a\nok 2 b\n' > "\$out/tests.out"
[ "$1" = 0 ] || echo "not ok 3 c" >> "\$out/tests.out"
EOF
    chmod +x "$TEST_TEMP_DIR/engine"
    export FW_THROWAWAY_ENGINE="$TEST_TEMP_DIR/engine"
}

@test "throwaway run: --network none, no host env or credential mounts, pass recorded" {
    _commit "Out Sider" out@outside.invalid "change" lib/upgrade.sh
    _tag v1.0.1-be.1
    _stub_engine 0
    run bash "$FRAMEWORK_ROOT/lib/be-throwaway-run.sh" v1.0.1-be.1
    [ "$status" -eq 0 ]
    local call; call="$(grep '^run ' "$TEST_TEMP_DIR/engine.calls")"
    [[ "$call" == *"--network none"* ]]
    [[ "$call" == *"--cap-drop ALL"* ]]
    [[ "$call" != *" -e "* && "$call" != *"--env"* ]]
    [[ "$call" != *"$HOME"* && "$call" != *".ssh"* && "$call" != *".config"* ]]
    [ "$(grep -o ' -v ' <<<"$call" | wc -l)" -eq 3 ]
    grep -q '"result": "pass"' "$FW_THROWAWAY_LEDGER"
    grep -q '"network": "none"' "$FW_THROWAWAY_LEDGER"
}

@test "throwaway run: a failing test is recorded as fail; a missing image records nothing" {
    _commit "Out Sider" out@outside.invalid "change" lib/upgrade.sh
    _tag v1.0.1-be.1
    _stub_engine 1
    run bash "$FRAMEWORK_ROOT/lib/be-throwaway-run.sh" v1.0.1-be.1
    [ "$status" -eq 1 ]
    grep -q '"result": "fail"' "$FW_THROWAWAY_LEDGER"
    rm -f "$FW_THROWAWAY_LEDGER"
    run env STUB_NO_IMAGE=1 bash "$FRAMEWORK_ROOT/lib/be-throwaway-run.sh" v1.0.1-be.1
    [ "$status" -eq 2 ]
    [[ "$output" == *"--build-image"* ]]
    [ ! -f "$FW_THROWAWAY_LEDGER" ]
}
