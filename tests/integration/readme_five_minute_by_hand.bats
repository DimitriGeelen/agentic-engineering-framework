#!/usr/bin/env bats
# T-2719 (arc-016) — the README's five-minute walkthrough, run as the BY-HAND
# persona: a person at a terminal with no AI agent attached.
#
# WHY A SEPARATE PERSONA. The framework's headline property is "nothing gets
# done without a task", and it is enforced by TWO different mechanisms with
# different reach:
#
#   Write/Edit/Bash gate  -> .claude/settings.json PreToolUse hook
#                            fires ONLY for an AI agent's tool calls
#   commit-msg gate       -> .git/hooks/commit-msg
#                            fires for ANYONE who runs git commit
#
# An agent-assisted walkthrough exercises both and passes. A person exercises
# only the second. So a README step that says "try to edit without a task — the
# gate refuses" is TRUE when an agent reads it and FALSE when a human does, and
# the agent-assisted test cannot see the difference. Measured 2026-08-05 against
# published bytes: `echo x > src.txt` returned RC=0 and created the file.
#
# That is the arc's whole thesis, so it gets its own scenario rather than an
# assertion bolted onto the agent path.
#
# COMMANDS ARE EXTRACTED FROM README.md, NOT RETYPED HERE. A copy of the steps
# would keep passing after the document drifts away from it — which is the same
# false-green shape the walkthrough itself had.
#
# NO NETWORK. Step 1 of the README is a curl|bash install; this suite builds the
# equivalent project state with the local `fw init` instead. Making the network
# a dependency of a routine test run turns every offline or rate-limited host
# into a red suite (the reason T-2814's bootstrap tests take FW_INSTALL_URL).
# The published-bytes path is covered separately by
# tests/unit/router_bootstraps_bare_init.bats.

bats_require_minimum_version 1.5.0

# This file loads no helper library, so `fail` was an undefined command (exit
# 127): a failing assertion still went red, but its message was lost.
declare -F fail >/dev/null || fail() { echo "$*" >&2; return 1; }

setup() {
    FW_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    README="$FW_ROOT/README.md"
    # No guard_project_root call here (T-2788): this file never assigns
    # PROJECT_ROOT, and builds every fixture path on $BATS_TEST_TMPDIR, which
    # bats guarantees. Calling the guard without `load ../test_helper` is the
    # exact 127 that T-2788 swept out of 7 other call sites.
    PROJ="$BATS_TEST_TMPDIR/my-project"
}

# The fenced bash block under the "See it work in five minutes" heading.
five_minute_block() {
    awk '/^## See it work in five minutes/{f=1} f&&/^```bash/{c=1;next} c&&/^```/{exit} c' "$README"
}

@test "the five-minute block is extractable and has the documented steps" {
    # Non-vacuity for every test below: if the heading or fence is renamed the
    # extractor returns empty, and an empty haystack silently satisfies every
    # "does not claim X" assertion in this file.
    run five_minute_block
    [ "$status" -eq 0 ]
    [ -n "$output" ]
    echo "$output" | grep -q 'install.sh'
    echo "$output" | grep -q 'fw work-on'
    echo "$output" | grep -q 'fw audit'
}

# The apt line the block's step 0 tells a Debian/Ubuntu reader to run.
# tests/demo/arc016_capture.sh reads the same line for its README-only pass.
readme_prereq_apt_line() {
    five_minute_block | sed -n 's/^#[[:space:]]*\(sudo apt-get install -y .*\)$/\1/p' | head -1
}

@test "T-5533: the block names the installer's required and Watchtower packages; PyYAML is not called optional" {
    run readme_prereq_apt_line
    [ "$status" -eq 0 ]
    [ -n "$output" ] || fail "five-minute block has no '# sudo apt-get install -y ...' prerequisites line"
    local line="$output" entry apt
    # Every apt name install.sh checks: the required PyYAML module and the
    # Watchtower stack that step 4 (fw serve) needs. Read from install.sh so a
    # new module there turns this red until the README names it.
    local -a apts
    mapfile -t apts < <(grep -oE '"[a-z_0-9]+\|[a-z0-9-]+\|python3-[a-z0-9-]+"' "$FW_ROOT/install.sh" |
        tr -d '"' | cut -d'|' -f3 | sort -u)
    [ "${#apts[@]}" -ge 4 ] || fail "could not read module list from install.sh (got ${#apts[@]})"
    for apt in "${apts[@]}" curl git python3; do
        [[ " $line " == *" $apt "* ]] || fail "prerequisites line lacks $apt: $line"
    done
    ! grep -qiE 'PyYAML (is )?optional' "$README" || fail "README still calls PyYAML optional"
}

@test "no step promises the by-hand reader a gate that cannot fire for them" {
    # The PreToolUse gate refuses an EDIT. A person's editor and shell are not
    # routed through it. A step that tells them to try editing and expect a
    # refusal documents an outcome they will never see.
    run five_minute_block
    [ "$status" -eq 0 ]

    # Find any step that pairs "edit"/"write" with a refusal claim.
    local bad
    bad=$(echo "$output" | grep -inE '^#.*(edit|write).*(gate refuses|refuses|BLOCKED)' || true)
    if [ -n "$bad" ]; then
        {
            echo "A five-minute step promises an edit-time refusal:"
            echo "    $bad"
            echo ""
            echo "The edit-time gate is a Claude Code PreToolUse hook. A person"
            echo "following this walkthrough at a terminal is not routed through"
            echo "it, so the step reads as a lie to the persona it is written for."
            echo "Use the commit-msg gate instead — it is git-level and fires for"
            echo "everyone — or name the persona the claim applies to."
        } >&2
        return 1
    fi
}

@test "the by-hand persona: a plain shell edit is NOT refused" {
    # Pins reality rather than the wish. If this ever starts failing, the
    # framework has grown a gate that reaches a human's shell, and the README
    # may then legitimately claim an edit-time refusal — at which point the
    # previous test's rule should be revisited, not silenced.
    mkdir -p "$PROJ"   # fw init requires the target to exist (OBS-171)
    "$FW_ROOT/bin/fw" init "$PROJ" >/dev/null 2>&1
    # No `|| skip` here: a skip renders as ok in TAP, so an environment problem
    # would read identically to a passing assertion. If init cannot run, this
    # file must go RED and say so.
    [ -d "$PROJ/.tasks" ] || fail "fw init did not produce a project at $PROJ"
    run bash -c "cd '$PROJ' && echo 'some change' > src.txt"
    [ "$status" -eq 0 ]
    [ -f "$PROJ/src.txt" ]
}

@test "the by-hand persona: the commit gate DOES refuse, and names a live remedy" {
    mkdir -p "$PROJ"   # fw init requires the target to exist (OBS-171)
    "$FW_ROOT/bin/fw" init "$PROJ" >/dev/null 2>&1
    # No `|| skip` here: a skip renders as ok in TAP, so an environment problem
    # would read identically to a passing assertion. If init cannot run, this
    # file must go RED and say so.
    [ -d "$PROJ/.tasks" ] || fail "fw init did not produce a project at $PROJ"
    cd "$PROJ" || return 1
    git init -q . 2>/dev/null || true
    git config user.email t@example.com
    git config user.name "Test Operator"
    cp "$FW_ROOT/.git/hooks/commit-msg" .git/hooks/commit-msg 2>/dev/null || \
        skip "no commit-msg hook available to install"
    chmod +x .git/hooks/commit-msg

    echo change > f.txt
    git add -A >/dev/null 2>&1
    run git commit -m "no task reference here"
    [ "$status" -eq 1 ]
    [[ "$output" == *"No task reference found"* ]]

    # T-2816: the remedy must resolve HERE, not in the framework repo.
    [[ "$output" != *"./agents/task-create/create-task.sh"* ]] || \
        fail "refusal names a framework-repo-only path: $output"
}

# ─────────────────────────────────────────────────────────────────────────────
# T-5520 (arc-016 SC-2, SC-3): EXECUTE the five-minute block, not just read it.
#
# The tests above check the block's text and run commands written here. This
# scenario runs the commands extracted from README.md itself, one by one, as a
# person with no agent: `env -i`, a temp HOME, no CLAUDECODE, no inherited
# PROJECT_ROOT / FRAMEWORK_ROOT. Every extracted step must match a known step
# kind with an asserted outcome, so a new, removed or altered step goes red
# and is named.
#
# SUBSTITUTIONS (the only places the README's bytes are not run as written):
#   1. Step 1 `curl -fsSL <github>/install.sh | bash -s --` becomes
#      `cat $FW_ROOT/install.sh | bash -s -- --local $FW_ROOT --branch <current>`.
#      No network (see header); install.sh's own --local flag, same script.
#      It clones the COMMITTED branch, so uncommitted edits are not exercised.
#   2. (Removed by T-5535.) PATH starts as "/usr/local/bin:/usr/bin:/bin",
#      WITHOUT ~/.local/bin, like a shell opened before the installer created
#      it; the README's own `export PATH=...` step must put fw on PATH. PATH
#      is carried from step to step, as one terminal would.
#   3. (Removed by T-5534.) The sandbox HOME has NO .gitconfig: a fresh
#      reader has no git identity, and step 2's own `git config` lines must
#      supply one, or the commit dies with git's identity error before the
#      task gate runs.
#   4. The working directory is a temp dir; `my-project` is created inside it.
#   5. Teardown stops the Watchtower `fw serve` started (README leaves it up).
# ─────────────────────────────────────────────────────────────────────────────

# Print the block's commands one per line: continuations joined, comment
# lines and trailing `# ...` comments dropped, blank lines dropped.
readme_steps() {
    local readme="$1"
    awk '/^## See it work in five minutes/{f=1} f&&/^```bash/{c=1;next} c&&/^```/{exit} c' "$readme" |
    awk '
        /^[[:space:]]*#/ { next }
        { sub(/[[:space:]]+#[[:space:]].*$/, "") }
        /\\[[:space:]]*$/ { sub(/\\[[:space:]]*$/, ""); buf = buf $0; next }
        { line = buf $0; buf = ""; gsub(/^[[:space:]]+|[[:space:]]+$/, "", line); gsub(/[[:space:]]+/, " ", line); if (line != "") print line }
    '
}

# Run one step in the scrubbed environment from directory $1.
# Writes combined output to $SANDBOX/step.out, the final cwd to
# $SANDBOX/step.cwd and the final PATH to $SANDBOX/step.path; returns the
# step's exit status. PATH comes from $SANDBOX/step.path when a previous step
# left one (T-5535: an `export PATH=` step must reach the next step).
_by_hand_exec() {
    local cwd="$1" cmd="$2" path="/usr/local/bin:/usr/bin:/bin"
    [ -s "$SANDBOX/step.path" ] && path=$(cat "$SANDBOX/step.path")
    rm -f "$SANDBOX/step.cwd"
    env -i HOME="$SANDBOX/home" USER=reader LOGNAME=reader LANG=C.UTF-8 TERM=dumb \
        PATH="$path" \
        GIT_CONFIG_NOSYSTEM=1 bash -c 'cd "$1" || exit 99; eval "$2"; rc=$?; pwd > "$3"; printf %s "$PATH" > "$4"; exit $rc' \
        _ "$cwd" "$cmd" "$SANDBOX/step.cwd" "$SANDBOX/step.path" > "$SANDBOX/step.out" 2>&1 < /dev/null
}

_step_fail() {
    echo "STEP $1 FAILED: $2" >&2
    echo "  reason: $3" >&2
    tail -15 "$SANDBOX/step.out" 2>/dev/null | sed 's/^/  | /' >&2
    return 1
}

# The scenario. $1 = path of the README to follow (the real one, or a mutated
# copy). Exits non-zero naming the first step whose outcome is wrong.
run_readme_scenario() {
    local readme="$1" branch
    SANDBOX="$BATS_TEST_TMPDIR/by-hand"
    mkdir -p "$SANDBOX/home" "$SANDBOX/work"
    rm -f "$SANDBOX/step.path"
    branch=$(git -C "$FW_ROOT" symbolic-ref --short HEAD 2>/dev/null) ||
        { echo "framework checkout is on a detached HEAD; install.sh --branch needs a branch" >&2; return 1; }

    local -a steps
    mapfile -t steps < <(readme_steps "$readme")
    [ "${#steps[@]}" -gt 0 ] || { echo "no steps extracted from $readme" >&2; return 1; }

    local cwd="$SANDBOX/work" n=0 cmd run rc seen="" url
    for cmd in "${steps[@]}"; do
        n=$((n + 1))
        run="$cmd"
        case "$cmd" in
            "curl -fsSL https://raw.githubusercontent.com/"*"/install.sh | bash -s -- "*)
                run="cat '$FW_ROOT/install.sh' | bash -s -- --local '$FW_ROOT' --branch '$branch' ${cmd#*bash -s -- }"
                ;;
        esac
        rc=0; _by_hand_exec "$cwd" "$run" || rc=$?
        [ -s "$SANDBOX/step.cwd" ] && cwd=$(cat "$SANDBOX/step.cwd")
        echo "step $n rc=$rc: $cmd"
        case "$cmd" in
            *"/install.sh | bash -s -- my-project"*)
                [ "$rc" -eq 0 ] || { _step_fail "$n" "$cmd" "installer exited $rc"; return 1; }
                [ -d "$cwd/my-project/.tasks" ] || { _step_fail "$n" "$cmd" "no project at my-project/.tasks"; return 1; }
                [ -x "$SANDBOX/home/.local/bin/fw" ] || { _step_fail "$n" "$cmd" "fw not installed on PATH"; return 1; }
                # T-5535: this shell has no ~/.local/bin on PATH, so the closing
                # banner must show the export line before telling us to run fw.
                sed -n '/Installation complete/,$p' "$SANDBOX/step.out" | grep -qF 'export PATH="$HOME/.local/bin:$PATH"' ||
                    { _step_fail "$n" "$cmd" "closing banner does not print the export PATH line"; return 1; }
                seen+="install " ;;
            'export PATH="$HOME/.local/bin:$PATH"')
                [ "$rc" -eq 0 ] && [ "$(PATH=$(cat "$SANDBOX/step.path") command -v fw)" = "$SANDBOX/home/.local/bin/fw" ] ||
                    { _step_fail "$n" "$cmd" "fw is not on PATH after it"; return 1; }
                seen+="path " ;;
            "cd my-project")
                [ "$rc" -eq 0 ] && [ "$cwd" = "$SANDBOX/work/my-project" ] ||
                    { _step_fail "$n" "$cmd" "cwd is $cwd"; return 1; }
                seen+="cd " ;;
            "git config user."*)
                # T-5534: sets an identity only when git has none.
                [ "$rc" -eq 0 ] || { _step_fail "$n" "$cmd" "exited $rc"; return 1; }
                seen+="identity " ;;
            *"git commit -m"*)
                [ "$rc" -ne 0 ] || { _step_fail "$n" "$cmd" "commit without a task was ACCEPTED"; return 1; }
                grep -q "No task reference found" "$SANDBOX/step.out" ||
                    { _step_fail "$n" "$cmd" "refused, but not by the task gate"; return 1; }
                seen+="commit-refused " ;;
            "fw work-on "*)
                # T-5535: the bare `fw` must be the one the installer put in
                # ~/.local/bin. A host may carry an unrelated `fw` in /usr/bin
                # (this one does), so "it ran" alone would not prove PATH.
                local resolved; resolved=$(PATH=$(cat "$SANDBOX/step.path" 2>/dev/null) command -v fw || echo none)
                [ "$resolved" = "$SANDBOX/home/.local/bin/fw" ] ||
                    { _step_fail "$n" "$cmd" "bare fw resolves to $resolved, not the installed $SANDBOX/home/.local/bin/fw"; return 1; }
                [ "$rc" -eq 0 ] || { _step_fail "$n" "$cmd" "exited $rc"; return 1; }
                grep -lq "Add authentication" "$cwd"/.tasks/active/T-*.md 2>/dev/null ||
                    { _step_fail "$n" "$cmd" "no active task named 'Add authentication'"; return 1; }
                seen+="work-on " ;;
            "fw audit")
                # 0 = pass, 1 = warnings; 2 = failures on a project one minute old.
                [ "$rc" -le 1 ] || { _step_fail "$n" "$cmd" "audit exited $rc (failures)"; return 1; }
                seen+="audit " ;;
            "fw serve")
                [ "$rc" -eq 0 ] || { _step_fail "$n" "$cmd" "exited $rc"; return 1; }
                seen+="serve " ;;
            "fw watchtower url")
                [ "$rc" -eq 0 ] || { _step_fail "$n" "$cmd" "exited $rc"; return 1; }
                url=$(grep -Eo 'https?://[^[:space:]]+' "$SANDBOX/step.out" | head -1)
                [ -n "$url" ] || { _step_fail "$n" "$cmd" "printed no URL"; return 1; }
                # Prove the URL is THIS project's server, not another project's
                # Watchtower on the same port (CLAUDE.md §Watchtower Port: the
                # 371-line false green). The url file and pid come from the
                # sandbox project; the pid must be alive and own the port.
                [ "$(cat "$cwd/.context/working/watchtower.url" 2>/dev/null)" = "$url" ] ||
                    { _step_fail "$n" "$cmd" "URL $url is not the one fw serve recorded for this project"; return 1; }
                local wpid port; wpid=$(cat "$cwd/.context/working/watchtower.pid" 2>/dev/null)
                port=${url##*:}; port=${port%%/*}
                [ -n "$wpid" ] && kill -0 "$wpid" 2>/dev/null ||
                    { _step_fail "$n" "$cmd" "the Watchtower fw serve started is not running"; return 1; }
                if command -v ss >/dev/null; then
                    ss -Htlnp "sport = :$port" 2>/dev/null | grep -q "pid=$wpid," ||
                        { _step_fail "$n" "$cmd" "port $port is not held by this project's Watchtower (pid $wpid)"; return 1; }
                fi
                curl -sf -o /dev/null --max-time 10 "$url" ||
                    { _step_fail "$n" "$cmd" "URL $url does not answer"; return 1; }
                seen+="url " ;;
            *)
                _step_fail "$n" "$cmd" "unknown step: no expected outcome is defined for it; add one here"
                return 1 ;;
        esac
    done
    [ "$seen" = "install path cd identity identity commit-refused work-on audit serve url " ] || {
        echo "steps missing or out of order: got [$seen]" >&2; return 1; }
}

_stop_sandbox_watchtower() {
    [ -d "${SANDBOX:-/nonexistent}/work/my-project" ] || return 0
    _by_hand_exec "$SANDBOX/work/my-project" "fw watchtower stop" || true
}

@test "SC-2: the README's five-minute steps, executed by hand, each do what they say" {
    SANDBOX="$BATS_TEST_TMPDIR/by-hand"
    run run_readme_scenario "$README"
    _stop_sandbox_watchtower
    echo "$output"
    [ "$status" -eq 0 ]
}

# SC-3: the scenario above must go RED when the documented path regresses.
# Each mutation edits a COPY of README.md (never the real one), checks the
# mutation actually landed in the extracted steps, then runs the same
# scenario and asserts it fails naming the broken step.
_mutated_readme() {
    local sed_expr="$1" copy="$BATS_TEST_TMPDIR/README.mutated.md"
    sed "$sed_expr" "$README" > "$copy"
    cmp -s "$README" "$copy" && fail "mutation '$sed_expr' changed nothing in the README copy"
    [ "$(readme_steps "$README")" != "$(readme_steps "$copy")" ] ||
        fail "mutation '$sed_expr' did not change the extracted steps"
    echo "$copy"
}

@test "SC-3 mutation: a REMOVED step (cd my-project) turns the scenario red, naming the step" {
    SANDBOX="$BATS_TEST_TMPDIR/by-hand"
    local copy; copy=$(_mutated_readme '/^## See it work in five minutes/,/^```$/{/^cd my-project$/d}')
    run run_readme_scenario "$copy"
    _stop_sandbox_watchtower
    echo "$output"
    [ "$status" -ne 0 ]
    # Without the cd, the next step (the T-5534 identity line) runs outside
    # any repository and fails: that is the step that must be named.
    [[ "$output" =~ STEP\ [0-9]+\ FAILED:\ git\ config\ user\.name ]]
}

@test "SC-3 mutation: a WRONG command (fw work-on misspelt) turns the scenario red, naming the step" {
    SANDBOX="$BATS_TEST_TMPDIR/by-hand"
    local copy; copy=$(_mutated_readme '/^## See it work in five minutes/,/^```$/{s/^fw work-on "Add/fw work-onn "Add/}')
    run run_readme_scenario "$copy"
    _stop_sandbox_watchtower
    echo "$output"
    [ "$status" -ne 0 ]
    [[ "$output" =~ STEP\ [0-9]+\ FAILED:\ fw\ work-onn\ \"Add\ authentication\"\ --type\ build ]]
}

@test "T-5534: the README's identity lines set one only when git has none" {
    local -a lines
    mapfile -t lines < <(readme_steps "$README" | grep '^git config user\.')
    [ "${#lines[@]}" -eq 2 ] || fail "expected 2 'git config user.*' steps, got ${#lines[@]}"
    local repo="$BATS_TEST_TMPDIR/ident" home="$BATS_TEST_TMPDIR/ident-home" l
    mkdir -p "$repo" "$home"; git -C "$repo" init -q
    # No identity anywhere: the lines must supply one.
    for l in "${lines[@]}"; do
        env -i HOME="$home" PATH=/usr/bin:/bin GIT_CONFIG_NOSYSTEM=1 bash -c "cd '$repo' && $l" ||
            fail "step failed with no identity: $l"
    done
    [ -n "$(git -C "$repo" config --local user.name)" ] || fail "no user.name was set"
    [ -n "$(git -C "$repo" config --local user.email)" ] || fail "no user.email was set"
    # An existing (global) identity is left alone: nothing written locally.
    local repo2="$BATS_TEST_TMPDIR/ident2"; mkdir -p "$repo2"; git -C "$repo2" init -q
    printf '[user]\n\tname = Kept\n\temail = kept@example.com\n' > "$home/.gitconfig"
    for l in "${lines[@]}"; do
        env -i HOME="$home" PATH=/usr/bin:/bin GIT_CONFIG_NOSYSTEM=1 bash -c "cd '$repo2' && $l" ||
            fail "step failed with an identity present: $l"
    done
    [ -z "$(git -C "$repo2" config --local user.name)" ] || fail "existing identity was overridden locally"
    [ "$(env -i HOME="$home" PATH=/usr/bin:/bin git -C "$repo2" config user.email)" = kept@example.com ]
}

@test "SC-3 mutation (T-5535): without the export PATH step, the first bare fw fails, named" {
    SANDBOX="$BATS_TEST_TMPDIR/by-hand"
    local copy; copy=$(_mutated_readme '/^## See it work in five minutes/,/^```$/{/^export PATH=/d}')
    run run_readme_scenario "$copy"
    _stop_sandbox_watchtower
    echo "$output"
    [ "$status" -ne 0 ]
    [[ "$output" =~ STEP\ [0-9]+\ FAILED:\ fw\ work-on ]]
}

@test "T-5536: README promises no fixed audit check count a fresh project will not show" {
    # A fresh project runs about half the framework repo's checks (T-5521 saw
    # 128 against a promised 260+), and any fixed number drifts as checks are
    # added. Describe what the audit covers instead.
    local hits
    hits=$(grep -nE '[0-9]{2,}\+? *(audit )?checks|\([0-9]{2,}\+|(check|audit).*[0-9]+ sections' "$README" |
        grep -v 'audit emit-points' || true)
    [ -z "$hits" ] || fail "README claims an audit check count: $hits"
    # Control: the pattern does catch the old wording.
    grep -qE '[0-9]{2,}\+? *(audit )?checks' <<<'fw audit                  # 260+ checks across 26 sections'
}
