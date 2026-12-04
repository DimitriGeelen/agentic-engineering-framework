"""T-5543 — a codex seat that copies the attached screenshots into its own $TMPDIR (`$WDIR/tmp`)
to crop them, then cites the copies as `../tmp/review-evidence/<name>` (relative to its cwd
`$WDIR/tree`), is checked against the brief-listed image it copied instead of being graded
not-checkable. Observed on T-2026 / T-5525 judge runs (codex seat, 12 verdict rows).

The stub seat below is a fixture dispatch dir shaped like the real one
(/tmp/tl-dispatch/judge-t-5525-r3-a2d9febe6be5): attached-images.json, a codex `exec --json`
record whose only image work is a python copy into $TMPDIR, and the verdict it ended with. The
export tree is gone, as it is by the time the ledger checks a vote."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))

from PIL import Image  # noqa: E402

from lib import verdict_format, vote_checker as vc  # noqa: E402

TASK = "T-5525"
DID = "judge-t-5525-r3-a2d9febe6be5"
EVD = f".context/working/judge-evidence/{TASK}"
NAMES = ["01-settings-appearance-palette-slate-mode-light.png",
         "02-approvals-palette-slate-mode-light.png"]


def _vote(prefix: str = "../tmp/review-evidence/") -> str:
    a, b = (prefix + n for n in NAMES)
    return f"""===VERDICT===
format: verdict/1
task: {TASK}
reviewer: independent-reviewer
round: 1
vote: amber
failed: [1]

## AC1 Approvals readability across palettes
Vote: amber
Evidence: image: {a} region 40,434,1200,295
Location: {a} region 40,434,1200,295
Evidence: image: {b} region 40,441,1200,104
Location: {b} region 40,441,1200,104
Rule: criterion: "verdict pills keep contrast"
Conclusion: The pills are readable but the filter buttons lose contrast in slate light.
Guidance: Raise the filter button contrast in slate light.

## Counter-search
Searched: every palette capture.
Found: nothing against.

## Change-my-mind
A capture where the filter buttons keep contrast.
===END===
"""


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "proj"
    r.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    return r


def _png(path: Path, colour: str = "white") -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1280, 1441), colour).save(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _seat(root: Path, tmp_path: Path, *, copy: str = "same", manifest: bool = True) -> Path:
    """Stub codex seat: images listed in the brief, attached at launch, copied to $TMPDIR."""
    d = tmp_path / "tl-dispatch" / DID
    d.mkdir(parents=True)
    attached = []
    for n in NAMES:
        sha = _png(root / EVD / n)
        attached.append({"path": f"{EVD}/{n}", "file": str(d / "tree" / EVD / n), "sha256": sha})
        if copy == "same":
            (d / "tmp/review-evidence").mkdir(parents=True, exist_ok=True)
            (d / "tmp/review-evidence" / n).write_bytes((root / EVD / n).read_bytes())
        elif copy == "other":
            _png(d / "tmp/review-evidence" / n, "black")
    if manifest:
        (d / "attached-images.json").write_text(json.dumps(
            {"schema": 1, "task": "T-5309", "how": "codex exec -i", "cap": 20,
             "attached": attached, "not_attached": []}))
    cmd = ("/bin/bash -lc \"python3 - <<'PY'\nimport os,shutil\nout=os.environ['TMPDIR']"
           "+'/review-evidence'\n...\nPY\"")
    rec = [{"type": "item.completed", "item": {"type": "command_execution", "command": cmd}},
           {"type": "item.completed", "item": {"type": "agent_message", "text": _vote()}}]
    (d / "result.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rec))
    return d


def _items(root, seat, vote_text=None):
    parsed, problems = verdict_format.parse_vote(vote_text or _vote(), task=TASK, expected_acs=[1])
    acc = verdict_format.accepted(parsed, problems)
    assert list(acc) == [1], problems
    out = vc.check_vote(acc[1], root, "", seat, task=TASK, write_crops=False)
    return out["criteria"]["1"]["items"]


def test_tmp_copy_resolves_to_the_listed_image(root, tmp_path):
    seat = _seat(root, tmp_path)
    items = _items(root, seat)
    assert [i["image"] for i in items] == [f"{EVD}/{n}" for n in NAMES]
    for i in items:
        assert i["image_exists"] is True, i
        assert i["resolved_via"] == "seat-tmp-copy"
        assert i["cited_name"].startswith("../tmp/review-evidence/")
        assert i["region_inside"] is True
        assert i["location_agrees"] is True
        assert i["seat_viewed"] is True           # attached at launch
        assert i["result"] == "ok"


def test_copy_already_cleaned_up_still_resolves_by_unique_name(root, tmp_path):
    seat = _seat(root, tmp_path, copy="gone")
    assert all(i["image_exists"] and i["resolved_via"] == "seat-tmp-copy"
               for i in _items(root, seat))


def test_copy_with_other_bytes_is_not_the_listed_image(root, tmp_path):
    seat = _seat(root, tmp_path, copy="other")
    for i in _items(root, seat):
        assert i["image_exists"] is False
        assert "resolved_via" not in i


def test_no_manifest_no_resolution(root, tmp_path):
    seat = _seat(root, tmp_path, manifest=False)
    assert all(i["image_exists"] is False for i in _items(root, seat))


def test_path_outside_the_dispatch_dir_is_not_resolved(root, tmp_path):
    seat = _seat(root, tmp_path)
    for i in _items(root, seat, _vote("../../../elsewhere/")):
        assert i["image_exists"] is False


def test_listed_path_still_reads_directly(root, tmp_path):
    seat = _seat(root, tmp_path)
    for i in _items(root, seat, _vote(f"{EVD}/")):
        assert i["image_exists"] is True and "resolved_via" not in i


def test_brief_rule_names_the_listed_path_not_a_copy():
    text = "\n".join(verdict_format.brief_lines(TASK, [1], printed=False))
    assert "never a copy or crop you made" in text
