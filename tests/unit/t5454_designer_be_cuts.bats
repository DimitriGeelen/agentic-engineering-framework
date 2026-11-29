#!/usr/bin/env bats
# T-5454 — Workflow Designer be cuts (designer-vX.Y.Z-be.N, 832 T-1539).
#
# Operator decision 2026-11-29: AEF bleeding-edge follows every designer cut (be
# included); an AEF stable release ships only a stable designer release. Four legs:
#   1. one semver comparator (lib/designer-version.sh): X.Y.Z < X.Y.(Z+1)-be.1 <
#      -be.2 < -be.10 < X.Y.(Z+1) — the order `sort -V` and the old integer-tuple
#      compare both got wrong;
#   2. `fw designer check-currency` compares the pin with the newest cut of EITHER kind;
#   3. `fw designer sync --from-tag designer-vX.Y.Z-be.N` end to end (build + validator,
#      all three sha anchors, be-suffixed file names) against a fixture origin;
#   4. `fw release tag-and-release` refuses while the pin names a be cut (dry-run
#      reports); a stable pin passes; `fw release be-tag` is unaffected.
# HERMETIC: fixture repos and temp pins only; the live policy/designer-pin.yaml is
# never read for a verdict nor written.

load ../test_helper

setup() {
    LIBV="$FRAMEWORK_ROOT/lib/designer-version.sh"
    SCRIPT="$FRAMEWORK_ROOT/agents/designer/designer.sh"
    LIBR="$FRAMEWORK_ROOT/lib/release.sh"
    T="$BATS_TEST_TMPDIR"
    export FW_DOCTOR_SMOKE=0 FW_SKIP_DESIGNER_CURRENCY=0
}

teardown() { :; }

_cmp() { bash -c "source '$LIBV'; designer_version_cmp '$1' '$2'"; }
_strip() { printf '%s\n' "$output" | sed 's/\x1b\[[0-9;]*m//g'; }

# ── leg 1: comparator ────────────────────────────────────────────────────────

@test "comparator: be cuts precede their stable release, in numeric be order" {
    local chain=(0.54.0 0.55.0-be.1 0.55.0-be.2 0.55.0-be.10 0.55.0 0.55.1-be.1 0.55.1 0.56.0-be.1 1.0.0)
    local i j
    for ((i = 0; i < ${#chain[@]}; i++)); do
        for ((j = 0; j < ${#chain[@]}; j++)); do
            local want=0
            [ $i -lt $j ] && want=-1
            [ $i -gt $j ] && want=1
            run _cmp "${chain[i]}" "${chain[j]}"
            [ "$output" = "$want" ] || { echo "cmp ${chain[i]} ${chain[j]} = $output, want $want"; false; }
        done
    done
}

@test "comparator: sort -V gets the be/stable pair wrong (why it is not used)" {
    run bash -c "printf '0.55.0\n0.55.0-be.1\n' | sort -V | tail -1"
    [ "$output" = "0.55.0-be.1" ]       # sort -V: be.1 ABOVE 0.55.0 — wrong for semver
    run _cmp 0.55.0-be.1 0.55.0
    [ "$output" = "-1" ]
}

@test "comparator: PL-021 integer order kept; prefixes and build metadata ignored" {
    run _cmp 0.9.0 0.11.0;                  [ "$output" = "-1" ]
    run _cmp designer-v0.55.0-be.3 v0.55.0-be.3; [ "$output" = "0" ]
    run _cmp 0.55.0+abc 0.55.0;             [ "$output" = "0" ]
    run _cmp 1.2 1.2.0;                     [ "$output" = "0" ]
    run bash -c "source '$LIBV'; designer_version_is_be 0.55.0-be.1 && ! designer_version_is_be 0.55.0 && designer_version_is_be designer-v1.0.0-be.12 && ! designer_version_is_be 1.0.0-rc.1"
    [ "$status" -eq 0 ]
}

# ── leg 2: currency over cuts of either kind ─────────────────────────────────

_origin_with_tags() {
    ORIGIN="$T/origin-$RANDOM.git"; local work="$T/work-$RANDOM"
    git init -q --bare "$ORIGIN"; git init -q "$work"
    git -C "$work" -c user.email=t@t -c user.name=t commit -q --allow-empty -m fixture
    local v; for v in "$@"; do git -C "$work" -c user.email=t@t -c user.name=t tag -a "designer-v$v" -m "$v"; done
    git -C "$work" push -q "$ORIGIN" HEAD:refs/heads/main --tags
}
_cur_pin() { printf 'version: "%s"\nsource_origin: "%s"\n' "$1" "$ORIGIN" > "$T/pin.yaml"; }
_currency() { run env FW_DESIGNER_PIN_FILE="$T/pin.yaml" PROJECT_ROOT="$T" bash "$SCRIPT" check-currency; }

@test "currency: stable pin behind a newer be cut WARNs, naming the be cut" {
    _origin_with_tags 0.54.0 0.55.0-be.1 0.55.0-be.2
    _cur_pin 0.54.0; _currency
    [ "$status" -eq 0 ]
    _strip | grep -q "pin is behind its origin — pinned 0.54.0, newest released 0.55.0-be.2 (be cut)"
}

@test "currency: be pin behind a later be cut WARNs; be.10 beats be.9 (numeric)" {
    _origin_with_tags 0.54.0 0.55.0-be.9 0.55.0-be.10
    _cur_pin 0.55.0-be.9; _currency
    _strip | grep -q "newest released 0.55.0-be.10"
}

@test "currency: be pin behind the stable release of the same version WARNs" {
    _origin_with_tags 0.55.0-be.1 0.55.0-be.2 0.55.0
    _cur_pin 0.55.0-be.2; _currency
    _strip | grep -q "pinned 0.55.0-be.2, newest released 0.55.0 (stable)"
}

@test "currency (discriminator): stable pin with its own earlier be cuts on origin is OK, not behind" {
    _origin_with_tags 0.55.0-be.1 0.55.0-be.2 0.55.0
    _cur_pin 0.55.0; _currency
    _strip | grep -q "designer pin current with origin (newest released 0.55.0, stable)"
    ! _strip | grep -q "pin is behind" || false
}

@test "currency: be pin at the newest be cut is OK; foreign designer-v* tag shapes are ignored" {
    _origin_with_tags 0.54.0 0.55.0-be.3 99.0.0-rc.1 garbage
    _cur_pin 0.55.0-be.3; _currency
    _strip | grep -q "designer pin current with origin (newest released 0.55.0-be.3, be cut)"
}

# ── leg 3: sync --from-tag with a be tag ─────────────────────────────────────

@test "sync --from-tag designer-vX.Y.Z-be.N installs build + validator, all three anchors" {
    local V=0.55.0-be.2 O="$T/be-origin" R="$T/root"
    mkdir -p "$O/dist/aef-authoring-kit-$V" "$R/policy" "$R/bin"
    printf '#!/usr/bin/env bash\necho http://localhost:0\n' > "$R/bin/fw"; chmod +x "$R/bin/fw"
    git init -q "$O"
    printf 'BE-BUILD-%s' "$V" > "$O/dist/aef-workflow-designer-$V.html"
    printf 'print("validator %s")\n' "$V" > "$O/dist/aef-authoring-kit-$V/validate-workflow.py"
    local vsha; vsha="$(sha256sum "$O/dist/aef-authoring-kit-$V/validate-workflow.py" | cut -d' ' -f1)"
    printf '%s  validate-workflow.py\n' "$vsha" > "$O/dist/aef-authoring-kit-$V/SHA256SUMS"
    local ksha bsha bbytes
    ksha="$(sha256sum "$O/dist/aef-authoring-kit-$V/SHA256SUMS" | cut -d' ' -f1)"
    bsha="$(sha256sum "$O/dist/aef-workflow-designer-$V.html" | cut -d' ' -f1)"
    bbytes="$(stat -c %s "$O/dist/aef-workflow-designer-$V.html")"
    printf 'latest: "%s"\nartifact: "dist/aef-workflow-designer-%s.html"\nsha256: "%s"\nbytes: %s\nkit_sha256: "%s"\n' \
        "$V" "$V" "$bsha" "$bbytes" "$ksha" > "$O/dist/MANIFEST.yaml"
    git -C "$O" -c user.email=t@t -c user.name=t add -A
    git -C "$O" -c user.email=t@t -c user.name=t commit -qm "cut $V"
    git -C "$O" -c user.email=t@t -c user.name=t tag -a "designer-v$V" -m "be cut $V"
    cat > "$R/policy/designer-pin.yaml" <<EOF
version: "$V"
sha256: "$bsha"
bytes: $bbytes
source_artifact: "dist/aef-workflow-designer-$V.html"
source_tag: "designer-v$V"
source_manifest: "dist/MANIFEST.yaml"
source_origin: "$O"
vendored_path: "vendor/designer/aef-workflow-designer-$V.html"
validator_source: "dist/aef-authoring-kit-$V/validate-workflow.py"
validator_sums: "dist/aef-authoring-kit-$V/SHA256SUMS"
validator_kit_sha256: "$ksha"
validator_sha256: "$vsha"
validator_path: "vendor/designer/validate-workflow-$V.py"
EOF
    run env -u FRAMEWORK_ROOT FW_DESIGNER_PIN_FILE="$R/policy/designer-pin.yaml" PROJECT_ROOT="$R" \
        bash "$SCRIPT" sync --from-tag "designer-v$V"
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    _strip | grep -q "MANIFEST anchor"
    _strip | grep -q "pin anchor: sha matches pin ($V)"
    _strip | grep -q "validator anchors: kit SHA256SUMS (pin + MANIFEST), kit line and pin agree"
    cmp "$O/dist/aef-workflow-designer-$V.html" "$R/vendor/designer/aef-workflow-designer-$V.html"
    cmp "$O/dist/aef-authoring-kit-$V/validate-workflow.py" "$R/vendor/designer/validate-workflow-$V.py"
    [ "$(stat -c %a "$R/vendor/designer/aef-workflow-designer-$V.html")" = 444 ]
    # status reads the be pin as present
    run env -u FRAMEWORK_ROOT FW_DESIGNER_PIN_FILE="$R/policy/designer-pin.yaml" PROJECT_ROOT="$R" bash "$SCRIPT" status
    _strip | grep -q "version:      $V"
    _strip | grep -q "PRESENT ✓"
}

# ── leg 4: release gate ──────────────────────────────────────────────────────

_release_repo() {
    REPO="$T/rel"; local O="$T/rel-origin.git"
    git init -q --bare -b master "$O"
    mkdir -p "$REPO/policy"; git -C "$REPO" init -q -b master
    git -C "$REPO" config user.email t@t; git -C "$REPO" config user.name t
    git -C "$REPO" config commit.gpgsign false
    echo 1.0.0 > "$REPO/VERSION"
    printf 'version: "%s"\nsha256: "x"\n' "$1" > "$REPO/policy/designer-pin.yaml"
    echo base > "$REPO/f"; git -C "$REPO" add -A; git -C "$REPO" commit -qm c1
    git -C "$REPO" tag v1.0.0
    git -C "$REPO" remote add origin "$O"; git -C "$REPO" push -q origin master v1.0.0
    git -C "$REPO" checkout -q -b bleeding-edge
    echo dev > "$REPO/f2"; git -C "$REPO" add f2; git -C "$REPO" commit -qm "T-1: dev"
    STUB="$T/stub"; mkdir -p "$STUB"; printf '#!/bin/sh\nexit 0\n' > "$STUB/gh"; chmod +x "$STUB/gh"
    env PROJECT_ROOT="$REPO" bash -c "source '$LIBR'; release_decide v1.0.1 --by operator --ref 'test decision fixture'" >/dev/null 2>&1
}
_release() {
    run env -u FW_DESIGNER_PIN_FILE PATH="$STUB:$PATH" PROJECT_ROOT="$REPO" RELEASE_TAG_RETRY_SLEEP=0 \
        bash -c "source '$LIBR'; release_main $*" 2>&1 </dev/null
}

@test "release gate (negative): be-cut pin refuses, names the version and the fix, changes nothing" {
    _release_repo 0.55.0-be.2
    local master_before; master_before="$(git -C "$REPO" rev-parse master)"
    _release tag-and-release
    [ "$status" -eq 1 ]
    _strip | grep -q "REFUSING to release v1.0.1:.*pins Workflow Designer 0.55.0-be.2"
    _strip | grep -q "re-pin to a stable designer-vX.Y.Z release"
    ! git -C "$REPO" rev-parse -q --verify refs/tags/v1.0.1 >/dev/null || false
    [ "$(git -C "$REPO" rev-parse master)" = "$master_before" ]
    [ "$(cat "$REPO/VERSION")" = 1.0.0 ]
}

@test "release gate: a be pin only in the working tree (uncommitted) also refuses" {
    _release_repo 0.55.0
    printf 'version: "0.56.0-be.1"\n' > "$REPO/policy/designer-pin.yaml"
    _release tag-and-release
    [ "$status" -eq 1 ]
    _strip | grep -q "0.56.0-be.1 (worktree)"
}

@test "release gate: --dry-run reports the be pin and exits 0" {
    _release_repo 0.55.0-be.2
    _release tag-and-release --dry-run
    [ "$status" -eq 0 ]
    _strip | grep -q "Designer pin names a be cut: 0.55.0-be.2 (HEAD), 0.55.0-be.2 (worktree) (a real run would refuse"
    ! git -C "$REPO" rev-parse -q --verify refs/tags/v1.0.1 >/dev/null || false
}

@test "release gate (control): a stable pin passes the gate" {
    _release_repo 0.55.0
    _release tag-and-release --dry-run
    [ "$status" -eq 0 ]
    ! _strip | grep -q "Designer pin names a be cut" || false
    run bash -c "source '$LIBR'; release_designer_be_pin '$REPO'"
    [ "$status" -eq 1 ]
}

@test "release gate: FW_DESIGNER_PIN_FILE cannot point the gate at another pin" {
    _release_repo 0.55.0-be.2
    printf 'version: "0.55.0"\n' > "$T/stable-pin.yaml"
    run env FW_DESIGNER_PIN_FILE="$T/stable-pin.yaml" PATH="$STUB:$PATH" PROJECT_ROOT="$REPO" \
        bash -c "source '$LIBR'; release_main tag-and-release" </dev/null 2>&1
    [ "$status" -eq 1 ]
    _strip | grep -q "pins Workflow Designer 0.55.0-be.2"
}

@test "be-tag is not affected by a be-cut designer pin" {
    _release_repo 0.55.0-be.2
    _release be-tag --dry-run
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    ! _strip | grep -q "Designer pin\|pins Workflow Designer" || false
}
