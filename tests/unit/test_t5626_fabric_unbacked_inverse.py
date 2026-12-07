"""T-5626: depended_by entries whose source is not a card are listed, not hidden.

No forward edge stands behind such an entry, so `fw fabric normalize` cannot
regenerate it (T-5608 keeps it as "source has no card"). `fw fabric vocab-check`
and `fw fabric validate` list each one as an informational finding class with
its remedy; the exit code does not change because of them. Forward edges to a
target that is not a card are legitimate and stay unreported.
"""

import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LIB = os.path.join(ROOT, "agents", "fabric", "lib")
NORMALIZE = os.path.join(LIB, "normalize.py")
VALIDATE = os.path.join(LIB, "validate.py")

# a.sh calls b.sh (both cards): b's depended_by carries the generated inverse.
# b.sh also lists `called_by <- lib/ghost.sh`, which has no card (unbacked).
# a.sh calls `/usr/bin/env` (a forward edge to a non-card target): legitimate.
CARD_A = """\
id: lib/a.sh
name: a
type: script
location: lib/a.sh
depends_on:
- target: lib/b.sh
  type: calls
- target: /usr/bin/env
  type: calls
"""
CARD_B = """\
id: lib/b.sh
name: b
type: script
location: lib/b.sh
depended_by:
- target: lib/a.sh
  type: called_by
- target: lib/ghost.sh
  type: called_by
"""


def corpus(tmp_path, b=CARD_B):
    cdir = tmp_path / "components"
    cdir.mkdir()
    (cdir / "a.yaml").write_text(CARD_A)
    (cdir / "b.yaml").write_text(b)
    return cdir


def run(*argv):
    p = subprocess.run([sys.executable, "-I", *argv], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def test_predicate_returns_only_unbacked_inverse(tmp_path):
    sys.path.insert(0, LIB)
    try:
        from normalize import load_cards, lint, unbacked_inverse
    finally:
        sys.path.remove(LIB)
    cards = load_cards(str(corpus(tmp_path)))
    got = [(os.path.basename(p), k, t) for p, t, k in unbacked_inverse(cards)]
    assert got == [("b.yaml", "called_by", "lib/ghost.sh")]
    assert lint(cards) == []        # not a vocabulary finding


def test_vocab_check_lists_unbacked_and_keeps_exit_zero(tmp_path):
    rc, out = run(NORMALIZE, str(corpus(tmp_path)), "--lint")
    assert rc == 0, out
    assert "##VOCAB_FINDINGS=0##" in out
    assert "##VOCAB_UNBACKED=1##" in out
    line = [l for l in out.splitlines() if l.startswith("  i ")]
    assert len(line) == 1, out
    assert "called_by <- lib/ghost.sh" in line[0]
    assert "source has no card" in line[0]
    assert "fabric register" in out and "drop the entry" in out
    assert "/usr/bin/env" not in out      # forward edge to a non-card: not reported


def test_vocab_check_exit_unchanged_when_real_findings(tmp_path):
    cdir = corpus(tmp_path, b=CARD_B.replace("type: script", "type: nonsense"))
    rc, out = run(NORMALIZE, str(cdir), "--lint")
    assert rc == 1, out
    assert "##VOCAB_FINDINGS=1##" in out
    assert "##VOCAB_UNBACKED=1##" in out


def test_validate_lists_unbacked_without_counting_it(tmp_path):
    cdir = corpus(tmp_path)
    rc, out = run(VALIDATE, str(cdir))
    assert rc == 0, out
    assert "##FABRIC_VALIDATE_FINDINGS=0##" in out
    assert "##FABRIC_VALIDATE_UNBACKED=1##" in out
    assert "called_by <- lib/ghost.sh" in out and "source has no card" in out
    assert "/usr/bin/env" not in out


def test_validate_scopes_unbacked_to_named_component(tmp_path):
    cdir = corpus(tmp_path)
    rc, out = run(VALIDATE, str(cdir), "lib/a.sh")
    assert rc == 0, out
    assert "##FABRIC_VALIDATE_UNBACKED=0##" in out
    assert "ghost" not in out
    rc, out = run(VALIDATE, str(cdir), "lib/b.sh")
    assert rc == 0, out
    assert "##FABRIC_VALIDATE_UNBACKED=1##" in out


def test_no_unbacked_line_when_none(tmp_path):
    cdir = corpus(tmp_path, b=CARD_B.replace(
        "- target: lib/ghost.sh\n  type: called_by\n", ""))
    rc, out = run(NORMALIZE, str(cdir), "--lint")
    assert rc == 0 and "##VOCAB_UNBACKED=0##" in out, out
    assert not [l for l in out.splitlines() if l.startswith("  i ")]
