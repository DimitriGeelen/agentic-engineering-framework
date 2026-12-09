"""T-5640 (832 T-1565): an image a criterion cites anywhere in the reviewed tree reaches codex.

Codex opens no image by itself (T-5289); it sees only what lib/review_seat_evidence.py attaches
with `codex exec -i`. Before T-5640 only images under the two evidence areas were attached, so a
screenshot cited as `docs/reports/x.png` was never shown while the seat voted on it. Now:
  - an image cited outside the evidence areas that exists in the export (the reviewed tree) is
    attached, with its sha256, read from the export (never overwritten from the working tree);
  - a path outside the project, a symlink resolving out of the export, a missing file or one over
    the size cap is not attached;
  - `fw reviewer judge --dry-run` prints a WARN for each cited image a seat will not receive.
"""

import hashlib
import os
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))

from lib import review_seat_evidence as rse  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 64
DOC = "docs/reports/T-9640-shot.png"


def _write(p: Path, data: bytes = PNG) -> bytes:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return data


@pytest.fixture
def proj_tree(tmp_path):
    proj, tree = tmp_path / "proj", tmp_path / "wdir/tree"
    proj.mkdir()
    tree.mkdir(parents=True)
    return proj, tree


def test_image_cited_under_docs_reports_is_attached(proj_tree):
    proj, tree = proj_tree
    data = _write(proj / DOC)
    _write(tree / DOC)                                   # the export holds the reviewed bytes
    brief = f"### Criterion 1\n\nThe screenshot `{DOC}` shows the new panel.\n"
    m = rse.image_manifest(rse.copy_cited(brief, proj, tree), tree)
    assert [a["path"] for a in m["attached"]] == [DOC]
    assert m["attached"][0]["sha256"] == hashlib.sha256(data).hexdigest()
    assert rse.codex_image_argv(m) == ["-i", str(tree / DOC)]


def test_unquoted_and_markdown_link_citations_count(proj_tree):
    proj, tree = proj_tree
    for rel in ("docs/a.png", "docs/b.jpg"):
        _write(tree / rel)
    brief = "See docs/a.png and ![shot](docs/b.jpg).\n"
    m = rse.image_manifest(rse.copy_cited(brief, proj, tree), tree)
    assert [a["path"] for a in m["attached"]] == ["docs/a.png", "docs/b.jpg"]


def test_export_bytes_are_not_overwritten_from_the_working_tree(proj_tree):
    proj, tree = proj_tree
    _write(proj / DOC, PNG + b"uncommitted")
    reviewed = _write(tree / DOC)
    m = rse.image_manifest(rse.copy_cited(f"`{DOC}`", proj, tree), tree)
    assert (tree / DOC).read_bytes() == reviewed
    assert m["attached"][0]["sha256"] == hashlib.sha256(reviewed).hexdigest()


def test_path_outside_project_is_not_attached(proj_tree, tmp_path):
    proj, tree = proj_tree
    _write(tmp_path / "outside.png")
    brief = f"`../outside.png` and `{tmp_path / 'outside.png'}` and docs/../../outside.png\n"
    assert rse.copy_cited(brief, proj, tree) == []
    assert not (tree.parent / "outside.png").exists()


def test_symlink_escaping_the_export_is_not_attached(proj_tree, tmp_path):
    proj, tree = proj_tree
    secret = tmp_path / "secret.png"
    _write(secret)
    (tree / "docs").mkdir()
    os.symlink(secret, tree / "docs/link.png")
    assert rse.copy_cited("`docs/link.png`", proj, tree) == []


def test_non_image_outside_the_areas_is_not_copied(proj_tree):
    proj, tree = proj_tree
    _write(proj / "docs/notes.txt", b"n")
    assert rse.copy_cited("`docs/notes.txt`", proj, tree) == []
    assert not (tree / "docs/notes.txt").exists()


def test_image_over_the_size_cap_is_not_attached(proj_tree, monkeypatch):
    proj, tree = proj_tree
    monkeypatch.setenv("FW_LARGE_FILE_BLOCK_BYTES", "16")
    _write(tree / DOC)
    assert rse.copy_cited(f"`{DOC}`", proj, tree) == []


def test_evidence_areas_still_copied_from_the_project(proj_tree):
    proj, tree = proj_tree
    shot = ".context/visual/T-9640/x@1024.png"
    _write(proj / shot)
    assert rse.copy_cited(f"`{shot}`", proj, tree) == [shot]
    assert (tree / shot).is_file()


# ── the dry-run warning ───────────────────────────────────────────────────────────────────

def test_unreceived_names_each_image_a_seat_will_not_get(proj_tree, tmp_path, monkeypatch):
    proj, _ = proj_tree
    _write(proj / DOC)
    _write(proj / "docs/big.png", PNG * 10)
    _write(tmp_path / "outside.png")
    monkeypatch.setenv("FW_LARGE_FILE_BLOCK_BYTES", str(len(PNG) + 1))
    _write(proj / ".context/other/x.png")
    brief = (f"`{DOC}` `docs/missing.png` `../outside.png` `docs/big.png` "
             "`.context/other/x.png` http://127.0.0.1:3000/static/logo.png\n")
    warns = dict(rse.unreceived(brief, proj))
    assert DOC not in warns
    assert "missing" in warns["docs/missing.png"]
    assert "outside" in warns["../outside.png"]
    assert "cap" in warns["docs/big.png"]
    assert "export" in warns[".context/other/x.png"]
    assert not any("logo" in k for k in warns)           # a URL is not a cited path


def test_unreceived_flags_images_over_the_count_cap(proj_tree, monkeypatch):
    proj, _ = proj_tree
    monkeypatch.setattr(rse, "MAX_ATTACHED", 2)
    for i in range(3):
        _write(proj / f"docs/s{i}.png")
    warns = dict(rse.unreceived("`docs/s0.png` `docs/s1.png` `docs/s2.png`", proj))
    assert list(warns) == ["docs/s2.png"] and "cap" in warns["docs/s2.png"]


def test_unreceived_area_image_symlinked_out_is_flagged(proj_tree, tmp_path):
    proj, _ = proj_tree
    _write(tmp_path / "s.png")
    shot = ".context/visual/T-9640/x.png"
    (proj / shot).parent.mkdir(parents=True)
    os.symlink(tmp_path / "s.png", proj / shot)
    _write(proj / ".context/visual/T-9640/ok.png")
    warns = dict(rse.unreceived(f"`{shot}` `.context/visual/T-9640/ok.png`", proj))
    assert list(warns) == [shot]


def test_dry_run_prints_a_warn_line(capsys):
    from lib.reviewer import judge_cli
    judge_cli._print_result({"task_id": "T-9640", "dry_run": True, "brief": "b",
                             "criteria": [], "operator_only": [], "rung": 1, "rung_reason": "low",
                             "image_warnings": [["docs/missing.png", "missing in the project"]]})
    out = capsys.readouterr().out
    assert "WARN" in out and "docs/missing.png" in out and "missing in the project" in out
