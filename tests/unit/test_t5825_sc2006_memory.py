"""T-5825: the SC2006 shellcheck runner must fit a memory-limited test-host VM.

Two causes of the guest OOM on 2026-12-23 (run 20261223T190548Z, 12 GB guest):
  - 8 parallel jobs: bin/fw (6.5 GB) and agents/audit/audit.sh ran at once;
  - batching: one shellcheck process holding both files peaks at 9.4 GB.
So the pool is sized to MemAvailable and a large file is checked on its own.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("sc2006", ROOT / "tools" / "shellcheck-sc2006-cached.py")
sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sc)

GIB = 1024 ** 3


def _meminfo(tmp_path, avail_bytes):
    p = tmp_path / "meminfo"
    p.write_text(f"MemTotal:       99999999 kB\nMemAvailable:   {avail_bytes // 1024} kB\n")
    return str(p)


def test_jobs_one_in_a_12g_guest(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_SC2006_JOBS", raising=False)
    assert sc._jobs(_meminfo(tmp_path, int(11.5 * GIB))) == 1


def test_jobs_never_zero_when_memory_is_tiny(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_SC2006_JOBS", raising=False)
    assert sc._jobs(_meminfo(tmp_path, 1 * GIB)) == 1


def test_jobs_capped_at_eight_on_a_big_host(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_SC2006_JOBS", raising=False)
    assert sc._jobs(_meminfo(tmp_path, 200 * GIB)) == sc.JOBS == 8


def test_env_override_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_SC2006_JOBS", "3")
    assert sc._jobs(_meminfo(tmp_path, int(11.5 * GIB))) == 3


def test_bad_env_falls_back_to_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_SC2006_JOBS", "zero")
    assert sc._jobs(_meminfo(tmp_path, 15 * GIB)) == 2


def test_no_meminfo_keeps_old_default(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_SC2006_JOBS", raising=False)
    assert sc._jobs(str(tmp_path / "missing")) == sc.JOBS


def test_large_file_gets_its_own_batch(tmp_path):
    big = tmp_path / "big.sh"
    big.write_bytes(b"#!/bin/sh\n" + b"echo x\n" * 40000)          # ~280 KB
    small = [tmp_path / f"s{i}.sh" for i in range(3)]
    for s in small:
        s.write_text("#!/bin/sh\necho hi\n")
    order = [str(small[0]), str(big), str(small[1]), str(small[2])]
    batches = sc._batches(order)
    assert [str(big)] in batches
    assert sum(len(b) for b in batches) == 4                         # nothing dropped
    assert [p for b in batches for p in b] == order                  # order kept


def test_small_files_still_batch_by_count(tmp_path):
    files = []
    for i in range(60):
        f = tmp_path / f"f{i}.sh"
        f.write_text("echo hi\n")
        files.append(str(f))
    batches = sc._batches(files)
    assert [len(b) for b in batches] == [25, 25, 10]
