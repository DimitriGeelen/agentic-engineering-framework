#!/usr/bin/env bats
# T-5962: fw upgrade on a consumer scheduled before the cron registry existed wrote
# `jobs: []` plus two framework jobs, regenerated the crontab from it, and dropped the
# consumer's whole audit schedule, while audit reported "Cron registry in sync".
#   import            older crontab jobs land in the registry upgrade creates
#   restore-defaults  one command lists/adds the default audit jobs
#   WARN              doctor and audit say when no audit is scheduled
# Everything runs in temp dirs; FW_CRON_INSTALL_DIR keeps the host's cron.d out of it.
# The end-to-end upgrade of an old consumer is in t5962_upgrade_keeps_schedule.bats.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"; export TEST_TEMP_DIR
    export CONSUMER="$TEST_TEMP_DIR/My_Proj"
    export FW_CRON_INSTALL_DIR="$TEST_TEMP_DIR/cron.d"
    export FW_DOCTOR_SMOKE=0   # T-3933: no smoke probe inside unit tests
    mkdir -p "$CONSUMER/.context/cron" "$FW_CRON_INSTALL_DIR"
    git -C "$CONSUMER" init -q
    git -C "$CONSUMER" config user.email t@example.com
    git -C "$CONSUMER" config user.name t
    # without this fw ignores PROJECT_ROOT and falls back to the framework repo itself
    printf 'framework_root: %s\n' "$FRAMEWORK_ROOT" > "$CONSUMER/.framework.yaml"
    REG="$CONSUMER/.context/cron-registry.yaml"
    SRC="$CONSUMER/.context/cron/agentic-audit.crontab"
    source "$FRAMEWORK_ROOT/lib/cron-seed.sh"
}

teardown() { rm -rf "$TEST_TEMP_DIR"; }

DEFAULT_IDS="structural-30m traceability-hourly observations-6h oe-fast-30m oe-hourly oe-daily oe-weekly full-daily retention-daily"
# T-5985: docs-daily left the default set; crontabs written before still carry it
OLD_IDS="${DEFAULT_IDS% *} docs-daily retention-daily"

ids() { python3 -c "import sys,yaml; print(' '.join(j['id'] for j in yaml.safe_load(open(sys.argv[1]))['jobs']))" "$REG"; }
field() { python3 -c "import sys,yaml; print(next(j for j in yaml.safe_load(open(sys.argv[1]))['jobs'] if j['id']==sys.argv[2])[sys.argv[3]])" "$REG" "$1" "$2"; }
what() { python3 -c "import re,sys,yaml; print([re.findall(r'--section \S+|docs --all', j['command']) for j in yaml.safe_load(open(sys.argv[1]))['jobs']])" "$REG"; }
render() { python3 "$FRAMEWORK_ROOT/lib/cron_dry_run.py" "$CONSUMER" "$REG" "$CONSUMER/.agentic-framework/bin/fw"; }

@test "import: every job of the framework's pre-registry crontab gets its default id" {
    bash "$FRAMEWORK_ROOT/tests/fixtures/t5962-old-crontab.sh" "$CONSUMER" > "$SRC"
    [ "$(grep -c ' root ' "$SRC")" -eq 10 ]
    printf 'jobs: []\n' > "$REG"
    run cron_import_crontab "$REG" "$CONSUMER"
    [ "$status" -eq 0 ]
    [ "$(grep -c '^IMPORTED ' <<< "$output")" -eq 10 ]
    [ "$(ids)" = "$OLD_IDS" ]
    [ "$(field structural-30m schedule)" = "*/30 * * * *" ]
    [ "$(field structural-30m command)" = "fw audit --section structure,compliance,quality,discovery --cron 2>/dev/null" ]
    [ "$(field structural-30m name)" = "Task quality + structure integrity + discovery (every 30 min)" ]
}

@test "import: a registry-rendered crontab round-trips byte for byte (flock, paused, custom jobs)" {
    cat > "$REG" <<'Y'
jobs:
- id: structural-30m
  name: Structural
  schedule: 5,35 * * * *
  command: flock -n /var/lock/a-my_proj.lock -c 'fw audit --section structure --cron'
  status: active
- id: nightly
  name: Nightly backup
  schedule: '@daily'
  command: ./backup.sh "a b" 50\%
  status: active
- id: off
  name: Switched off
  schedule: 1 1 * * *
  command: fw docs --all
  status: paused
Y
    render > "$SRC"
    cp "$SRC" "$TEST_TEMP_DIR/before"
    printf 'jobs: []\n' > "$REG"
    run cron_import_crontab "$REG" "$CONSUMER"
    [ "$status" -eq 0 ]
    [ "$(ids)" = "structural-30m nightly-backup docs-daily" ]
    [ "$(field docs-daily status)" = "paused" ]
    render | diff "$TEST_TEMP_DIR/before" -
}

@test "import: the installed file is read too; same command is imported once; other projects' files are not" {
    printf '# A\n0 1 * * * root PROJECT_ROOT="%s" "/x/bin/fw" audit --cron\n' "$CONSUMER" > "$SRC"
    { printf '# A\n0 2 * * * root PROJECT_ROOT="%s" "/x/bin/fw" audit --cron\n' "$CONSUMER"
      printf '# Only installed\n0 3 * * * root PROJECT_ROOT="%s" "/x/bin/fw" costs\n' "$CONSUMER"
    } > "$FW_CRON_INSTALL_DIR/agentic-audit-my_proj"
    printf '# Foreign\n0 4 * * * root PROJECT_ROOT="%s-2" "/x/bin/fw" metrics\n' "$CONSUMER" \
        > "$FW_CRON_INSTALL_DIR/agentic-audit-my_proj-2"
    printf 'jobs: []\n' > "$REG"
    run cron_import_crontab "$REG" "$CONSUMER"
    [ "$status" -eq 0 ]
    [ "$(ids)" = "full-daily only-installed" ]
    [ "$(field full-daily schedule)" = "0 1 * * *" ]
}

@test "import: a line the renderer would change is kept paused and named, never run as root" {
    printf 'MAILTO=ops\n# As bob\n0 1 * * * bob /opt/x.sh\nnot a cron line\n' > "$SRC"
    printf 'jobs: []\n' > "$REG"
    run cron_import_crontab "$REG" "$CONSUMER"
    [ "$status" -eq 0 ]
    [ "$(field as-bob status)" = "paused" ]
    [[ "$output" == *"ran as user bob"* ]]
    [[ "$output" == *"MAILTO=ops"* ]]
    [[ "$output" == *"not a cron line"* ]]
}

@test "restore-defaults: dry-run lists every missing job and writes nothing" {
    printf 'jobs: []\n' > "$REG"
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults
    [ "$status" -eq 0 ]
    for id in $DEFAULT_IDS; do grep -qx "MISSING $id" <<< "$output" || { echo "no $id: $output"; false; }; done
    [ "$(cat "$REG")" = "jobs: []" ]
}

@test "restore-defaults --apply: adds only missing jobs, keeps existing ones byte for byte, then is a no-op" {
    cat > "$REG" <<'Y'
# operator comment
jobs:
- id: structural-30m
  name: mine
  schedule: '*/7 * * * *'
  command: fw audit --section structure
  status: paused
- id: my-hourly
  name: hand-restored under another id
  schedule: '9 * * * *'
  command: fw audit --section oe-hourly --cron
  status: active
Y
    cp "$REG" "$TEST_TEMP_DIR/before"
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults --apply
    [ "$status" -eq 0 ]
    grep -qx "PRESENT structural-30m" <<< "$output"
    grep -qx "COVERED oe-hourly by my-hourly" <<< "$output"
    [ "$(grep -c '^ADDED ' <<< "$output")" -eq 7 ]
    cmp -n "$(wc -c < "$TEST_TEMP_DIR/before")" "$REG" "$TEST_TEMP_DIR/before"
    [[ "$(field full-daily command)" == *"agentic-cron-full-daily-my_proj.lock -c 'fw audit --cron'"* ]]
    [ ! -e "$SRC" ]
    [ -z "$(ls "$FW_CRON_INSTALL_DIR")" ]
    cp "$REG" "$TEST_TEMP_DIR/after"
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults --apply
    [[ "$output" == *"Nothing to add"* ]]
    cmp "$REG" "$TEST_TEMP_DIR/after"
}

@test "restore-defaults: no registry or an unknown option is an error" {
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults
    [ "$status" -eq 1 ]
    printf 'jobs: []\n' > "$REG"
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults --aply
    [ "$status" -eq 2 ]
    [ "$(cat "$REG")" = "jobs: []" ]
}

@test "default set covers the same jobs as audit.sh's pre-registry template" {
    # Two texts, one set: the template still serves projects without a registry.
    bash "$FRAMEWORK_ROOT/tests/fixtures/t5962-old-crontab.sh" "$CONSUMER" current > "$SRC"
    printf 'jobs: []\n' > "$REG"
    cron_import_crontab "$REG" "$CONSUMER" >/dev/null
    want=$(what)
    printf 'jobs: []\n' > "$REG"
    cron_defaults_restore "$REG" "$CONSUMER" >/dev/null
    [ "$(ids)" = "$DEFAULT_IDS" ]
    [ "$want" = "$(what)" ]
}

@test "doctor and audit WARN on an in-sync registry with no audits, and stop after restore-defaults" {
    mkdir -p "$CONSUMER/.tasks/active" "$CONSUMER/.tasks/completed" "$CONSUMER/.context/working"
    printf 'jobs: []\n' > "$REG"
    cron_seed_ensure_jobs "$REG" "$CONSUMER" >/dev/null
    export PROJECT_ROOT="$CONSUMER"
    "$FRAMEWORK_ROOT/bin/fw" cron install >/dev/null
    msg="Cron registry schedules no framework audits"
    run "$FRAMEWORK_ROOT/bin/fw" doctor
    [[ "$output" == *"Cron registry in sync"* ]]
    [[ "$output" == *"$msg"* ]]
    [[ "$output" == *"structural-30m"* ]]
    run "$FRAMEWORK_ROOT/bin/fw" audit --section structure
    [[ "$output" == *"Cron registry in sync"* ]]
    [[ "$output" == *"$msg"* ]]

    "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults --apply >/dev/null
    "$FRAMEWORK_ROOT/bin/fw" cron install >/dev/null
    run "$FRAMEWORK_ROOT/bin/fw" doctor
    [[ "$output" == *"Cron registry in sync"* ]]
    [[ "$output" != *"$msg"* ]]
    run "$FRAMEWORK_ROOT/bin/fw" audit --section structure
    [[ "$output" == *"Cron registry in sync"* ]]
    [[ "$output" != *"$msg"* ]]
}

@test "the WARN counts an audit under any id, and says nothing it cannot read" {
    printf 'jobs:\n- id: x\n  schedule: 1 1 * * *\n  command: cd . && fw audit --section structure\n' > "$REG"
    run cron_defaults_any_audit "$REG" "$CONSUMER"
    [ "$status" -eq 0 ]; [ -z "$output" ]
    printf 'jobs:\n- id: docs-daily\n  schedule: 1 1 * * *\n  command: fw docs --all\n' > "$REG"
    run cron_defaults_any_audit "$REG" "$CONSUMER"
    [ "$output" = "$DEFAULT_IDS" ]
    printf 'jobs: [\n' > "$REG"
    run cron_defaults_any_audit "$REG" "$CONSUMER"
    [ "$status" -eq 1 ]; [ -z "$output" ]
}
