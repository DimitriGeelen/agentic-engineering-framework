"""T-5585: the tree a harness review seat reads holds exactly the reviewed commit's files.

The export used to be `git archive`, which applies the reviewed tree's own `.gitattributes`, so a
commit could make its seat's export differ from itself. The export is now written straight from git
objects (lib/review_export.py) and checked against the commit before the seat starts; a difference,
or an export that cannot be built or checked, stops the seat (exit 1, FATAL naming T-5585).

Two layers: the library on throwaway repos, and the real run.sh with a stub opencode seat that
records what it saw (fixtures from t3582/t4835). Fakes only; no network, no gh.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import review_export as rx  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from t3580_judge_cli_test import TID, repo  # noqa: E402,F401
import t3582_harness_kinds_test as hk  # noqa: E402
from t3582_harness_kinds_test import _stub_dir, hrepo  # noqa: E402,F401
import t4835_review_seat_pycache_test as pc  # noqa: E402

TERMLINK = _HERE / "agents" / "termlink" / "termlink.sh"
_GENV = {"GIT_AUTHOR_NAME": "Operator", "GIT_AUTHOR_EMAIL": "op@x.y",
         "GIT_COMMITTER_NAME": "Operator", "GIT_COMMITTER_EMAIL": "op@x.y"}


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=root, check=True,
                          capture_output=True, text=True, env={**os.environ, **_GENV}).stdout


def _commit_attr_fixture(root: Path) -> None:
    """Files whose export `git archive` changes or drops, under the commit's own attributes."""
    (root / "hidden").mkdir(exist_ok=True)
    (root / "hidden" / "payload.py").write_text("RUN = True\n")
    (root / "subst.txt").write_text("rev $Format:%H$\n")
    (root / "eol.txt").write_bytes(b"a\nb\n")
    (root / ".gitattributes").write_text(
        "hidden/ export-ignore\nhidden/** export-ignore\nsubst.txt export-subst\n"
        "eol.txt text eol=crlf\n")
    _git(root, "add", "-f", ".gitattributes", "hidden/payload.py", "subst.txt", "eol.txt")
    _git(root, "commit", "-q", "-m", "fixture: attributes")


def _blob_map(root: Path, rev: str = "HEAD") -> dict[str, bytes]:
    out = {}
    for line in _git(root, "ls-tree", "-r", "--full-tree", rev).splitlines():
        meta, path = line.split("\t", 1)
        mode, typ, sha = meta.split()
        if typ == "blob" and not (path == ".context" or path.startswith(".context/")):
            out[path] = subprocess.run(["git", "cat-file", "blob", sha], cwd=root, check=True,
                                       capture_output=True).stdout
    return out


# ── library ──────────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def grepo(tmp_path):
    r = tmp_path / "g"
    r.mkdir()
    _git(r, "init", "-q")
    (r / "a.txt").write_text("a\n")
    (r / "bin").mkdir()
    (r / "bin" / "run").write_text("#!/bin/sh\necho hi\n")
    (r / "bin" / "run").chmod(0o755)
    os.symlink("a.txt", r / "link")
    (r / ".context").mkdir()
    (r / ".context" / "mem.yaml").write_text("x: 1\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "base")
    return r


class TestLibrary:
    def test_ordinary_commit_exports_and_verifies(self, grepo, tmp_path):
        dest = tmp_path / "t"
        rx.export(grepo, "HEAD", dest)
        assert rx.verify(grepo, "HEAD", dest) == []
        assert (dest / "a.txt").read_text() == "a\n"
        assert os.access(dest / "bin" / "run", os.X_OK)
        assert os.readlink(dest / "link") == "a.txt"
        assert not (dest / ".context").exists()

    def test_attributes_neither_hide_nor_rewrite_files(self, grepo, tmp_path):
        _commit_attr_fixture(grepo)
        dest = tmp_path / "t"
        rx.export(grepo, "HEAD", dest)
        assert rx.verify(grepo, "HEAD", dest) == []
        for path, data in _blob_map(grepo).items():
            if not os.path.islink(dest / path):
                assert (dest / path).read_bytes() == data, path
        assert (dest / "hidden" / "payload.py").is_file()
        assert (dest / "subst.txt").read_text() == "rev $Format:%H$\n"
        assert (dest / "eol.txt").read_bytes() == b"a\nb\n"

    def test_git_archive_is_what_was_wrong(self, grepo, tmp_path):
        """The reproduction at library level: the old export drops and rewrites."""
        _commit_attr_fixture(grepo)
        dest = tmp_path / "old"
        dest.mkdir()
        tar = subprocess.run(["git", "-C", str(grepo), "archive", "--format=tar", "HEAD", "--", ".",
                              ":(exclude).context"], check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(dest)], input=tar, check=True)
        problems = rx.verify(grepo, "HEAD", dest)
        assert any("missing: hidden/payload.py" in p for p in problems)
        assert any("content differs: subst.txt" in p for p in problems)

    @pytest.mark.parametrize("tamper", ["extra", "missing", "content", "mode", "link", "ctx"])
    def test_any_difference_is_named(self, grepo, tmp_path, tamper):
        dest = tmp_path / "t"
        rx.export(grepo, "HEAD", dest)
        if tamper == "extra":
            (dest / "planted.txt").write_text("x")
            want = "extra: planted.txt"
        elif tamper == "missing":
            (dest / "a.txt").unlink()
            want = "missing: a.txt"
        elif tamper == "content":
            (dest / "a.txt").write_text("b\n")
            want = "content differs: a.txt"
        elif tamper == "mode":
            (dest / "bin" / "run").chmod(0o644)
            want = "mode differs: bin/run"
        elif tamper == "link":
            (dest / "link").unlink()
            os.symlink("bin/run", dest / "link")
            want = "link target differs: link"
        else:
            (dest / ".context").mkdir()
            (dest / ".context" / "x").write_text("x")
            want = "extra: .context/x"
        problems = rx.verify(grepo, "HEAD", dest)
        assert any(want in p for p in problems), problems

    def test_unknown_revision_fails_closed(self, grepo, tmp_path):
        with pytest.raises(rx.ExportError):
            rx.export(grepo, "no-such-rev", tmp_path / "t")
        (tmp_path / "e").mkdir()
        with pytest.raises(rx.ExportError):
            rx.verify(grepo, "no-such-rev", tmp_path / "e")

    def test_non_empty_destination_is_refused(self, grepo, tmp_path):
        dest = tmp_path / "t"
        dest.mkdir()
        (dest / "stale").write_text("x")
        with pytest.raises(rx.ExportError):
            rx.export(grepo, "HEAD", dest)

    def test_unsafe_paths_are_refused(self):
        for bad in ("../x", "a/../../x", "/etc/x", "a/./b", ""):
            assert not rx._safe_relpath(bad), bad
        assert rx._safe_relpath("a/b.txt")

    def test_cli_exit_codes(self, grepo, tmp_path):
        dest = tmp_path / "t"
        ok = subprocess.run([sys.executable, str(_HERE / "lib/review_export.py"), "export", str(grepo),
                             "HEAD", str(dest)], capture_output=True, text=True)
        assert ok.returncode == 0, ok.stderr
        (dest / "planted").write_text("x")
        bad = subprocess.run([sys.executable, str(_HERE / "lib/review_export.py"), "export", str(grepo),
                              "HEAD", str(tmp_path / "t2")], capture_output=True, text=True)
        assert bad.returncode == 0
        v = subprocess.run([sys.executable, str(_HERE / "lib/review_export.py"), "verify", str(grepo),
                            "HEAD", str(dest)], capture_output=True, text=True)
        assert v.returncode == 1 and "extra: planted" in v.stderr
        u = subprocess.run([sys.executable, str(_HERE / "lib/review_export.py"), "verify", str(grepo),
                            "nope", str(dest)], capture_output=True, text=True)
        assert u.returncode == 2


# ── the real run.sh with a stub seat ───────────────────────────────────────────────────────────

#: opencode stub that records, in its own TMPDIR, the files of the export it was started in.
_RECORDING_SEAT = hk._OPENCODE.replace(
    'mode = os.environ.get("STUB_MODE", "green")',
    'mode = os.environ.get("STUB_MODE", "green")\n'
    'if a != ["--version"]:\n'
    '    import hashlib\n'
    '    seen = {}\n'
    '    for d, _, fs in os.walk("."):\n'
    '        for f in fs:\n'
    '            p = os.path.join(d, f)[2:]\n'
    '            seen[p] = hashlib.sha256(open(p, "rb").read()).hexdigest()\n'
    '    open(os.path.join(os.environ["TMPDIR"], "seen-tree.json"), "w").write(json.dumps(seen))\n', 1)


def _seat(root: Path, did: str):
    (_stub_dir(root) / "opencode").write_text(_RECORDING_SEAT)
    (_stub_dir(root) / "opencode").chmod(0o755)
    w = pc._run(root, did=did, seat_env={"PYTHONDONTWRITEBYTECODE": "1"})
    seen_f = w / "tmp" / "seen-tree.json"
    seen = json.loads(seen_f.read_text()) if seen_f.is_file() else None
    return w, seen


class TestSeatRuntime:
    def test_seat_sees_every_file_of_the_commit_byte_for_byte(self, hrepo):
        _commit_attr_fixture(hrepo)
        w, seen = _seat(hrepo, "judge-t-9200-r1-opencode-t5585exact01")
        log = (w / "stderr.log").read_text()
        assert seen is not None, log
        for path, data in _blob_map(hrepo).items():
            if os.path.islink(hrepo / path):
                continue
            assert seen.get(path) == hashlib.sha256(data).hexdigest(), (path, log)
        assert (w / "exit_code").read_text().strip() == "0", log

    def test_ordinary_commit_seat_runs_green(self, hrepo):
        w, seen = _seat(hrepo, "judge-t-9200-r1-opencode-t5585plain01")
        log = (w / "stderr.log").read_text()
        assert seen and (w / "exit_code").read_text().strip() == "0", log
        assert "FATAL" not in log and "entries of" in log
        assert not any(p.startswith(".context/") for p in seen)

    def test_a_refused_export_stops_the_seat(self, hrepo):
        """Fail closed: a stale file already in the export dir makes the export refuse; the seat
        never starts and the run is exit 1 with a FATAL naming T-5585."""
        (_stub_dir(hrepo) / "opencode").write_text(_RECORDING_SEAT)
        (_stub_dir(hrepo) / "opencode").chmod(0o755)

        def stale(w):
            (w / "tree").mkdir()
            (w / "tree" / "stale.txt").write_text("x")
        rev = pc.r3._head(hrepo)
        w, _out, _rc = hk._launch(hrepo, did="judge-t-9200-r1-opencode-t5585fail001", kind="opencode",
                                  brief=hk._brief(hrepo, "opencode", rev), revision=rev,
                                  before_run=stale)
        log = (w / "stderr.log").read_text()
        assert not (w / "tmp" / "seen-tree.json").exists(), "the seat must not start"
        assert "FATAL: cannot export revision" in log and "T-5585" in log, log
        assert (w / "exit_code").read_text().strip() == "1"


def _seat_export_fn() -> str:
    src = TERMLINK.read_text()
    i = src.index("    _fw_seat_export() {")
    return src[i:src.index("\n    }\n", i) + len("\n    }\n")]


class TestSeatExportFunction:
    """The run.sh step itself, in bash, with a stand-in module: each refusal stops the seat."""

    def _call(self, tmp_path, module_body: str | None):
        fw = tmp_path / "fw"
        (fw / "lib").mkdir(parents=True)
        if module_body is not None:
            (fw / "lib" / "review_export.py").write_text(module_body)
        w = tmp_path / "w"
        w.mkdir()
        script = (_seat_export_fn() + '\n_fw_seat_export; echo "rc=$?"\n')
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                           env={**os.environ, "FRAMEWORK_ROOT": str(fw), "WDIR": str(w),
                                "TREE": str(w / "tree"), "PROJECT_DIR": str(tmp_path),
                                "WORKER_KIND": "opencode", "FW_REVIEW_REVISION": "abc"})
        return r.stdout.strip(), (w / "stderr.log").read_text() if (w / "stderr.log").exists() else ""

    def test_missing_module_refuses(self, tmp_path):
        out, log = self._call(tmp_path, None)
        assert out == "rc=1" and "missing" in log and "T-5585" in log

    def test_export_failure_refuses(self, tmp_path):
        out, log = self._call(tmp_path, "import sys\nsys.exit(2 if sys.argv[1] == 'export' else 0)\n")
        assert out == "rc=1" and "cannot export revision abc" in log

    def test_verify_mismatch_refuses(self, tmp_path):
        out, log = self._call(tmp_path, "import sys\nif sys.argv[1] == 'verify':\n"
                                        "    print('  export extra: planted.txt', file=sys.stderr)\n"
                                        "    sys.exit(1)\n")
        assert out == "rc=1" and "does not match revision abc" in log and "extra: planted.txt" in log

    def test_verify_undecidable_refuses(self, tmp_path):
        out, log = self._call(tmp_path, "import sys\nsys.exit(2 if sys.argv[1] == 'verify' else 0)\n")
        assert out == "rc=1" and "does not match revision abc" in log

    def test_both_steps_passing_lets_the_seat_start(self, tmp_path):
        out, log = self._call(tmp_path, "import sys\nsys.exit(0)\n")
        assert out == "rc=0" and "FATAL" not in log


class TestSource:
    def test_run_sh_no_longer_uses_git_archive_for_the_seat_export(self):
        src = TERMLINK.read_text()
        block = src[src.index('elif [ -n "$HARNESS" ]; then'):src.index("# Normalise every harness")]
        assert "archive --format" not in block
        assert "review_export.py" in block

    def test_export_is_verified_before_evidence_is_copied(self):
        src = TERMLINK.read_text()
        block = src[src.index('elif [ -n "$HARNESS" ]; then'):src.index("# Normalise every harness")]
        assert block.index(" verify ") < block.index("review_seat_evidence.py")
