"""T-5981 — a project whose review ledgers name a backend its registry no longer has is told.

T-3773 moved an estate's own subscriptions out of the shipped registry. A consumer that had
used them (010-termlink, be.101 -> be.122) lost four seats on re-vendoring, and `estate-status`
still said PASS "none declared". The upgrade leg is pinned by t5981_upgrade_dropped_backends.bats.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
SHIPPED = ROOT / "policy" / "review-backends.yaml"
OVERLAY = ROOT / ".context" / "estate" / "review-backends.yaml"
RC = ROOT / "lib" / "review_cost.py"


def _run(proj: Path, *args: str, estate: str | None = None):
    env = {k: v for k, v in os.environ.items() if k not in ("FW_ESTATE", "CLAUDECODE")}
    env.update(PROJECT_ROOT=str(proj), FRAMEWORK_ROOT=str(ROOT))
    if estate is not None:
        env["FW_ESTATE"] = estate
    return subprocess.run([sys.executable, str(RC), *args], capture_output=True, text=True,
                          env=env, cwd=proj, timeout=120)


def _status(proj: Path, estate: str | None = None) -> str:
    r = _run(proj, "estate-status", estate=estate)
    assert r.returncode == 0, r.stderr
    assert len(r.stdout.splitlines()) == 1, "fw doctor reads exactly one line"
    return r.stdout


def _rows(proj: Path, rel: str, *rows) -> None:
    f = proj / ".context" / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows))


@pytest.fixture
def consumer(tmp_path):
    """010's shape: no registry copy of its own, no ESTATE, no estate file."""
    p = tmp_path / "consumer"
    (p / ".context" / "costs").mkdir(parents=True)
    return p


def test_dropped_backends_in_the_cost_ledger_warn_with_ids_and_both_routes(consumer):
    _rows(consumer, "costs/reviews.jsonl", {"backend": "codex"}, {"backend": "opencode"},
          {"backend": "codex"}, {"backend": "claude-code"})
    out = _status(consumer)
    assert out.startswith("WARN\t")
    assert "no longer has: codex, opencode " in out and "claude-code" not in out
    assert ".agentic-framework/bin/fw config set ESTATE <id>" in out
    assert ".context/estate/review-backends.yaml" in out
    assert "review backend add --estate" in out
    assert "worker_kind" in out and "vendor" in out   # `add` alone does not make a judge seat
    assert out.split("\t", 1)[1].strip() in _run(consumer, "audit").stdout
    assert not (consumer / ".context" / "estate").exists() and not (consumer / ".framework.yaml").exists()


@pytest.mark.parametrize("rel,row", [
    ("reviews/review-runs.jsonl", {"seat_kinds": {"codex": "codex", "claude-code": "claude"}}),
    ("reviews/review-dispatches.jsonl", {"seat": "codex", "worker_kind": "codex"}),
])
def test_run_and_dispatch_ledgers_count_too(consumer, rel, row):
    _rows(consumer, rel, row)
    assert "no longer has: codex " in _status(consumer)


def test_only_shipped_backends_stay_pass(consumer):
    before = _status(consumer)
    _rows(consumer, "costs/reviews.jsonl", {"backend": "claude-code"}, {"backend": "openrouter"})
    _rows(consumer, "reviews/review-dispatches.jsonl", {"seat": None, "worker_kind": "claude"}, {"seat": ""})
    assert _status(consumer) == before
    assert before.startswith("PASS\t") and "none declared" in before


def test_malformed_rows_are_skipped_not_fatal(consumer):
    _rows(consumer, "costs/reviews.jsonl", "{torn", "[1]", '"x"', {"backend": ["codex"]}, {"backend": 7},
          {"backend": "\x1b[31mred"}, {"backend": "opencode"})
    _rows(consumer, "reviews/review-runs.jsonl", {"seat_kinds": "codex"}, {"seat_kinds": None}, "nope")
    assert "no longer has: opencode " in _status(consumer)


def test_estate_file_clears_it_and_a_partial_one_names_the_rest(consumer):
    _rows(consumer, "costs/reviews.jsonl", {"backend": "codex"}, {"backend": "gone-sub"})
    (consumer / ".context" / "estate").mkdir()
    (consumer / ".context" / "estate" / "review-backends.yaml").write_text(OVERLAY.read_text())
    out = _status(consumer, estate="ring20")
    assert out.startswith("WARN\t") and "no longer has: gone-sub " in out
    _rows(consumer, "costs/reviews.jsonl", {"backend": "codex"})
    assert _status(consumer, estate="ring20").startswith("PASS\tEstate review backends declared locally")


def test_an_existing_warning_is_kept_beside_the_dropped_ids(consumer):
    _rows(consumer, "costs/reviews.jsonl", {"backend": "codex"})
    out = _status(consumer, estate="mine")            # ESTATE set, no estate file
    assert "is missing" in out and "no longer has: codex " in out


def test_an_unreadable_registry_claims_nothing_about_dropped_ids(consumer):
    _rows(consumer, "costs/reviews.jsonl", {"backend": "codex"})
    (consumer / "policy").mkdir()
    (consumer / "policy" / "review-backends.yaml").write_text("backends: [\n")
    assert "no longer has" not in _status(consumer)


def test_dropped_verb_prints_only_the_warning(consumer):
    r = _run(consumer, "estate-dropped")
    assert (r.returncode, r.stdout) == (0, "")
    _rows(consumer, "costs/reviews.jsonl", {"backend": "codex"})
    r = _run(consumer, "estate-dropped")
    assert r.returncode == 0 and "no longer has: codex " in r.stdout and "\t" not in r.stdout


def test_this_repo_shape_stays_pass(tmp_path):
    """Every backend this estate declares, used in the ledger, with ESTATE and the overlay."""
    import yaml
    p = tmp_path / "own"
    (p / ".context" / "estate").mkdir(parents=True)
    (p / ".context" / "estate" / "review-backends.yaml").write_text(OVERLAY.read_text())
    doc = yaml.safe_load(OVERLAY.read_text())
    ids = [b["id"] for f in (SHIPPED, OVERLAY) for b in yaml.safe_load(f.read_text())["backends"]]
    _rows(p, "costs/reviews.jsonl", *({"backend": i} for i in ids))
    assert _status(p, estate=doc["estate"]).startswith("PASS\t")
