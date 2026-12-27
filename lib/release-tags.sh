#!/bin/bash
# lib/release-tags.sh — the one place that resolves "the latest release tag" (T-4431)
#
# Bleeding-edge pre-releases are tagged vX.Y.Z-be.N (T-4023) so field projects
# can pin them. They are NOT releases: a -be tag cut on bleeding-edge becomes the
# nearest tag, and a bare `git describe --tags` reads it as the release version
# (1.8.14-be.1 — and 1.8.14-be.1-3-gSHA is not even semver). Every latest-release,
# tag-floor and next-version lookup therefore goes through release_tags_describe,
# which always passes --exclude "$RELEASE_PRERELEASE_TAG_EXCLUDE".
#
# Two callers cannot source this file and inline the same --exclude instead:
# bin/fw _derive_version (runs before FW_LIB_DIR is resolved) and the pre-push
# VERSION stamp in agents/git/lib/hooks.sh. tests/unit/t4431_be_tags.bats pins
# that every `describe --tags` in lib/, bin/fw and agents/ carries the exclude.

declare -F _emit_user_command >/dev/null 2>&1 || source "$(dirname "${BASH_SOURCE[0]}")/fw-command.sh" 2>/dev/null || true  # printed-command builder (T-5304)
RELEASE_PRERELEASE_TAG_EXCLUDE='*-be.*'

# release_tags_describe <root> [git-describe args...]
#   git describe --tags with -be pre-release tags excluded. No error suppression:
#   callers decide what an empty answer means.
release_tags_describe() {
    local root="${1:-${PROJECT_ROOT:-$(pwd)}}"
    shift || true
    git -C "$root" describe --tags --exclude "$RELEASE_PRERELEASE_TAG_EXCLUDE" "$@"
}

# release_tags_latest <root> [pattern]  — newest reachable release tag, or empty.
#   pattern defaults to v[0-9]*; pass "" for any tag (consumer projects whose
#   tags are not v-prefixed).
release_tags_latest() {
    local root="${1:-${PROJECT_ROOT:-$(pwd)}}"
    local pattern="${2-v[0-9]*}"
    if [ -n "$pattern" ]; then
        release_tags_describe "$root" --match "$pattern" --abbrev=0 2>/dev/null || true
    else
        release_tags_describe "$root" --abbrev=0 2>/dev/null || true
    fi
}

# release_be_next_tag <root> <X.Y.Z>  — vX.Y.Z-be.N with N one past the highest
#   existing vX.Y.Z-be.* tag (1 when none).
release_be_next_tag() {
    local root="$1" ver="$2" t n max=0
    while IFS= read -r t; do
        n="${t##*-be.}"
        [[ "$n" =~ ^[0-9]+$ ]] && [ "$n" -gt "$max" ] && max="$n"
    done < <(git -C "$root" tag -l "v${ver}-be.*")
    echo "v${ver}-be.$((max + 1))"
}

# release_be_upgrade_notice <tag>  — how a field project upgrades to a -be tag (T-4500).
#   T-5656 (T-5648 F3): a partial clone (no file contents) plus a sparse checkout of the
#   paths fw vendor and fw upgrade use: tens of MB instead of the whole ~1.5 GB tree. The
#   path list is this framework's own `bin/fw vendor --print-includes --upgrade` (the list
#   fw upgrade's own clone checks out, T-5655), so it cannot drift. No --depth: history is
#   small, and fw upgrade fetches whatever it lacks itself. Pinned by
#   tests/unit/t5656_be_notice_sparse_recipe.bats and t4500_be_notice_non_shallow.bats.
release_be_upgrade_notice() {
    local tag="$1" fw paths
    fw="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/bin/fw"
    # T-5856: a failing printer gives no list; a recipe with an empty one must not go out.
    if ! paths=$(bash "$fw" vendor --print-includes --upgrade); then
        echo "ERROR: no field-test notice for $tag: the path list could not be built (above)" >&2
        return 1
    fi
    paths=$(sed 's|^|/|' <<<"$paths" | tr '\n' ' ')
    echo "Field projects: upgrade from a partial clone of $tag (git 2.35+; only the files fw uses are fetched):"
    echo "  git clone --filter=blob:none --no-checkout --branch $tag <framework repo URL> <dir>"
    echo "  git -C <dir> sparse-checkout set --no-cone ${paths% }"
    # T-5974 (150-skills-manager, be.122): a consumer's project-boundary hook reads the
    # leading-slash patterns on that line as outside paths and refuses it. The same list
    # through --stdin from a file passes.
    echo "  Refused by a project-boundary hook (leading-slash patterns read as outside paths)? Save these lines to a file and run: git -C <dir> sparse-checkout set --no-cone --stdin < <file>"
    local p
    for p in ${paths% }; do echo "      $p"; done
    echo "  git -C <dir> checkout && <dir>/bin/fw upgrade /path/to/project"
    echo "  Building the list yourself with fw vendor --print-includes? First check out /bin/ and /policy/designer-pin.yaml."
    echo "  No --depth needed: the history is small, and fw upgrade fetches any it lacks."
    # T-5856: the designer files carry their version in the name, so an old pattern list misses them.
    echo "  Reusing a clone from an earlier tag? Check out $tag, then run the sparse-checkout line above again: the list changes between tags."
    # T-4515 (G-122): v1.8.14-be.3 and v1.8.15-be.1 commented out project lines in git hooks.
    echo "  Check your git hooks: be.3/be.1 commented out your own lines in .git/hooks (G-122); fw doctor names them — uncomment yours."
}

# release_be_announce_gate <tag>  — T-5595: may field projects be asked to test <tag>?
#   Prints the verdict; returns 0 (yes), 1 (held: a merged outside change touches protected files
#   and no passing throwaway run is recorded), 2 (held: cannot decide), 3 (usage / refused bypass).
release_be_announce_gate() {
    PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}" python3 "$(dirname "${BASH_SOURCE[0]}")/be_tag_gate.py" announce "$@"
}

# release_be_announce <tag> [--since REV] [--bypass --reason R [--i-am-human]] — fw release be-announce
#   The announcement step: prints the field-project upgrade notice only when the gate allows it.
release_be_announce() {
    local tag="${1:-}"
    case "$tag" in
        ""|-h|--help)
            echo "Usage: fw release be-announce <tag> [--since REV] [--bypass --reason \"<why>\"]"
            echo "Prints the field-test notice for <tag> only when no throwaway run is needed or one passed (T-5595)."
            [ -n "$tag" ]; return $? ;;
    esac
    local rc=0
    release_be_announce_gate "$@" || rc=$?
    [ "$rc" -eq 0 ] || return "$rc"
    release_be_upgrade_notice "$tag"
}

# release_tag_remotes <root>  — every remote a release tag must reach (T-4673):
#   all remotes, github included, except those whose push URL is the `no_push`
#   sentinel. Branch pushes skip mirrors because OneDev's PushRepository job
#   carries branches; it does not reliably carry new tags, and field projects
#   clone from GitHub, so a tag goes to each remote directly.
release_tag_remotes() {
    local root="$1" r
    while IFS= read -r r; do
        [ -z "$r" ] && continue
        [ "$(git -C "$root" remote get-url --push "$r" 2>/dev/null)" = "no_push" ] && continue
        echo "$r"
    done < <(git -C "$root" remote 2>/dev/null)
}

# release_tag_verify_remotes <root> <tag>  — read the tag back from every
#   release_tag_remotes remote with ls-remote. Prints one line per remote that
#   lacks it (or cannot be reached) and returns 1; returns 0 when all have it.
release_tag_verify_remotes() {
    local root="$1" tag="$2" r missing=0 listing
    while IFS= read -r r; do
        [ -z "$r" ] && continue
        if ! listing="$(git -C "$root" ls-remote --tags "$r" "refs/tags/$tag" 2>/dev/null)"; then
            echo -e "${RED}ERROR:${NC} $r: unreachable — cannot confirm $tag is there" >&2
            missing=1
        elif ! grep -q "refs/tags/${tag}$" <<< "$listing"; then
            echo -e "${RED}ERROR:${NC} $r: missing $tag after push — consumers of $r cannot see it" >&2
            missing=1
        fi
    done < <(release_tag_remotes "$root")
    return "$missing"
}

# release_tag_publish <root> <tag>  — push one tag (new ref, never forced) to
#   every release_tag_remotes remote, then verify each with ls-remote.
release_tag_publish() {
    local root="$1" tag="$2" r
    while IFS= read -r r; do
        [ -z "$r" ] && continue
        echo "Pushing $tag to $r..."
        git -C "$root" push "$r" "refs/tags/${tag}:refs/tags/${tag}" 2>&1 || \
            echo -e "${YELLOW}WARN:${NC} push of $tag to $r failed" >&2
    done < <(release_tag_remotes "$root")
    release_tag_verify_remotes "$root" "$tag"
}

# _release_be_head_published <root> <dev> <head> — T-5606: is HEAD already on <dev> at every
#   remote the tag would be pushed to? A be-tag pushed ahead of its branch publishes a commit
#   through the tag alone, and the outside-commit push check (lib/outside_commits.py) then
#   judges that commit as content on GitHub outside any merged PR. Prints one line per remote
#   that lacks HEAD (or cannot be read) and returns 1; returns 0 when every remote has it.
_release_be_head_published() {
    local root="$1" dev="$2" head="$3" r bad=0
    while IFS= read -r r; do
        [ -z "$r" ] && continue
        if ! GIT_TERMINAL_PROMPT=0 timeout 60 git -C "$root" fetch -q "$r" "refs/heads/${dev}" 2>/dev/null; then
            echo "  $r: could not read $dev from the remote" ; bad=1; continue
        fi
        if ! git -C "$root" merge-base --is-ancestor "$head" FETCH_HEAD 2>/dev/null; then
            echo "  $r: ${head:0:12} is not on $r/$dev" ; bad=1
        fi
    done < <(release_tag_remotes "$root")
    return $bad
}

# release_be_tag [--version X.Y.Z] [--dry-run] [--push] — fw release be-tag
#   Creates an ANNOTATED vX.Y.Z-be.N tag on HEAD of the dev branch
#   (FW_DEV_BRANCH, default bleeding-edge). X.Y.Z defaults to the patch after
#   the latest release tag. Refuses on any other branch (master above all: it is
#   the consumer install surface), on a detached HEAD, and when X.Y.Z is not
#   above the latest release. Pushes only with --push: the tag only, to every
#   remote (release_tag_publish, T-4673), verified with ls-remote. With --push it
#   refuses before tagging while HEAD is not on <dev> at every remote (T-5606).
release_be_tag() {
    local root="${PROJECT_ROOT:-$(pwd)}"
    local ver="" dry_run=false push=false
    while [ $# -gt 0 ]; do
        case "$1" in
            --version) ver="${2#v}"; shift ;;
            --dry-run) dry_run=true ;;
            --push)    push=true ;;
            -h|--help)
                echo "Usage: fw release be-tag [--version X.Y.Z] [--dry-run] [--push]"
                echo "Tag HEAD of ${FW_DEV_BRANCH:-bleeding-edge} as vX.Y.Z-be.N (annotated). Refuses on any other branch."
                return 0 ;;
            *) echo "Unknown flag: $1" >&2; return 2 ;;
        esac
        shift
    done

    local dev="${FW_DEV_BRANCH:-bleeding-edge}" branch
    branch="$(git -C "$root" symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
    if [ -z "$branch" ]; then
        echo -e "${RED}ERROR:${NC} detached HEAD — be-tag only tags the tip of $dev" >&2
        return 1
    fi
    if [ "$branch" != "$dev" ]; then
        echo -e "${RED}ERROR:${NC} on '$branch', not '$dev' — bleeding-edge pre-release tags are cut on $dev only" >&2
        [ "$branch" = "${FW_RELEASE_BRANCH:-master}" ] && \
            echo "  $branch is the release train; it receives vX.Y.Z tags from 'fw release tag-and-release' only." >&2
        return 1
    fi

    local latest
    latest="$(release_tags_latest "$root")"
    if [ -z "$ver" ]; then
        if [ -z "$latest" ]; then
            echo -e "${RED}ERROR:${NC} no v* release tag reachable — pass --version X.Y.Z" >&2
            return 1
        fi
        ver="$(release_bump_version "$latest" patch)"
        ver="${ver#v}"
    fi
    if ! [[ "$ver" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
        echo -e "${RED}ERROR:${NC} version '$ver' is not X.Y.Z" >&2
        return 2
    fi
    if [ -n "$latest" ] && ! release_version_lt "${latest#v}" "$ver"; then
        echo -e "${RED}ERROR:${NC} $ver is not above the latest release $latest — a pre-release names the NEXT version" >&2
        return 1
    fi

    local head existing unpub
    head="$(git -C "$root" rev-parse HEAD)"
    # T-5606: with --push, refuse before tagging when HEAD is not yet on the remote branch.
    if [ "$push" = true ] && ! unpub="$(_release_be_head_published "$root" "$dev" "$head")"; then
        echo -e "${RED}ERROR:${NC} HEAD ${head:0:12} is not on the remote $dev — push the branch first (git push), then re-run; a be-tag must never name an unpublished commit" >&2
        echo "$unpub" >&2
        [ "$dry_run" = true ] && echo "dry-run: would refuse --push (HEAD not on the remote $dev)"
        return 1
    fi
    existing="$(git -C "$root" tag -l "v${ver}-be.*" --points-at "$head" | head -1)"
    if [ -n "$existing" ]; then
        echo "HEAD is already tagged $existing — no new tag"
        # --push on an existing tag republishes it (new refs only) and verifies.
        if [ "$push" = true ] && [ "$dry_run" != true ] && ! release_tag_publish "$root" "$existing"; then
            echo -e "${RED}$existing is NOT on every remote${NC}" >&2
            return 1
        fi
        _release_be_notice_or_hold "$existing"
        return $?
    fi

    local tag
    tag="$(release_be_next_tag "$root" "$ver")"
    if [ "$dry_run" = true ]; then
        echo "would tag: $tag at ${head:0:12} on $dev (base release: ${latest:-none})"
        return 0
    fi
    git -C "$root" tag -a "$tag" -m "Bleeding-edge pre-release ${tag#v} (base ${latest:-none}, T-4023)" "$head" || return 1
    echo -e "${GREEN}Tagged${NC} $tag at ${head:0:12} on $dev (base release: ${latest:-none})"
    if [ "$push" = true ]; then
        if ! release_tag_publish "$root" "$tag"; then
            echo -e "${RED}$tag is NOT on every remote${NC} — re-run: $(_emit_user_command "release be-tag --push") (or $(_emit_user_command "mirror sync"))" >&2
            return 1
        fi
        echo -e "${GREEN}$tag verified on:${NC} $(release_tag_remotes "$root" | tr '\n' ' ')"
    else
        echo "Push when ready: fw release be-tag --push (pushes $tag to every remote, github included)"
    fi
    _release_be_notice_or_hold "$tag"
}

# _release_be_notice_or_hold <tag> — T-5595: the be-tag output addresses field projects only when
#   the announcement gate allows it; otherwise it prints the hold and returns 3 (tag made, notice held).
_release_be_notice_or_hold() {
    local rc=0
    release_be_announce_gate "$1" || rc=$?
    if [ "$rc" -ne 0 ]; then
        echo "  ($1 is tagged; only the field-test notice is held. exit 3)" >&2
        return 3
    fi
    release_be_upgrade_notice "$1"
}
