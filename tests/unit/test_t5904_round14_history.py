"""T-5904 round 14 — a copy of a reviewed file is told also when others changed that file since, in whichever parent of a
merge the place was another file, and when it is as much alike as what was there: R1, R2, R6 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_round11_history import B, NAMES, UNRELATED, entry, says
from test_t5904_round13_history import EDITED, FAR, NEAR, SOURCES, alike, reviewed_beside
from test_t5904_staleness import MINE, branch, commit, merged, no_kept_merges, stale  # noqa: F401

from lib import commit_records

REVIEWED = LONG.replace("value_3 =", "value_three =")
GROWN = REVIEWED + "".join(f"later_{i} = {i * 11}\n" for i in range(3 * len(LONG.splitlines())))
TAIL = "".join(f"tail_{i} = {i * 13}\n" for i in range(3 * len(LONG.splitlines())))


def grown(repo, beside: str | None) -> str:
    """The reviewed file grows to more than twice its size after the review."""
    commit(repo, "T-1: a", {Z: LONG, **({B: beside} if beside else {})})
    rev = commit(repo, f"{TID}: work", {Z: REVIEWED}, who=MINE)
    commit(repo, "T-9: extend", {Z: GROWN})
    return rev


def shrunk(repo, beside: str | None) -> str:
    """The reviewed file shrinks to less than half its size after the review; the reviewed lines stay."""
    commit(repo, "T-1: a", {Z: LONG + TAIL, **({B: beside} if beside else {})})
    rev = commit(repo, f"{TID}: work", {Z: REVIEWED + TAIL}, who=MINE)
    commit(repo, "T-9: cut", {Z: REVIEWED})
    return rev


SIZES = pytest.mark.parametrize("at, now", [(grown, GROWN), (shrunk, REVIEWED)], ids=["grown", "shrunk"])


# ── R1: the reviewed file as others left it ──────────────────────────────────


@SIZES
def test_git_does_not_find_it_like_what_was_reviewed(repo, at, now):
    """The control: only what the file became since tells the copy."""
    rev = at(repo, None)
    then, copy = entry(repo, Z, rev), entry(repo, Z)
    assert then != copy and not commit_records.made_from(repo.path, [then], [copy])


@SIZES
@pytest.mark.parametrize("more", ["", "# more\n"], ids=["identical", "a line more"])
@pytest.mark.parametrize("beside", [None, UNRELATED], ids=["a new file", "over another one"])
def test_a_copy_of_what_it_became(repo, at, now, more, beside):
    rev = at(repo, beside)
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, NAMES, {B: now + more}))


@SIZES
def test_a_copy_over_a_sibling_that_was_replaced(repo, at, now):
    rev = at(repo, NEAR)
    commit(repo, "T-9: replace", {B: UNRELATED})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, NAMES, {B: now}))


@SIZES
def test_a_merge_makes_the_copy_of_what_it_became(repo, at, now):
    rev = at(repo, UNRELATED)
    side = branch(repo, "HEAD", "T-3: side", {H: "1\n"})
    commit(repo, "T-3: main", {"other/y.py": "1\n"})
    says(repo, rev, merged(repo, side, {B: now}, message=NAMES))


@SIZES
def test_what_is_not_made_from_what_it_became_stands(repo, at, now):
    rev = at(repo, UNRELATED)
    commit(repo, NAMES, {B: UNRELATED + "one_more()\n", "new.py": UNRELATED})
    assert stale(repo, rev) is None


# ── R2: whichever parent it was replaced in ──────────────────────────────────


@SOURCES
@pytest.mark.parametrize("replaced_in", ["the first", "the second"])
def test_a_merge_keeps_the_sibling_only_one_parent_replaced(repo, at, replaced_in):
    rev = at(repo)
    gone, kept = ("T-9: replace", {B: UNRELATED}), ("T-3: on", {"other/y.py": "1\n"})
    main, side = (gone, kept) if replaced_in == "the first" else (kept, gone)
    other = branch(repo, rev, *side)
    commit(repo, *main)
    assert stale(repo, rev) is None
    says(repo, rev, merged(repo, other, {B: NEAR}, message=NAMES))


# ── R6: as much alike, with other content ────────────────────────────────────


@SOURCES
def test_other_content_that_is_as_much_alike_is_refused(repo, at):
    rev = at(repo)
    # as many lines of its own, in the place of others as long: which lines it shares changed, how many did not
    lines, near = LONG.splitlines(keepends=True), NEAR.splitlines(keepends=True)
    swapped = "".join([*lines[:-12], *near[-6:], *lines[-6:]])
    was = entry(repo, B)
    sha = commit(repo, NAMES, {B: swapped})
    now = entry(repo, B)
    source = entry(repo, Z, f"{rev}~1") if at is not reviewed_beside else entry(repo, Z)
    got = commit_records.made_from(repo.path, [source], [was, now])
    assert was != now and got[was] == got[now], got
    says(repo, rev, sha)


@SOURCES
@pytest.mark.parametrize("text", [NEAR + "# more\n", NEAR.replace("alone_3 =", "alone_three =")],
                         ids=["a line more", "a line of its own changed"])
def test_a_small_edit_of_a_sibling_is_refused_too(repo, at, text):
    """The accepted cost: it is as much alike in whole per cent as it was. Rounds 12 and 13 let this stand."""
    rev = at(repo)
    says(repo, rev, commit(repo, NAMES, {B: text}))


@SOURCES
def test_the_same_content_with_another_mode_stands(repo, at):
    rev = at(repo)
    (repo.path / B).chmod(0o755)
    commit(repo, NAMES, {H: "1\n"})
    assert entry(repo, B)[0] == "100755"
    assert stale(repo, rev) is None


@SOURCES
def test_less_alike_still_stands(repo, at):
    rev = at(repo)
    commit(repo, NAMES, {B: alike(20)})
    assert stale(repo, rev) is None
