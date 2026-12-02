"""T-5464: awk programs must give the same answer under mawk and gawk.

mawk 1.3.4 (the Debian default when gawk is not installed) does not support regex
interval expressions: `/^#{2,} /` never matched a heading there, so the
`## Recommendation` section never ended and a `**Recommendation:**` line in a later
section was read as the verdict. That gave mawk hosts a different handoff verdict
(node1, t5198 red). The fix spells the pattern `/^###* /`.

Three checks:
  * static: no awk program in a shell file under lib/ agents/ bin/ scripts/ uses an
    interval expression (`{n}`, `{n,}`, `{n,m}`);
  * the section-ending awk programs give the same output under mawk and gawk;
  * the t5198 shell-predicate parity holds with mawk first on PATH as `awk`.
The last two skip only when mawk (or gawk) is not installed.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCAN_DIRS = ("lib", "agents", "bin", "scripts")
SKIP_SUFFIXES = {".py", ".md", ".json", ".yaml", ".yml", ".js", ".ts", ".mjs",
                 ".html", ".css", ".txt"}
AWK_PROGRAM = re.compile(r"\b[gm]?awk\b[^'\n]*'([^']*)'", re.S)
INTERVAL = re.compile(r"(?<![\\$])\{[0-9]+(,[0-9]*)?\}")
SECTION_END_SITES = ("lib/task-audit.sh", "lib/inception-readiness.sh", "lib/arc.sh")

MAWK = shutil.which("mawk")
GAWK = shutil.which("gawk")
need_both = pytest.mark.skipif(
    not (MAWK and GAWK),
    reason="needs both mawk and gawk installed to compare them "
           f"(mawk={'yes' if MAWK else 'NOT INSTALLED'}, gawk={'yes' if GAWK else 'NOT INSTALLED'})")


def _awk_programs():
    for d in SCAN_DIRS:
        for p in sorted((ROOT / d).rglob("*")):
            if (not p.is_file() or "node_modules" in p.parts
                    or p.suffix in SKIP_SUFFIXES):
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for m in AWK_PROGRAM.finditer(text):
                yield p.relative_to(ROOT), text[:m.start()].count("\n") + 1, m.group(1)


def test_scanner_catches_an_interval():
    """Control leg: the scan below would have caught the original pattern."""
    prog = AWK_PROGRAM.search("x=$(awk '\n in_rec && /^#{2,} / { exit }\n' f)").group(1)
    assert INTERVAL.search(prog)
    assert not INTERVAL.search("in_rec && /^###* / { exit }")
    assert not INTERVAL.search('printf "%s", ${x}')


def test_no_awk_program_uses_an_interval_expression():
    progs = list(_awk_programs())
    assert len(progs) > 100, "scan found too few awk programs; the extractor is broken"
    bad = [f"{p}:{line}: {INTERVAL.search(src).group()}"
           for p, line, src in progs if INTERVAL.search(src)]
    assert not bad, "mawk does not support interval expressions:\n" + "\n".join(bad)


def _section_end_programs():
    out = []
    for rel in SECTION_END_SITES:
        progs = [src for p, _, src in _awk_programs()
                 if str(p) == rel and "/^###* /" in src]
        assert progs, f"{rel}: no awk program ends the section with /^###* /"
        out += [(rel, src) for src in progs]
    return out


FIXTURES = {
    "later-section-only": "## Recommendation\n\n### Sub\n**Recommendation:** GO\n",
    "same-section": "## Recommendation\n\n**Recommendation:** GO\n## Next\n**Recommendation:** NO-GO\n",
    "h2-then-later": "## Recommendation\n\n## Updates\n**Recommendation:** CLOSE\n",
    "one-hash-not-a-break": "## Recommendation\n# not a section\n**Recommendation:** keep_open\n",
    "hash-no-space": "## Recommendation\n##nospace\n**Recommendation:** DEFER\n",
}


@need_both
@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_section_end_programs_agree_under_mawk_and_gawk(name, tmp_path):
    f = tmp_path / f"{name}.md"
    f.write_text(FIXTURES[name])
    for rel, src in _section_end_programs():
        outs = {awk: subprocess.run([awk, src, str(f)], capture_output=True,
                                    text=True, check=True).stdout
                for awk in (MAWK, GAWK)}
        assert outs[MAWK] == outs[GAWK], (rel, name, outs)
        if name == "later-section-only":
            assert "GO" not in outs[MAWK], (rel, outs[MAWK])


@need_both
def test_t5198_parity_holds_with_mawk_as_awk(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "awk").symlink_to(MAWK)
    env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")
    probe = subprocess.run(["bash", "-c", "awk -W version 2>&1 | head -1"],
                           env=env, capture_output=True, text=True)
    assert "mawk" in probe.stdout.lower(), probe.stdout
    r = subprocess.run(
        ["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider",
         str(ROOT / "tests/unit/test_t5198_handoff_blockers.py")
         + "::test_fixtures_match_the_shell_predicate"],
        env=env, cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-1000:]
