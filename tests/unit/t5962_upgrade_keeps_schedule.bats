#!/usr/bin/env bats
# T-5962: end to end, in the style of upgrade_fresh_machine_simulation.bats. A consumer
# with the framework's pre-registry crontab and no .context/cron-registry.yaml runs its
# own vendored `fw upgrade` in a scrubbed environment: every old job must still be in
# the regenerated crontab. Before the fix it held only the two framework-owned jobs.
# Never touches the host's cron: FW_CRON_INSTALL_DIR points into the temp dir.

load ../test_helper
load ../fresh_machine_helper

# <proj>: consumer with an old crontab (plus one job of its own) and no registry
make_old_consumer() {
    local proj="$1" bare="$TEST_TEMP_DIR/upstream.git"
    make_upstream_bare "$bare"
    overlay_upstream "$bare" bin/fw lib/upgrade.sh lib/cron-seed.sh lib/cron-registry.sh
    "$FRAMEWORK_ROOT/bin/fw" vendor --target "$proj" --source "$FRAMEWORK_ROOT" >/dev/null
    cat > "$proj/.framework.yaml" <<YAML
project_name: old-proj
version: $(tr -d '\n' < "$proj/.agentic-framework/VERSION")
provider: claude
upstream_repo: file://$bare
YAML
    mkdir -p "$proj/.context/cron" "$proj/.tasks/active" "$proj/.tasks/completed" "$TEST_TEMP_DIR/cron.d"
    bash "$FRAMEWORK_ROOT/tests/fixtures/t5962-old-crontab.sh" "$proj" > "$proj/.context/cron/agentic-audit.crontab"
    printf '\n# Project backup\n40 2 * * * root %s/backup.sh --all\n' "$proj" >> "$proj/.context/cron/agentic-audit.crontab"
}

upgrade() {   # <proj> [args]: vendored fw, scrubbed env, temp cron.d
    local proj="$1"
    (cd "$proj" && env -i PATH="/usr/local/bin:/usr/bin:/bin" HOME="$TEST_TEMP_DIR/home" \
        FW_CRON_INSTALL_DIR="$TEST_TEMP_DIR/cron.d" "$proj/.agentic-framework/bin/fw" upgrade "$@")
}

@test "T-5962: upgrade of a consumer with an old crontab and no registry keeps every old job" {
    local proj="$TEST_TEMP_DIR/old-proj" tab line sched what
    make_old_consumer "$proj"
    tab="$proj/.context/cron/agentic-audit.crontab"
    cp "$tab" "$TEST_TEMP_DIR/before"
    [ "$(grep -c ' root ' "$TEST_TEMP_DIR/before")" -eq 11 ]

    run upgrade "$proj" --dry-run
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    [ ! -e "$proj/.context/cron-registry.yaml" ]
    [ ! -e "$proj/.context/cron-registry.yaml.tmp-import" ]
    cmp "$tab" "$TEST_TEMP_DIR/before"

    run upgrade "$proj"
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    [ "$(grep -c 'IMPORTED.*cron job' <<< "$output")" -eq 11 ] || { echo "$output"; false; }
    [ ! -e "$proj/.context/cron-registry.yaml.tmp-import" ]

    # each old line: same schedule, same work, once
    while IFS= read -r line; do
        sched="${line%% root *}"
        what="${line#* root }"
        what="${what#PROJECT_ROOT=\"$proj\" }"
        what="${what% 2>/dev/null}"
        [ "$(grep -F -- "$sched root " "$tab" | grep -cF -- "$what")" -eq 1 ] \
            || { echo "lost: $line"; cat "$tab"; false; }
    done < <(grep ' root ' "$TEST_TEMP_DIR/before")
    # plus the two framework-owned jobs, and nothing else
    [ "$(grep -c ' root ' "$tab")" -eq 13 ]
    [ -z "$(ls "$TEST_TEMP_DIR/cron.d")" ]

    # a second upgrade changes nothing about the schedule
    cp "$tab" "$TEST_TEMP_DIR/after"
    run upgrade "$proj"
    cmp "$tab" "$TEST_TEMP_DIR/after"
}

@test "T-5962: an older schedule that cannot be read leaves no registry and the crontab untouched" {
    local proj="$TEST_TEMP_DIR/old-proj" tab
    make_old_consumer "$proj"
    tab="$proj/.context/cron/agentic-audit.crontab"
    cp "$tab" "$TEST_TEMP_DIR/before"
    mkdir "$proj/.context/cron/zz.crontab"   # open() fails on a directory
    run upgrade "$proj"
    [[ "$output" == *"Older cron schedule could not be imported"* ]] || { echo "$output"; false; }
    [ ! -e "$proj/.context/cron-registry.yaml" ]
    [ ! -e "$proj/.context/cron-registry.yaml.tmp-import" ]
    cmp "$tab" "$TEST_TEMP_DIR/before"
}
