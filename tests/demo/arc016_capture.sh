#!/usr/bin/env bash
# tests/demo/arc016_capture.sh — T-5521, arc-016 (readme-first-run) SC-5.
#
# Runs the README's "See it work in five minutes" block by hand, step by step,
# the way a reader with no agent and no framework knowledge would, inside a
# fresh stock container, and regenerates docs/reports/arc-016-demo-evidence.md.
#
# Environment: debian:trixie-slim (stock image), a plain non-root user `reader`
# with an empty HOME and no git identity, no CLAUDECODE, no agent. Pass 1
# installs exactly the packages the five-minute block's step 0 names (its
# `sudo apt-get install -y ...` line, read from README.md at HEAD), plus
# ca-certificates.
#
# ONE deliberate deviation from the README text: step 1 fetches install.sh and
# the framework from a file:// clone of THIS repo at HEAD instead of from
# GitHub master, so the run tests the commit being captured (master lags
# bleeding-edge between releases). Everything after the fetch is the
# installer's own code path. Set AEF_DEMO_SOURCE=github to run the README's
# step 1 verbatim against GitHub master instead.
#
# Re-runnable: everything lives in a temp dir and a --rm container.
# Usage: bash tests/demo/arc016_capture.sh [output.md]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT_MD="${1:-$ROOT/docs/reports/arc-016-demo-evidence.md}"
IMAGE="${AEF_DEMO_IMAGE:-debian:trixie-slim}"
SOURCE="${AEF_DEMO_SOURCE:-head}"
ENGINE="$(command -v docker || command -v podman || true)"
[[ -n "$ENGINE" ]] || { echo "arc016_capture: needs docker or podman" >&2; exit 2; }

BRANCH="$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
SHORT="$(git -C "$ROOT" rev-parse --short HEAD)"
TMP="$(mktemp -d /tmp/arc016-demo.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/out" "$TMP/work"

# Committed HEAD only — the working tree's uncommitted edits never reach the run.
git clone --quiet --no-local --branch "$BRANCH" --single-branch "$ROOT" "$TMP/src"
git -C "$TMP/src" reset --quiet --hard "$COMMIT"

# README step 0: the apt packages the five-minute block tells a Debian reader to install.
README_PKGS="$(awk '/^## See it work in five minutes/{f=1} f&&/^```bash/{c=1;next} c&&/^```/{exit} c' "$TMP/src/README.md" |
    sed -n 's/^#[[:space:]]*sudo apt-get install -y //p' | head -1)"
[[ -n "$README_PKGS" ]] || { echo "arc016_capture: no '# sudo apt-get install -y' line in the README's five-minute block" >&2; exit 2; }

# README step 1, as written, and the file:// form used for a HEAD run.
README_STEP1='curl -fsSL https://raw.githubusercontent.com/DimitriGeelen/agentic-engineering-framework/master/install.sh | bash -s -- my-project --provider claude'
if [[ "$SOURCE" == github ]]; then
    STEP1="$README_STEP1"
else
    STEP1="cat /srv/aef/install.sh | REPO_URL=file:///srv/aef BRANCH=$BRANCH bash -s -- my-project --provider claude"
fi

# ---- the reader's session: one shell, steps in README order -----------------
cat > "$TMP/work/steps.sh" <<STEPS
#!/usr/bin/env bash
# Runs as the reader. Each step is eval'd in THIS shell, so cd persists.
cd "\$HOME"
run() {  # run <id> <command>
    local id="\$1" cmd="\$2" rc
    printf '%s\n' "\$cmd" > "/out/\$id.cmd"
    set +e
    eval "\$cmd" > "/out/\$id.out" 2>&1 < /dev/null
    rc=\$?
    echo "\$rc" > "/out/\$id.rc"
    pwd > "/out/\$id.pwd"
}
run 1  '$STEP1'
# Pass 4 only: the fixes the installer printed at the end of step 1.
READER_FIXES="\$(cat /tmp/reader-fixes 2>/dev/null)"
[ -n "\$READER_FIXES" ] && run 1f "\$READER_FIXES"
# README step 1's PATH line (T-5535) and step 2's identity lines (T-5534).
run 1p 'export PATH="\$HOME/.local/bin:\$PATH"'
command -v fw > /out/1p.which 2>&1
run 2a 'cd my-project'
run 2i 'git config user.name >/dev/null || git config user.name "Your Name"; git config user.email >/dev/null || git config user.email "you@example.com"'
run 2b 'echo "hello" > hello.txt && git add -A && git commit -m "no task yet"'
run 3  'fw work-on "Add authentication" --type build'
run 4a 'fw audit'
# fw serve: if it stayed in the foreground, a reader would leave it running and
# use a second terminal; so it is backgrounded and given 30 s to start or return.
printf '%s\n' 'fw serve' > /out/4b.cmd
fw serve > /out/4b.out 2>&1 < /dev/null &
spid=\$!
for i in \$(seq 1 30); do kill -0 "\$spid" 2>/dev/null || break; sleep 1; done
if kill -0 "\$spid" 2>/dev/null; then echo running > /out/4b.rc; else wait "\$spid"; echo \$? > /out/4b.rc; fi
echo "\$spid" > /out/4b.pid
run 4c 'fw watchtower url'
# Check, not a README step: does the printed URL answer?
url=\$(grep -oE 'https?://[^ ]+' /out/4c.out | tail -1)
printf 'curl -s -o /dev/null -w "%%{http_code}" %s\n' "\$url" > /out/chk.cmd
if [ -n "\$url" ]; then curl -s -o /dev/null -w '%{http_code}' --max-time 10 "\$url" > /out/chk.out 2>&1; echo \$? > /out/chk.rc
else echo "no URL printed by step 4c" > /out/chk.out; echo n/a > /out/chk.rc; fi
pwd > /out/chk.pwd
# What a reader would see on disk afterwards.
{ echo "which fw: \$(command -v fw || echo 'not on PATH')"
  echo "tasks: \$(ls .tasks/active 2>/dev/null | tr '\n' ' ')"
  echo "focus: \$(grep -E '^current_task' .context/working/focus.yaml 2>/dev/null)"
  echo "git log:"; git log --oneline 2>&1 | head -5; } > /out/state.out
fw watchtower stop > /dev/null 2>&1 || kill "\$(cat /out/4b.pid)" 2>/dev/null || true
STEPS

cat > "$TMP/work/setup.sh" <<'SETUP'
#!/usr/bin/env bash
# Runs as root BEFORE the reader starts: the README's step-0 packages
# (README_PKGS) plus ca-certificates. Nothing else.
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates $README_PKGS > /dev/null
# Packages the reader installed because an earlier pass told them to (empty on pass 1).
[ -n "$EXTRA_PKGS" ] && apt-get install -y -qq --no-install-recommends $EXTRA_PKGS > /dev/null
useradd -m -s /bin/bash reader
cp -a /src /srv/aef && chown -R reader:reader /srv/aef /out
{ echo "image: $(. /etc/os-release; echo "$PRETTY_NAME")"
  echo "bash: $BASH_VERSION"; git --version; python3 --version
  python3 -c 'import yaml' 2>/dev/null && echo "pyyaml: present" || echo "pyyaml: absent"
  python3 -c 'import flask' 2>/dev/null && echo "flask: present" || echo "flask: absent"
  command -v node >/dev/null && echo "node: present" || echo "node: absent"; } > /out/env.out
# A login shell, as a fresh terminal would be. No CLAUDECODE, no agent.
printf '%s' "$READER_FIXES" > /tmp/reader-fixes && chmod 644 /tmp/reader-fixes
su - reader -c 'env -u CLAUDECODE bash /work/steps.sh'
SETUP

declare -A PASS_FAILS PASS_ROWS
run_pass() {  # run_pass <n> "<extra apt packages>"
mkdir -p "$TMP/out-$1"
"$ENGINE" run --rm -e README_PKGS="$README_PKGS" -e EXTRA_PKGS="$2" -e READER_FIXES="${3:-}" -v "$TMP/src:/src:ro" -v "$TMP/out-$1:/out" -v "$TMP/work:/work:ro" \
    "$IMAGE" bash /work/setup.sh > "$TMP/container-$1.log" 2>&1 || {
    echo "arc016_capture: container run failed:" >&2; tail -20 "$TMP/container-$1.log" >&2; exit 1; }

# ---- judge each step against what the README promises -----------------------
O="$TMP/out-$1"
rc()  { cat "$O/$1.rc" 2>/dev/null || echo "n/a"; }
has() { grep -qiE "$2" "$O/$1.out" 2>/dev/null; }
verdict=(); fails=0
judge() {  # judge <id> <promise> <0|1>
    if [[ "$3" == 0 ]]; then verdict+=("$1|$2|yes"); else verdict+=("$1|$2|**no**"); fails=$((fails+1)); fi
}
ok=1; [[ "$(rc 1)" == 0 && -f "$O/1.pwd" ]] && has 1 'my-project' && ok=0
judge 1 "Fetches the framework into ./my-project and initialises it" $ok
if [[ -f "$O/1f.cmd" ]]; then ok=1; [[ "$(rc 1f)" == 0 ]] && ok=0
  judge 1f "NOT A README STEP: the git-identity and PATH fixes the installer printed" $ok; fi
ok=1; [[ "$(rc 1p)" == 0 ]] && grep -q '/.local/bin/fw$' "$O/1p.which" 2>/dev/null && ok=0
judge 1p "fw is on PATH in this shell" $ok
ok=1; [[ "$(rc 2a)" == 0 ]] && grep -q '/my-project$' "$O/2a.pwd" && ok=0
judge 2a "The project directory exists" $ok
ok=1; [[ "$(rc 2i)" == 0 ]] && ok=0
judge 2i "git has an identity for this repo" $ok
ok=1; [[ "$(rc 2b)" != 0 ]] && has 2b 'No task reference found in commit message' && ok=0
judge 2b 'Commit refused: "No task reference found in commit message"' $ok
ok=1; [[ "$(rc 3)" == 0 ]] && grep -q 'add-authentication' "$O/state.out" && ok=0
judge 3 "Creates a task and starts work on it" $ok
ok=1; [[ "$(rc 4a)" =~ ^[012]$ ]] && has 4a 'pass|warn|fail' && ok=0
judge 4a "Runs a compliance audit" $ok
ok=1; [[ "$(rc 4b)" == running ]] || { [[ "$(rc 4b)" == 0 ]] && has 4b 'watchtower is running'; } && ok=0
judge 4b "Starts the Watchtower dashboard" $ok
ok=1; [[ "$(rc 4c)" == 0 ]] && has 4c 'https?://' && [[ "$(cat "$O/chk.out" 2>/dev/null)" == 200 ]] && ok=0
judge 4c "Prints the URL to open (and the URL answers HTTP 200)" $ok

PASS_FAILS[$1]=$fails
PASS_ROWS[$1]="$(printf '%s\n' "${verdict[@]}")"
}

# Pass 1: README prerequisites only. Passes 2 and 3: the reader installs exactly
# what the installer printed on the previous pass ([x] required, then [!] Watchtower).
P2_PKGS="python3-yaml"
P3_PKGS="python3-yaml python3-flask python3-flask-socketio python3-markdown2"
run_pass 1 ""
# Passes 2-4 run only when pass 1 broke a promise: they show whether the
# installer's own printed fixes get the reader through (T-5533..T-5536 made
# pass 1 the target; a clean pass 1 needs no fallback).
PASSES=(1); HINT2=n/a; HINT3=n/a; HINT4=n/a
if [[ ${PASS_FAILS[1]} -ne 0 ]]; then
run_pass 2 "$P2_PKGS"
run_pass 3 "$P3_PKGS"
# Pass 4: also apply the two shell fixes the installer printed after step 1.
P4_FIXES="cd \$HOME/my-project && git config user.email 'you@example.com' && git config user.name 'Your Name' && cd \$HOME && export PATH=\"\$HOME/.local/bin:\$PATH\""
run_pass 4 "$P3_PKGS" "$P4_FIXES"
PASSES=(1 2 3 4)
printed() { local f="$1" pkg; shift; for pkg in "$@"; do grep -q -- "$pkg" "$f" || return 1; done; }
HINT2=no; printed "$TMP/out-1/1.out" $P2_PKGS && HINT2=yes
HINT3=no; printed "$TMP/out-2/1.out" ${P3_PKGS#"$P2_PKGS "} && HINT3=yes
HINT4=no; grep -q "git config user.email" "$TMP/out-3/1.out" && grep -q 'export PATH="\$HOME/.local/bin:\$PATH"' "$TMP/out-3/1.out" && HINT4=yes
fi
LAST="${PASSES[-1]}"
first_task_ok() { ! grep -E '^(1|1p|2a|2i|2b|3)\|' <<<"${PASS_ROWS[$1]}" | grep -q '\*\*no\*\*'; }

if [[ ${PASS_FAILS[1]} -eq 0 ]]; then
    VERDICT="the walkthrough reached a working first task with no block the reader could not clear, exactly as written"
elif first_task_ok 4 && [[ $HINT2 == yes && $HINT3 == yes && $HINT4 == yes ]]; then
    VERDICT="the walkthrough reached a working first task with no block the reader could not clear, but NOT as written: with only the README's prerequisites step 1 refuses (PyYAML), and after install step 2 hits git's identity error and steps 3-4 find no \`fw\` on PATH; the reader gets through only by applying the fixes the installer itself prints (passes 2-4)"
    [[ ${PASS_FAILS[4]} -ne 0 ]] && VERDICT="$VERDICT; even then ${PASS_FAILS[4]} step(s) still broke their promise"
else
    VERDICT="the walkthrough did NOT reach a working first task: it failed on the README's prerequisites and still failed after following the installer's printed fixes"
fi

# ---- write the artefact ------------------------------------------------------
fence() { echo '```'; sed -e 's/\x1b\[[0-9;]*m//g' "$1" 2>/dev/null | tail -n "${2:-40}"; echo '```'; }
table() {  # table <pass>
    local O="$TMP/out-$1" id promise kept cmd
    echo "| Step | Command (from README.md) | Exit | README promise | Kept? |"
    echo "|---|---|---|---|---|"
    while IFS='|' read -r id promise kept; do
        [[ -n "$id" ]] || continue
        cmd="$(head -1 "$O/$id.cmd" 2>/dev/null | sed 's/|/\\|/g')"
        echo "| $id | \`$cmd\` | $(cat "$O/$id.rc" 2>/dev/null) | $promise | $kept |"
    done <<< "${PASS_ROWS[$1]}"
}
mkdir -p "$(dirname "$OUT_MD")"
{
echo "# arc-016 demo evidence — README five-minute walkthrough, by hand, in a clean container"
echo
echo "_Generated by \`tests/demo/arc016_capture.sh\` (T-5521). Do not edit by hand; re-run the script._"
echo
echo "- **Arc:** arc-016 \`readme-first-run\` (close-out task T-5519)"
echo "- **Captured at:** $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "- **Commit:** \`$COMMIT\` ($SHORT, branch \`$BRANCH\`)"
echo "- **Source of the framework bytes:** $([[ $SOURCE == github ]] && echo 'GitHub master, README step 1 verbatim' || echo "file:// clone of this repo at $SHORT (committed HEAD only)")"
echo "- **Environment:** \`$IMAGE\` via $(basename "$ENGINE"), a fresh \`--rm\` container per pass. Walkthrough run by a plain non-root user \`reader\` in a login shell: empty HOME, no git identity, no \`CLAUDECODE\`, no agent."
if [[ $LAST == 1 ]]; then
echo "- **Installed before step 1:** \`ca-certificates $README_PKGS\` (the five-minute block's step 0), as root, standing in for the reader's \`sudo\`. Pass 1 kept every promise, so the fallback passes 2-4 (the installer's printed fixes) were not run."
else
echo "- **Installed before step 1:** pass 1 \`ca-certificates $README_PKGS\` (the five-minute block's step 0); pass 2 adds \`$P2_PKGS\` (printed by the installer on pass 1: $HINT2); pass 3 adds \`$P3_PKGS\` (printed by the installer on pass 2: $HINT3); pass 4 also runs the installer's printed git-identity and \`export PATH\` lines after step 1 (printed on pass 3: $HINT4). Installed as root, standing in for the reader's \`sudo\`."
fi
echo
echo "## Verdict"
echo
echo "**$VERDICT.**"
echo
echo "| Pass | What the reader installed first | Steps that broke their promise |"
echo "|---|---|---|"
echo "| 1 | the README's step-0 packages only | ${PASS_FAILS[1]} of 9 |"
if [[ $LAST != 1 ]]; then
echo "| 2 | + the installer's \`[x]\` fix | ${PASS_FAILS[2]} of 9 |"
echo "| 3 | + the installer's \`[!]\` Watchtower hint | ${PASS_FAILS[3]} of 9 |"
echo "| 4 | + the installer's printed git-identity and PATH lines, run after step 1 | ${PASS_FAILS[4]} of 10 (incl. the fix row) |"
fi
echo
echo "## What this environment does and does not prove"
echo
echo "- **Proves:** on a stock Debian 13 image, a reader typing the five-minute block's commands in order gets the outcomes in the tables below, with no framework checkout, no PATH set-up, no agent and no prior state; and which installs the README's prerequisites leave out."
echo "- **Does not prove:** the GitHub fetch path (step 1 here reads a local clone of the commit above, unless run with \`AEF_DEMO_SOURCE=github\`); macOS (bash 3.2, Homebrew); a desktop distro whose user already has PyYAML, Flask or Node; a browser rendering the dashboard (only that the URL answers); a reader without \`sudo\`; and a human reading the output — the script judges each step by its exit code and the text the README promises."
echo
echo "## Prerequisites as found (pass 1)"
echo
fence "$TMP/out-1/env.out"
for n in "${PASSES[@]}"; do
    echo
    echo "## Pass $n — steps"
    echo
    table "$n"
done
echo
echo "Step 1 as the README writes it: \`$README_STEP1\`."
echo "Step 4b: \`fw serve\` was started in the background and given 30 s; \`Exit\` is its exit code if it returned (it daemonises Watchtower and returns), or \`running\` if it stayed in the foreground."
echo
AUD="$(grep -E '^(Pass|Warn|Fail): [0-9]+$' "$TMP/out-$LAST/4a.out" 2>/dev/null | awk '{s+=$2} END{print s+0}')"
echo "Step 4a: on this fresh project the \`fw audit\` summary counted **$AUD** checks (Pass + Warn + Fail, last pass); the README gives no fixed count (T-5536)."
echo
echo "## Pass 1 — installer output"
echo
fence "$TMP/out-1/1.out" 60
echo
echo "## Pass $LAST — full output per step"
O="$TMP/out-$LAST"
for id in 1 1f 1p 2a 2i 2b 3 4a 4b 4c chk; do
    echo
    [[ -f "$O/$id.cmd" ]] || continue
    echo "### $id — \`$(head -1 "$O/$id.cmd" 2>/dev/null)\` (exit $(cat "$O/$id.rc" 2>/dev/null))"
    echo
    fence "$O/$id.out" 60
done
echo
echo "## State on disk afterwards (pass $LAST)"
echo
fence "$O/state.out"
echo
echo "## Defects filed"
echo
if [[ -f "$ROOT/tests/demo/arc016_defects.txt" ]]; then sed 's/^/- /' "$ROOT/tests/demo/arc016_defects.txt"; else echo "- none"; fi
} > "$OUT_MD"

echo "arc016_capture: wrote $OUT_MD — $VERDICT"
# Exit 0 once the artefact is written; AEF_DEMO_STRICT=1 also fails unless pass 1 is clean.
[[ "${AEF_DEMO_STRICT:-0}" != 1 || ${PASS_FAILS[1]} -eq 0 ]]
