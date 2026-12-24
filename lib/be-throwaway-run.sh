#!/usr/bin/env bash
# lib/be-throwaway-run.sh — the one credential-free throwaway run of a be-tag (T-5595).
#
# Operator ruling 2026-12-05 (T-5577 decision 2): a be-tag that carries a merged outside change
# to protected files is upgraded and tested once in a disposable environment with no credentials
# and no reach to anything that matters, before peers are asked to field-test it.
#
# Same container shape as tests/demo/arc016_capture.sh (fresh `--rm` container, a --no-local clone
# of THIS repo as the only source), tightened for code nobody has run yet:
#   --network none      nothing beyond the clone, which is mounted read-only
#   no -e, no env-file  the host environment never enters; HOME is an empty tmpfs directory
#   no credential mount only the clone (ro), the step script (ro) and an output directory
#   --cap-drop ALL, no-new-privileges, an unprivileged user
# Inside: fw init a fixture consumer, fw upgrade it from the tag, then the consumer-facing upgrade
# tests (tests/unit/upgrade_fresh_machine_simulation*.bats). The result is appended with
# `be_tag_gate.py record` to .context/releases/throwaway-runs.jsonl, bound to the tag's commit.
#
# The image must already hold git, python3 (+PyYAML) and bats: with --network none nothing can be
# installed during the run. `--build-image` builds it from the Dockerfile below — that build DOES
# fetch Debian packages, carries no credentials and runs none of the tag's code.
#
# Usage: be-throwaway-run.sh <tag> [--build-image]
# Env: FW_THROWAWAY_ENGINE (docker|podman path), FW_THROWAWAY_IMAGE (default aef-throwaway:latest),
#      PROJECT_ROOT. Exit: 0 pass (recorded), 1 fail (recorded), 2 could not run (nothing recorded).
set -uo pipefail

LIB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
declare -F _emit_user_command >/dev/null 2>&1 || source "$LIB/fw-command.sh" 2>/dev/null || true  # T-5304
ROOT="${PROJECT_ROOT:-$(pwd)}"
IMAGE="${FW_THROWAWAY_IMAGE:-aef-throwaway:latest}"
ENGINE="${FW_THROWAWAY_ENGINE:-$(command -v docker || command -v podman || true)}"

tag="" build=false
while [ $# -gt 0 ]; do
    case "$1" in
        --build-image) build=true ;;
        -h|--help) sed -n '2,25p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) echo "throwaway-run: unknown flag $1" >&2; exit 2 ;;
        *) tag="$1" ;;
    esac
    shift
done
[ -n "$ENGINE" ] || { echo "throwaway-run: needs docker or podman (or FW_THROWAWAY_ENGINE)" >&2; exit 2; }

if [ "$build" = true ]; then
    _ctx="$(mktemp -d /tmp/be-throwaway-image.XXXXXX)"
    cat > "$_ctx/Dockerfile" <<'DOCKERFILE'
FROM debian:trixie-slim
RUN apt-get update -qq \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      ca-certificates git python3 python3-yaml bats coreutils findutils grep sed gawk procps \
 && rm -rf /var/lib/apt/lists/*
DOCKERFILE
    "$ENGINE" build -t "$IMAGE" "$_ctx"; _brc=$?
    rm -rf "$_ctx"
    [ "$_brc" -eq 0 ] || exit 2
    [ -z "$tag" ] && exit 0
fi
[ -n "$tag" ] || { echo "Usage: fw release throwaway-run <tag> [--build-image]" >&2; exit 2; }
commit="$(git -C "$ROOT" rev-parse --verify -q "refs/tags/$tag^{commit}")" || {
    echo "throwaway-run: tag $tag does not exist here" >&2; exit 2; }
if ! "$ENGINE" image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "throwaway-run: image $IMAGE is not present. Build it once (fetches Debian packages, no credentials):" >&2
    echo "  $(_emit_user_command "release throwaway-run --build-image")" >&2
    exit 2
fi

TMP="$(mktemp -d /tmp/be-throwaway.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/out" "$TMP/work"
chmod 0777 "$TMP/out"
started="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# The tag's committed content only, full history (a shallow clone is refused by fw upgrade, T-4500).
git clone --quiet --no-local --no-checkout "$ROOT" "$TMP/src" || exit 2
git -C "$TMP/src" -c advice.detachedHead=false checkout --quiet "$commit" || exit 2
# T-5850: the clone's origin is this host's repo PATH, so it must not travel into the container.
# But `fw vendor` writes the .upstream sentinel from the source's origin (T-2232), and without one
# the consumer tests that check it fail for a reason that is the harness, not the tag (be.121,
# T-3831 #16). Point origin at the public URL instead, userinfo stripped: with --network none it
# can never be fetched, it only lets the vendored copy record where it came from.
_pub_url="$(git -C "$ROOT" remote get-url origin 2>/dev/null | sed -E 's#(://)[^/@]*@#\1#')"
case "$_pub_url" in
    https://*|http://*) git -C "$TMP/src" remote set-url origin "$_pub_url" ;;
    *) git -C "$TMP/src" remote remove origin ;;
esac
chmod -R a+rX "$TMP/src"

cat > "$TMP/work/steps.sh" <<'STEPS'
#!/usr/bin/env bash
# Runs inside the container as an unprivileged user, with no network and no credentials.
export HOME=/tmp/home PATH=/usr/local/bin:/usr/bin:/bin
unset CLAUDECODE
mkdir -p "$HOME"
git config --global user.email throwaway@aef.local
git config --global user.name throwaway
git config --global safe.directory '*'
step() {  # step <id> <command>
    local id="$1"; shift
    ( eval "$*" ) > "/out/$id.out" 2>&1 < /dev/null
    echo $? > "/out/$id.rc"
}
cp -a /src /tmp/aef
step env 'git --version; python3 --version; python3 -c "import yaml"; bats --version'
step init 'mkdir -p /tmp/consumer && git -C /tmp/consumer init -q && /tmp/aef/bin/fw init /tmp/consumer --no-first-run'
step upgrade 'cd /tmp/consumer && /tmp/aef/bin/fw upgrade /tmp/consumer'
step tests 'cd /tmp/aef && FRAMEWORK_ROOT=/tmp/aef bats --tap tests/unit/upgrade_fresh_machine_simulation.bats tests/unit/upgrade_fresh_machine_simulation_vendored.bats'
STEPS

# T-5850: /tmp holds a FULL-history clone (fw upgrade refuses shallow ones; .git alone was 1.4 GB
# on 2026-12-24), a vendored consumer and the test run. 2g overflowed on the first real run
# ("No space left on device" during fw init). tmpfs is RAM-backed and freed with the container;
# FW_THROWAWAY_TMPFS overrides. The size is the only thing that changed — isolation is not.
"$ENGINE" run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
    --user 65534:65534 --tmpfs "/tmp:rw,exec,size=${FW_THROWAWAY_TMPFS:-8g}" \
    -v "$TMP/src:/src:ro" -v "$TMP/work:/work:ro" -v "$TMP/out:/out" \
    "$IMAGE" bash /work/steps.sh > "$TMP/container.log" 2>&1
crc=$?

result=pass summary=""
for s in env init upgrade tests; do
    rc="$(cat "$TMP/out/$s.rc" 2>/dev/null || echo missing)"
    summary="$summary $s=$rc"
    [ "$rc" = 0 ] || result=fail
done
[ "$crc" = 0 ] || { result=fail; summary="$summary container=$crc"; }
ok="$(grep -c '^ok ' "$TMP/out/tests.out" 2>/dev/null || true)"
nok="$(grep -c '^not ok ' "$TMP/out/tests.out" 2>/dev/null || true)"
skip="$(grep -c '^ok .*# skip' "$TMP/out/tests.out" 2>/dev/null || true)"
summary="${summary# } bats: ${ok:-0} ok, ${nok:-0} not ok, ${skip:-0} skipped"
[ "${ok:-0}" -gt 0 ] && [ "${nok:-0}" -eq 0 ] || result=fail

# Keep the evidence where it is not committed: .context/runme/ is gitignored.
logdir="$ROOT/.context/runme/throwaway-$tag"
mkdir -p "$logdir" && cp -a "$TMP/out/." "$logdir/" && cp "$TMP/container.log" "$logdir/"
echo "throwaway-run $tag ($commit): $result —$summary"
[ "$result" = pass ] || { echo "  logs: $logdir"; tail -5 "$TMP/out/tests.out" 2>/dev/null; }
PROJECT_ROOT="$ROOT" python3 "$LIB/be_tag_gate.py" record "$tag" --result "$result" --engine "$(basename "$ENGINE")" \
    --image "$IMAGE" --tests "$summary" --log ".context/runme/throwaway-$tag" --started "$started"
