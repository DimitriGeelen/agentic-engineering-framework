"""T-5627: fw fabric validate checks required fields and duplicate ids, and
abstains (exit 2) when it cannot judge.

Exit contract of agents/fabric/lib/validate.py: 0 pass, 1 finding, 2 cannot judge.
Cases follow 832's T-524 validator (msg 8d82ef35): required id/name/location,
duplicate ids across cards, zero cards and missing PyYAML are not a pass.
"""

import os
import subprocess
import sys
import textwrap

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
VALIDATE = os.path.join(ROOT, "agents", "fabric", "lib", "validate.py")

CARD_A = """\
id: lib/a.sh
name: a
type: script
location: lib/a.sh
"""
CARD_B = """\
id: lib/b.sh
name: b
type: script
location: lib/b.sh
"""


def run(cdir, *args, block_yaml=False):
    if block_yaml:
        code = textwrap.dedent(f"""
            import sys, runpy
            sys.modules['yaml'] = None
            sys.argv = {[VALIDATE, str(cdir), *args]!r}
            runpy.run_path({VALIDATE!r}, run_name='__main__')
        """)
        cmd = [sys.executable, "-I", "-c", code]
    else:
        cmd = [sys.executable, "-I", VALIDATE, str(cdir), *args]
    return subprocess.run(cmd, capture_output=True, text=True)


@pytest.fixture
def cdir(tmp_path):
    d = tmp_path / "components"
    d.mkdir()
    (d / "lib-a.yaml").write_text(CARD_A)
    (d / "lib-b.yaml").write_text(CARD_B)
    return d


def test_clean_corpus_passes(cdir):
    r = run(cdir)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("field", ["id", "name", "location"])
def test_missing_required_field_is_finding(cdir, field):
    lines = [ln for ln in CARD_A.splitlines() if not ln.startswith(field + ":")]
    (cdir / "lib-a.yaml").write_text("\n".join(lines) + "\n")
    r = run(cdir)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "lib-a.yaml" in r.stdout
    assert f"missing required field '{field}'" in r.stdout


@pytest.mark.parametrize("value", ['""', "'   '", "null"])
def test_empty_required_field_is_finding(cdir, value):
    (cdir / "lib-a.yaml").write_text(CARD_A.replace("name: a", f"name: {value}"))
    r = run(cdir)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "missing required field 'name'" in r.stdout


def test_duplicate_id_names_both_files(cdir):
    (cdir / "lib-b.yaml").write_text(CARD_B.replace("id: lib/b.sh", "id: lib/a.sh"))
    r = run(cdir)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "duplicate id 'lib/a.sh'" in r.stdout
    assert "lib-a.yaml" in r.stdout and "lib-b.yaml" in r.stdout


def test_duplicate_id_reported_when_one_card_named(cdir):
    (cdir / "lib-b.yaml").write_text(CARD_B.replace("id: lib/b.sh", "id: lib/a.sh"))
    r = run(cdir, "lib-b")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "lib-a.yaml" in r.stdout


def test_zero_cards_cannot_judge(tmp_path):
    d = tmp_path / "components"
    d.mkdir()
    r = run(d)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "cannot judge" in (r.stdout + r.stderr)


def test_missing_pyyaml_cannot_judge(cdir):
    r = run(cdir, block_yaml=True)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "cannot judge" in (r.stdout + r.stderr)
    assert "PyYAML" in (r.stdout + r.stderr)


def test_missing_dir_cannot_judge(tmp_path):
    r = run(tmp_path / "nope")
    assert r.returncode == 2
