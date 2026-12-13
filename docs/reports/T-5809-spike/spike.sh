#!/bin/bash
# T-5809 spike: release fast tier on an "installed" copy (two deliberate local changes)
# vs a pristine copy. Read-only for the repo; everything under $W.
set -u
REPO=/opt/999-Agentic-Engineering-Framework
W=/tmp/claude-0/s/009008496869/scratchpad/t5809
rm -rf "$W/pristine" "$W/installed"
for t in pristine installed; do
    mkdir -p "$W/$t"
    cp -a "$REPO/.agentic-framework/." "$W/$t/"
    cp -a "$REPO/tests" "$W/$t/tests"
done
# Local change 1: decision ids lose their zero padding (context_decision.bats, fast tier)
sed -i 's/printf "${id_prefix}-%03d"/printf "${id_prefix}-%d"/' "$W/installed/agents/context/lib/decision.sh"
grep -q 'printf "${id_prefix}-%d"' "$W/installed/agents/context/lib/decision.sh" || { echo "change 1 not applied"; exit 1; }
# Local change 2: drop T-5784's outcome-row rule (test_resolver.py, fast tier)
python3 - "$W/installed/lib/resolver.py" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
a = "        if did and did in finished_ids:\n            continue  # an outcome row exists for this dispatch\n"
assert s.count(a) == 1
open(p, "w").write(s.replace(a, ""))
PY
find "$W" -name __pycache__ -type d -prune -exec rm -rf {} +

for t in pristine installed; do
    start=$(date +%s)
    ( cd "$W/$t" && FRAMEWORK_ROOT="$W/$t" PROJECT_ROOT="$W/$t" FW_UNIT_SUITE_DIR="$W/$t/tests/unit" \
        FW_UNIT_SUITE_TIER=fast timeout 3000 bash agents/audit/unit-suite.sh > "$W/$t.run.log" 2>&1 )
    echo "$t: exit $? in $(( $(date +%s) - start ))s, load $(cut -d' ' -f1 /proc/loadavg)"
done
