"""T-5854 (T-5819 R4): a review seat's allow rules name this project's own fw by absolute path.

Claude Code matches `Bash(<prefix>:*)` by text, so the committed relative rules also allowed
`cd sub && bin/fw reviewer verdict record ...`, which runs sub/bin/fw. The settings a worker loads
are now derived per dispatch from the committed file; registration signs the derived file, and
start and complete derive it again. `matches()` models the prefix rule; it does not run Claude Code.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parents[2]
for p in (_HERE, _HERE / "tests" / "unit"):
    sys.path.insert(0, str(p))

import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from t3580_judge_cli_test import TID, repo  # noqa: E402,F401
from t3580_round7_test import hi  # noqa: E402,F401

COMMITTED = json.loads((_HERE / vl.WORKER_SETTINGS).read_text())
FW, VENDORED = vl._WORKER_LAUNCHERS


def _launcher(root: Path, rel: str, mode: int = 0o755) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("#!/bin/sh\n")
    p.chmod(mode)
    return p


def _allow(root: Path) -> list[str]:
    return vl.derive_worker_settings(COMMITTED, root)["permissions"]["allow"]


def _rules(*launchers) -> list[str]:
    return [f"Bash({p} reviewer verdict {v}:*)" for p in launchers for v in vl._WORKER_VERBS]


def matches(cmd: str, rules: list[str]) -> bool:
    """Plain text prefix, over the whole command and over each part of a compound one."""
    prefixes = [re.fullmatch(r"Bash\((.*):\*\)", r)[1] for r in rules]
    parts = [cmd, *(x.strip() for x in re.split(r"&&|\|\||[;|&\n]", cmd))]
    return any(part.startswith(p) for part in parts for p in prefixes)


# ── derive_worker_settings ───────────────────────────────────────────────────

def test_framework_layout_gets_both_launchers(tmp_path):
    a, b = _launcher(tmp_path, FW), _launcher(tmp_path, VENDORED)
    assert _allow(tmp_path) == _rules(a, b)


def test_consumer_layout_gets_only_the_vendored_launcher(tmp_path):
    assert _allow(_launcher(tmp_path, VENDORED).parents[2]) == _rules(tmp_path / VENDORED)


def test_a_missing_or_not_executable_launcher_gets_no_rule(tmp_path):
    assert _allow(tmp_path) == []
    _launcher(tmp_path, FW, mode=0o644)
    (tmp_path / VENDORED).mkdir(parents=True)         # a directory is not a launcher
    assert _allow(tmp_path) == []


def test_everything_but_the_allow_list_is_unchanged_and_the_input_is_not_touched(tmp_path):
    _launcher(tmp_path, FW)
    before = copy.deepcopy(COMMITTED)
    out = vl.derive_worker_settings(COMMITTED, tmp_path)
    assert COMMITTED == before
    assert out["permissions"].pop("allow") and before["permissions"].pop("allow")
    assert out == before


@pytest.mark.parametrize("old", vl.WORKER_SETTINGS_ACCEPTED[:2], ids=["pre-T-5008", "deny-only"])
def test_a_committed_file_without_an_allow_list_passes_through(old, tmp_path):
    _launcher(tmp_path, FW)
    assert vl.derive_worker_settings(old, tmp_path) == old


@pytest.mark.parametrize("name", ["a b", "a(b", "a)", "a:b", "a*", "a$b", "a'b", "a,b", "a\nb", "é", "a;b"])
def test_a_root_with_a_special_character_is_refused(name, tmp_path):
    root = tmp_path / name
    _launcher(root, FW)
    for committed in vl.WORKER_SETTINGS_ACCEPTED:
        with pytest.raises(ValueError, match="has a character outside"):
            vl.derive_worker_settings(committed, root)


def test_every_permitted_punctuation_character_is_accepted(tmp_path):
    root = tmp_path / "a._+@-Z9"
    assert _allow(_launcher(root, FW).parents[1]) == _rules(root / FW)


def test_a_symlinked_root_is_resolved(tmp_path):
    _launcher(tmp_path / "real", FW)
    (tmp_path / "link").symlink_to(tmp_path / "real")
    assert _allow(tmp_path / "link") == _rules(tmp_path / "real" / FW)


@pytest.mark.parametrize("dangling", [False, True])
def test_a_launcher_leading_out_of_the_root_is_refused(dangling, tmp_path):
    root, out = tmp_path / "p", tmp_path / "elsewhere" / "fw"
    _launcher(root, VENDORED)
    (root / "bin").mkdir()
    if not dangling:
        _launcher(out.parent, "fw")
    (root / FW).symlink_to(out)
    with pytest.raises(ValueError, match="resolves outside the project"):
        _allow(root)


def test_a_symlinked_launcher_directory_leading_out_is_refused(tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    _launcher(tmp_path / "elsewhere", FW)
    (root / vl.VENDOR_DIR).symlink_to(tmp_path / "elsewhere")
    with pytest.raises(ValueError, match="resolves outside the project"):
        _allow(root)


def test_a_symlink_inside_the_root_is_kept_on_the_launcher_path(tmp_path):
    _launcher(tmp_path, VENDORED)
    (tmp_path / "bin").mkdir()
    (tmp_path / FW).symlink_to(tmp_path / VENDORED)
    assert _allow(tmp_path) == _rules(tmp_path / FW, tmp_path / VENDORED)


def test_an_unknown_allow_rule_is_refused(tmp_path):
    _launcher(tmp_path, FW)
    s = copy.deepcopy(COMMITTED)
    s["permissions"]["allow"].append("Bash(git push:*)")
    with pytest.raises(ValueError, match="not one of a review seat's"):
        vl.derive_worker_settings(s, tmp_path)


# ── what the derived rules match ─────────────────────────────────────────────

@pytest.mark.parametrize("rel", [FW, VENDORED])
def test_relative_launchers_match_nothing_and_the_absolute_one_does(rel, tmp_path):
    _launcher(tmp_path, FW)
    _launcher(tmp_path, VENDORED)
    rules = _allow(tmp_path)
    for verb in vl._WORKER_VERBS:
        tail = f"{rel} reviewer verdict {verb} T-1 --ac 1"
        assert matches(f"{tmp_path}/{tail}", rules)
        for cmd in (tail, f"cd sub && {tail}", f"./{tail}", f"cd sub; {tail}", f"{tmp_path}/sub/{tail}"):
            assert not matches(cmd, rules), cmd
            assert matches(f"cd sub && {tail}", COMMITTED["permissions"]["allow"])    # the defect


@pytest.mark.parametrize("rel", [FW, VENDORED])
def test_every_command_the_brief_prints_is_one_the_settings_allow(rel, tmp_path, monkeypatch):
    monkeypatch.delenv("PROJECT_ROOT", raising=False)
    fw = _launcher(tmp_path, rel)
    if rel == FW:
        (tmp_path / "FRAMEWORK.md").write_text("x\n")
    brief = judge_cli._build_brief(TID, [{"index": 1, "ac_index": 1, "body": "x"}], run_id="run-x",
                                   root=tmp_path)
    cmds = re.findall(r"(\S*bin/fw reviewer verdict (\S+)[^`\n]*)", brief)
    assert {v for _, v in cmds} == set(vl._WORKER_VERBS)
    for c, _ in cmds:
        c = c.lstrip("`")
        assert c.startswith(f"{fw} ") and matches(c, _allow(tmp_path)), c
    assert "cd /" not in brief


# ── the signed chain: registration, start, complete ──────────────────────────

def _settings(root) -> Path:
    return rt.wdir_for(root, "rv-1") / "settings.json"


@pytest.fixture()
def reg(hi):  # noqa: F811
    _launcher(hi, VENDORED)
    rt.dispatch(hi, "rv-1", TID)
    return hi


def _start(root):
    with rt.as_runtime():
        return vl.start("rv-1", wdir=str(rt.wdir_for(root, "rv-1")), root=root)


def _flip(p: Path) -> None:
    b = bytearray(p.read_bytes())
    b[-2] ^= 1
    p.write_bytes(bytes(b))


def _accept_any_hash(monkeypatch, root):
    """As if the ledger had signed whatever settings.json now holds: only the re-derivation is left."""
    real = vl.dispatch_record

    def rec(r, did):
        row, why = real(r, did)
        return ({**row, "settings_sha256": vl._file_sha(_settings(root))} if row else row), why
    monkeypatch.setattr(vl, "dispatch_record", rec)


def test_registration_writes_and_signs_the_derived_file(reg):
    data = json.loads(_settings(reg).read_text())
    assert data == vl.derive_worker_settings(COMMITTED, reg)
    assert data["permissions"]["allow"] == _rules(reg.resolve() / VENDORED)
    assert vl.dispatch_record(reg, "rv-1")[0]["settings_sha256"] == vl._file_sha(_settings(reg))


def test_control_an_untouched_dispatch_starts_and_completes(reg):
    assert rt.finish(reg, "rv-1")["inputs"]["settings.json"] == vl._file_sha(_settings(reg))


@pytest.mark.parametrize("signed", [False, True], ids=["hash", "re-derived"])
def test_one_changed_byte_is_refused_at_start(reg, monkeypatch, signed):
    _flip(_settings(reg))
    if signed:
        _accept_any_hash(monkeypatch, reg)
    with pytest.raises(vl.VerdictRefused, match="derives to" if signed else "is not the pinned worker settings"):
        _start(reg)


@pytest.mark.parametrize("signed", [False, True], ids=["hash", "re-derived"])
def test_one_changed_byte_is_refused_at_complete(reg, monkeypatch, signed):
    assert rt.take_secret(reg, "rv-1")
    _flip(_settings(reg))
    if signed:
        _accept_any_hash(monkeypatch, reg)
    with pytest.raises(vl.VerdictRefused, match="derives to" if signed else "is not the pinned worker settings"):
        rt.finish(reg, "rv-1")


def test_the_committed_relative_copy_is_refused_even_when_its_hash_is_signed(reg, monkeypatch):
    _settings(reg).write_text(json.dumps(COMMITTED, indent=2) + "\n")
    _accept_any_hash(monkeypatch, reg)
    with pytest.raises(vl.VerdictRefused, match="derives to"):
        _start(reg)


def test_registration_refuses_a_launcher_leading_out_of_the_project(hi, tmp_path_factory):  # noqa: F811
    out = _launcher(tmp_path_factory.mktemp("elsewhere"), "fw")
    (hi / VENDORED).parent.mkdir(parents=True)
    (hi / VENDORED).symlink_to(out)
    with pytest.raises(ValueError, match="resolves outside the project"):
        rt.dispatch(hi, "rv-1", TID)
    assert vl.dispatch_record(hi, "rv-1")[0] is None


def test_registration_refuses_an_unsafe_project_path(hi):  # noqa: F811
    root = hi.rename(hi.parent / "my project")
    with pytest.raises(ValueError, match="has a character outside"):
        rt.dispatch(root, "rv-1", TID)
    assert vl.dispatch_record(root, "rv-1")[0] is None
