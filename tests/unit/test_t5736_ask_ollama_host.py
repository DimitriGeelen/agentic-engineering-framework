"""T-5736 — `fw ask` chats on the Ollama host the model probe used.

Origin: proxmox-ring20-management, be.116 (msg 642cf508). With `ollama_host` set in
.context/settings.yaml and nothing on localhost:11434, the probe (web/llm/manager.py) reached the
remote host and the chat (module-level `ollama.chat`, which reads only OLLAMA_HOST) did not:
"ask failed on both providers". fw ask was dead there for about 69 days.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lib"))

ollama = pytest.importorskip("ollama")
import ask  # noqa: E402  (lib/ask.py)
from web.llm import manager as llm_manager  # noqa: E402
from web.llm.ollama_provider import OllamaProvider  # noqa: E402

REMOTE = "http://ollama-remote.invalid:11434"


class _Msg:
    content = "the answer"
    thinking = ""


class _Resp:
    message = _Msg()


@pytest.fixture()
def remote_manager(monkeypatch):
    """A manager whose Ollama provider points at a remote host, as settings.yaml would set it,
    with OLLAMA_HOST unset so the library default would be localhost."""
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    m = llm_manager.ProviderManager()
    m.register(OllamaProvider(host=REMOTE))
    monkeypatch.setattr(llm_manager, "_manager", m)
    return m


def test_provider_exposes_its_host():
    assert OllamaProvider(host=REMOTE).host == REMOTE


def test_ollama_host_is_the_managers_provider_host(remote_manager):
    assert ask.ollama_host() == REMOTE


def test_ask_chats_on_the_probe_host_not_the_library_default(remote_manager, monkeypatch):
    seen = {}

    class FakeClient:
        def __init__(self, host=None, **kw):
            seen["host"] = host

        def chat(self, **kw):
            seen["model"] = kw.get("model")
            return _Resp()

    def module_level_chat(**kw):
        raise AssertionError("module-level ollama.chat used: it ignores the configured host")

    monkeypatch.setattr(ask.ollama, "Client", FakeClient)
    monkeypatch.setattr(ask.ollama, "chat", module_level_chat)
    monkeypatch.setattr(ask, "rag_retrieve", lambda q, limit=10: [])
    monkeypatch.setattr(ask, "estate_context",
                        lambda q, chunks, **kw: (chunks, {"available": True}))
    monkeypatch.setattr(ask, "get_model", lambda: "qwen3:14b")
    monkeypatch.setattr(ask, "_route", lambda: ({}, None, ""))

    res = ask.ask("why?")
    assert seen["host"] == REMOTE
    assert seen["model"] == "qwen3:14b"
    assert res["answer"] == "the answer"


def test_no_module_level_chat_left_in_ask_py():
    import ast
    tree = ast.parse((ROOT / "lib" / "ask.py").read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr == "chat"
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "ollama"]
    assert not calls, f"module-level ollama.chat at line(s) {[c.lineno for c in calls]}"
