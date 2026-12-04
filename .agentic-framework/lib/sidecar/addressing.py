"""arc-011 sidecar — where a recipient lives: its hub, and the topic on it.

T-3855 (ring20-dashboard T-2459 §5 item 3, operator-relayed 2026-10-05).

**The bug this exists to end.** `circuit.resolve_address` turns a bare `--to`
that is not a fleet project id into `<OUR hub>/<OUR project>/<name>` — an agent
under the sender. That is right for a sub-agent and wrong for everyone else.
Measured 2026-10-05: `fw sidecar send --to ring20-dashboard --hub
ring20-dashboard` posted to `inbox:cacc73ea32b121dd/999-Agentic-Engineering-
Framework/ring20-dashboard` — a topic in OUR namespace, created on THEIR hub by
`--ensure-topic` — and reported HUB_ACCEPTED/delivered. The recipient reads
`inbox:1389a831016c4bf1/ring20-dashboard`. 87 messages sat unread that way.
"Delivered" meant "the hub accepted a post to a topic nobody reads".

**The rule.** A recipient topic is built in the sender's namespace ONLY with
evidence that the recipient is the sender's sub-agent. Otherwise the topic is
anchored on the RECIPIENT's hub id, learned one of three ways:

  1. an explicit circuit, `--to <hubid>/<name>[/…]` — used verbatim;
  2. the peer directory (`.context/sidecar/peers.json`), learned from the
     `from_circuit` of envelopes we received — a peer that wrote to us told us
     its exact address;
  3. `--hub <profile|address>`: the hub's id read from that hub. The id is the
     first 16 hex of its TLS certificate fingerprint (`termlink hub
     fingerprint` locally); for a remote hub it is the fingerprint `termlink
     hub probe` sees, checked against termlink's TOFU pin for that address,
     and only for a hub we hold a hubs.toml credential for — the same
     credential `probe_hub` then uses for the authenticated version read before
     anything is posted.

When none of these resolves, the send is REFUSED by name — nothing is written
to the outbox and nothing is posted. Never a guessed topic, never "delivered".
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import circuit, outbox

PEERS_FILE = "peers.json"


class AddressError(circuit.CircuitError):
    """The recipient's hub or topic could not be established. Refuse."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _binary() -> str:
    return circuit._binary()


# ── peer directory ──────────────────────────────────────────────────────────

def peers_path() -> Path:
    return outbox._root() / ".context" / "sidecar" / PEERS_FILE


def load_peers() -> dict:
    try:
        data = json.loads(peers_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("peers", {})
    data.setdefault("hubs", {})
    return data


def _save_peers(data: dict) -> None:
    path = peers_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".json.{os.getpid()}-{os.urandom(4).hex()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def strip_host(cid: str) -> str:
    """A circuit as a topic address: no `inbox:` prefix, no `//host/` head."""
    cid = (cid or "").strip()
    for prefix in (circuit.TOPIC_PREFIX, circuit.LEGACY_TOPIC_PREFIX):
        if cid.startswith(prefix):
            cid = cid[len(prefix):]
    if cid.startswith("//"):
        cid = cid[2:].split("/", 1)[1] if "/" in cid[2:] else ""
    return cid


def circuit_name(cid: str) -> str | None:
    """The name a circuit is addressed as: its agent, else its project."""
    parts = circuit.parse_circuit(cid)
    return parts.get("agent") or parts.get("project")


def learn(from_agent: str | None, from_circuit: str | None) -> bool:
    """Record a peer's exact address from an envelope we received.

    T-3880: both envelope fields are sender-asserted, so neither may pick WHOSE
    address is being written. The address is learned only under the circuit's
    own name, only when `from_agent` (if given) agrees with it, and an existing
    entry is NEVER replaced by a different circuit — that is recorded as a
    conflict for the operator and refused. (Previously the entry was keyed by
    `from_agent` and last writer won: one posted envelope claiming to be
    ring20-manager redirected every later `--to ring20-manager`.)
    A first sighting is still trust-on-first-use; the authenticated hub id
    (TermLink T-3345, our T-3873) is what closes that.

    Returns True when something changed.
    """
    cid = strip_host(from_circuit or "")
    parts = circuit.parse_circuit(cid)
    if not cid or not parts.get("hub") or not parts.get("project"):
        return False
    name = circuit_name(cid)
    if not name or "/" in str(name):
        return False
    if from_agent and from_agent != name:
        return False   # the sender claims to be someone its own circuit is not
    data = load_peers()
    prev = data["peers"].get(name) or {}
    if prev.get("circuit") == cid:
        return False
    if prev.get("circuit"):
        conflicts = list(data.get("conflicts") or [])
        conflicts.append({"name": name, "known": prev["circuit"], "claimed": cid,
                          "at": _now(), "action": "refused"})
        data["conflicts"] = conflicts[-200:]
        try:
            _save_peers(data)
        except OSError:
            pass
        return False
    data["peers"][name] = {"circuit": cid, "hub_id": parts["hub"], "learned_at": _now()}
    try:
        _save_peers(data)
    except OSError:
        return False
    return True


def peer(name: str) -> dict | None:
    return load_peers()["peers"].get(name)


# ── hub ids ─────────────────────────────────────────────────────────────────

def own_hub_id() -> str:
    return circuit.hub_id()


def _fingerprint_hex(text: str | None) -> str | None:
    t = (text or "").strip()
    if t.startswith("sha256:"):
        t = t[len("sha256:"):]
    t = t.lower()
    if len(t) >= circuit.HUB_ID_LEN and all(c in "0123456789abcdef" for c in t):
        return t
    return None


def _tofu_pin(address: str, runner) -> str | None:
    try:
        proc = runner([_binary(), "tofu", "list", "--json"],
                      capture_output=True, text=True, timeout=10)
        entries = json.loads(proc.stdout or "{}").get("entries") or []
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, AttributeError):
        return None
    for e in entries:
        if isinstance(e, dict) and e.get("host") == address:
            return _fingerprint_hex(e.get("fingerprint"))
    return None


def _authenticated_hub_id(hub: str, runner) -> tuple[str | None, str | None]:
    """(hub_id, hub_instance_id) from `termlink remote ping <hub> --json`, or
    (None, None) when the call fails or the hub does not report an id."""
    try:
        proc = runner([_binary(), "remote", "ping", hub, "--json"],
                      capture_output=True, text=True, timeout=15)
        doc = json.loads(proc.stdout or "{}") if proc.returncode == 0 else {}
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None, None
    hid = doc.get("hub_id") if isinstance(doc, dict) else None
    if not isinstance(hid, str) or not re.fullmatch(r"[0-9a-f]{%d}" % circuit.HUB_ID_LEN, hid):
        return None, None
    inst = doc.get("hub_instance_id")
    return hid, inst if isinstance(inst, str) else None


def remote_hub_id(hub: str, *, runner=subprocess.run, hubs_file: Path | None = None,
                  use_cache: bool = True) -> tuple[str, str]:
    """(hub_id, address) for a `--hub` value (a hubs.toml profile name or an
    address). Raises AddressError naming exactly what is missing."""
    from . import termlink_transport as tt
    profiles, err = tt.hub_profiles(hub, hubs_file)
    path = Path(hubs_file) if hubs_file else tt.hubs_toml_path()
    gap = tt._credential_gap(hub, profiles, err, path)
    if gap:
        raise AddressError(
            f"cannot address a recipient on hub {hub}: no usable credential "
            f"({gap[0].split(': ', 1)[-1]})")
    address = str(next((p.get("address") for p in profiles if p.get("name") == hub and p.get("address")),
                       None) or next((p.get("address") for p in profiles if p.get("address")), hub))

    data = load_peers()
    cached = data["hubs"].get(hub)
    if use_cache and cached and cached.get("address") == address and cached.get("hub_id"):
        return cached["hub_id"], address

    # T-3873: the hub states its own id over an AUTHENTICATED call (TermLink
    # T-3345: `remote ping --json` → hub_id, hub_instance_id). Read it; never
    # derive it — hub_id stops being the fingerprint prefix once canonical-id
    # minting lands. The fingerprint stays only as the warned fallback for hubs
    # that return no hub_id.
    auth_id, auth_inst = _authenticated_hub_id(hub, runner)

    try:
        proc = runner([_binary(), "hub", "probe", address, "--json"],
                      capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        raise AddressError(f"hub {hub} ({address}) unreachable, its hub id unread: {exc}") from exc
    try:
        live = _fingerprint_hex(json.loads(proc.stdout or "{}").get("fingerprint"))
    except (json.JSONDecodeError, AttributeError):
        live = None
    if proc.returncode != 0 or not live:
        raise AddressError(f"hub {hub} ({address}): hub id unread — `termlink hub probe "
                           f"{address} --json` reported no certificate fingerprint")
    pinned = _tofu_pin(address, runner)
    if pinned and pinned != live:
        raise AddressError(
            f"hub {hub} ({address}) presents certificate {live[:16]} but termlink's TOFU pin "
            f"is {pinned[:16]} — refusing to address it (`termlink tofu verify {address}`)")
    if auth_id:
        # The instance the authenticated call reached must be the certificate
        # we were shown; a disagreement is never resolved by picking one.
        inst = _fingerprint_hex(auth_inst) if auth_inst else None
        if inst and inst != live:
            raise AddressError(
                f"hub {hub} ({address}): authenticated hub_instance_id {inst[:16]} does not "
                f"match the certificate it presents ({live[:16]}) — refusing to address it")
        hid, source = auth_id, "authenticated"
    else:
        hid, source = live[:circuit.HUB_ID_LEN], "fingerprint"
        print(f"fw sidecar: WARNING: hub {hub} returned no authenticated hub_id (TermLink "
              f"older than T-3345?); using its certificate fingerprint prefix {hid}",
              file=sys.stderr)
    data["hubs"][hub] = {"hub_id": hid, "address": address, "source": source,
                         "tofu_pinned": bool(pinned), "read_at": _now()}
    try:
        _save_peers(data)
    except OSError:
        pass
    return hid, address


def profile_for_hub_id(hid: str, *, runner=subprocess.run,
                       hubs_file: Path | None = None) -> str | None:
    """The hubs.toml profile that reaches hub `hid`. None = no profile does.

    Cached ids first; then each credentialed profile is read once. A profile
    pointing at our own hub is never returned for our own id (local = no --hub).
    """
    import tomllib
    from . import termlink_transport as tt
    for name, row in load_peers()["hubs"].items():
        if row.get("hub_id") == hid:
            return name
    path = Path(hubs_file) if hubs_file else tt.hubs_toml_path()
    try:
        names = list((tomllib.loads(path.read_text(encoding="utf-8")).get("hubs") or {}).keys())
    except (OSError, tomllib.TOMLDecodeError):
        return None
    for name in names:
        try:
            got, _ = remote_hub_id(name, runner=runner, hubs_file=hubs_file, use_cache=False)
        except AddressError:
            continue
        if got == hid:
            return name
    return None


def hub_arg_for(hid: str, *, runner=subprocess.run, hubs_file: Path | None = None) -> str | None:
    """`--hub` for a topic on hub `hid`: None for our own hub, else the profile.
    Raises AddressError when no profile reaches it."""
    if hid == own_hub_id():
        return None
    prof = profile_for_hub_id(hid, runner=runner, hubs_file=hubs_file)
    if not prof:
        raise AddressError(
            f"no termlink hub profile reaches hub {hid} — add one with "
            f"`termlink remote profile add <name> <host:port> --secret-file <path>` "
            f"(the hub's id is the first 16 hex of its certificate fingerprint)")
    return prof


# ── resolving a send ────────────────────────────────────────────────────────

def _subagent_evidence(name: str, runner) -> str | None:
    """Why `name` is a sub-agent of this agent, or None.

    A sub-agent's own sidecar creates `inbox:<our hub>/<our project>/<name>`
    on our hub (T-3803 `ensure_inbox_topic`); a registered receiver under that
    name is evidence too (lifecycle registry)."""
    from . import inbox, lifecycle
    topic = circuit.topic_for_circuit("/".join([own_hub_id(), circuit.project_id(), name]))
    try:
        present, _ = inbox.topic_present(topic, runner=runner)
    except Exception:
        present = False
    if present:
        return f"its inbox {topic} exists on this hub"
    try:
        if lifecycle.lookup(name) is not None:
            return "a receiver is registered under that name"
    except Exception:
        pass
    return None


def _project_inboxes_on(hub: str, hub_id: str, runner) -> list[str] | None:
    """Project names with an inbox on a remote hub (`inbox:<hub_id>/<project>`,
    no deeper segment), or None when the hub could not be asked (T-3899)."""
    from . import inbox
    prefix = f"inbox:{hub_id}/"
    argv = [inbox._binary(), "channel", "list", "--prefix", prefix, "--json", "--hub", hub]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=15)
        if proc.returncode != 0:
            return None
        names = [t.get("name") or "" for t in json.loads(proc.stdout or "{}").get("topics", [])]
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, AttributeError):
        return None
    return sorted({n[len(prefix):] for n in names
                   if n.startswith(prefix) and n[len(prefix):] and "/" not in n[len(prefix):]})


def _require_remote_inbox(name: str, hub: str, hub_id: str, runner) -> None:
    """T-3899: a bare name sent to a remote hub is a PROJECT there only if its
    inbox exists. Without this check the send's `--ensure-topic` created
    `inbox:<hub_id>/<name>` for a project that does not exist and reported it
    delivered (ring20-dashboard 2026-10-05: `--to ring20-manager` — a hub
    profile name — landed in a topic nobody reads; the project is
    proxmox-ring20-management). Refuse instead, naming what does exist."""
    from . import inbox
    topic = circuit.topic_for_circuit(f"{hub_id}/{name}")
    present, why = inbox.topic_present(topic, runner=runner, hub=hub)
    if present is True:
        return
    if present is None:
        raise AddressError(
            f"cannot verify that {topic} exists on hub {hub} ({why}); nothing posted. "
            f"Address it by explicit circuit, --to {hub_id}/<project>, once you know its inbox")
    known = _project_inboxes_on(hub, hub_id, runner)
    listed = ", ".join(known) if known else "none could be listed"
    raise AddressError(
        f"no inbox {topic} on hub {hub} ({hub_id}): {name!r} is not a project there "
        f"(a hub profile name is not a project name). Project inboxes on that hub: "
        f"{listed}. Use --to {hub_id}/<project>; nothing posted")


def nickname_candidates(name: str) -> list[str]:
    """T-5150: peer-directory names that ``name`` is a nickname of: the part after a numeric
    project prefix (``termlink`` → ``010-termlink``) or a whole hyphen-separated part
    (``ring20`` → ``ring20-dashboard``). Case-insensitive; never ``name`` itself."""
    n = (name or "").strip().lower()
    if not n:
        return []
    out = []
    for peer_name in sorted(load_peers()["peers"]):
        p = peer_name.lower()
        if p == n:
            continue
        parts = p.split("-")
        after_number = p.split("-", 1)[1] if parts[0].isdigit() and "-" in p else None
        if n == after_number or n in parts:
            out.append(peer_name)
    return out


def resolve(to: str, *, hub: str | None = None, level: str = "auto",
            runner=subprocess.run, hubs_file: Path | None = None) -> dict:
    """Where a `--to` goes: {circuit, topic, hub (None = local), how}.

    Raises AddressError (refuse, post nothing) when the recipient's hub cannot
    be established, or when a bare name has no evidence of being our sub-agent.
    """
    raw = strip_host((to or "").strip())
    if not raw:
        raise AddressError("empty recipient")
    own = own_hub_id()
    hub_id = None
    if hub:
        hub_id, _ = remote_hub_id(hub, runner=runner, hubs_file=hubs_file)
    remote = bool(hub_id and hub_id != own)

    def out(cid: str, hub_arg: str | None, how: str) -> dict:
        return {"circuit": cid, "topic": circuit.topic_for_circuit(cid),
                "hub": hub_arg, "how": how}

    # 1. an explicit circuit
    if "/" in raw:
        named = circuit.parse_circuit(raw).get("hub")
        if not named:
            raise AddressError(f"--to {raw} carries no hub segment")
        if hub:
            if named != hub_id:
                raise AddressError(
                    f"--to {raw} names hub {named}, but --hub {hub} is hub {hub_id} — "
                    "the topic would be created where its owner never reads")
            return out(raw, hub if remote else None, f"explicit circuit on hub {hub_id}")
        return out(raw, hub_arg_for(named, runner=runner, hubs_file=hubs_file),
                   f"explicit circuit on hub {named}")

    name = raw
    known = peer(name)

    # 2. a remote hub was named: the recipient lives there, never under us
    if remote:
        if known and known.get("hub_id") == hub_id:
            return out(known["circuit"], hub, f"peer directory (hub {hub_id})")
        if level == "agent":
            raise AddressError(
                f"{name} as an AGENT on hub {hub} needs its project: --to "
                f"{hub_id}/<project>/{name}")
        _require_remote_inbox(name, hub, hub_id, runner)
        return out(f"{hub_id}/{name}", hub, f"project address on hub {hub} ({hub_id}), inbox present")

    # 3. our own hub (no --hub, or --hub resolving to ourselves)
    hub_arg = hub if hub else None
    if known:
        if known.get("hub_id") == own:
            return out(known["circuit"], hub_arg, "peer directory (this hub)")
        if not hub:
            return out(known["circuit"],
                       hub_arg_for(known["hub_id"], runner=runner, hubs_file=hubs_file),
                       f"peer directory (hub {known['hub_id']})")
    # T-5150 (010 T-3798): a nickname of a known peer (`termlink` for 010-termlink) is
    # refused, naming the peer. It must run before is_project_id: that treats a sibling
    # checkout DIRECTORY as a project, and 010's checkout is /opt/termlink, so `--to
    # termlink` became inbox:<hub>/termlink, which nobody reads (54 consults sat there).
    # The hub's "inbox was fetched" evidence below is weak too (a peek counts, T-5149).
    # A numbered NNN-name id, our own id, or an explicit --level keeps its meaning.
    if (level == "auto" and name != circuit.project_id()
            and not circuit._PROJECT_ID_RE.match(name)):
        nick = nickname_candidates(name)
        if nick:
            raise AddressError(
                f"recipient {name!r} is not a project or peer; did you mean "
                + " or ".join(nick) + f"? Send --to {nick[0]} (peer directory: {peers_path()})")
    # T-5548 (010 T-3903 finding 1): the numbering alone is no evidence that a project
    # lives on THIS hub. `150-skills-manager`, before its peer entry was learned, matched
    # it and every send landed in inbox:<own>/150-skills-manager, reported sent, read by
    # nobody. A numbered id resolves here only when it is us or a sibling checkout on
    # this host; anything else must come from the peer directory or an explicit address.
    if (level == "auto" and circuit._PROJECT_ID_RE.match(name)
            and name != circuit.project_id() and not circuit.is_sibling_project(name)):
        raise AddressError(
            f"recipient {name!r} is a numbered project id, but not in the peer directory "
            f"({peers_path()}) and not a project checkout on this host, so its hub is "
            f"unknown; nothing posted. Learn the peer first (any message it sends us "
            f"records its address there), or address it as --hub <profile> "
            f"for the hub it lives on, --to <hubid>/{name}, or --level project if it "
            f"really is a project on this hub" + _close_peers_hint(name))
    if level == "project" or (level == "auto" and circuit.is_project_id(name)):
        return out(f"{own}/{name}", hub_arg, "project address on this hub")
    if level == "agent":
        return out(f"{own}/{circuit.project_id()}/{name}", hub_arg,
                   "sub-agent of this agent (--level agent)")
    why = _subagent_evidence(name, runner)
    if why:
        return out(f"{own}/{circuit.project_id()}/{name}", hub_arg, f"sub-agent: {why}")
    # T-5427 (AEF-ontology-agent RCA): the T-4529 route that accepted a bare name
    # here because `inbox:<own>/<name>` had been fetched after its last write is
    # gone. The hub counts any fetch as a read, a peek or a host-wide scan included
    # (T-5149), so a nickname nobody reads passed: three consults to
    # `proxmox-ring20-management` were stored on our own hub, reported delivered,
    # and never read. An unnumbered project on this hub is now a deliberate choice.
    raise AddressError(
        f"recipient {name!r} is not resolvable: not a project id on this hub, not in "
        f"the peer directory ({peers_path()}), and not a sub-agent of this agent "
        f"(no inbox:{own}/{circuit.project_id()}/{name} on this hub). Address it as "
        f"--to <hubid>/{name}, or --hub <profile> for a peer on another hub, "
        f"--level project if it IS a project on this hub outside the numbering, or "
        f"--level agent if it IS your sub-agent" + _close_peers_hint(name))


def _close_peers_hint(name: str) -> str:
    """T-5150: name the closest peers in the general refusal, when there are any.

    T-5170: compare against each peer's id AND its nickname (the part after a numeric prefix,
    `termlink` for `010-termlink`) and this project's declared inbox aliases, so a typo of a
    nickname (`termlnk`) still finds its peer. The hint always names the real address."""
    import difflib
    target: dict[str, str] = {}          # comparable name (lower) -> address to suggest
    for peer in sorted(load_peers()["peers"]):
        p = peer.lower()
        target.setdefault(p, peer)
        head, _, rest = p.partition("-")
        if head.isdigit() and rest:
            target.setdefault(rest, peer)
    try:
        from . import inbox
        own = circuit.project_id()
        for topic in inbox.alias_topics():
            target.setdefault(topic.rsplit("/", 1)[-1].lower(), own)
    except Exception:  # noqa: BLE001 — a hint must never break the refusal it decorates
        pass
    close = difflib.get_close_matches(name.lower(), list(target), n=6, cutoff=0.6)
    suggested: list[str] = []
    for c in close:
        if target[c] not in suggested:
            suggested.append(target[c])
    if not suggested:
        return ""
    return ". Closest peers: " + ", ".join(suggested[:3])


# ── T-4418: is anything reading an explicit circuit? ─────────────────────────
#
# ring20 (their T-2431): 14 consults went to `inbox:22c19fedafd73da2/ring20-manager`
# — a hub profile nickname, not a project — because step 1 above uses an explicit
# circuit verbatim and `--ensure-topic` then creates the topic. The hub reports per
# topic when it was last written and last fetched (`channel list --json` →
# `activity`); a topic nobody reads is written and never fetched. That, the peer
# directory and local receivers are the evidence below. A host-wide scanner that
# fetches every topic makes an orphan look read, so hub activity is the weakest
# of the three — it can only turn a refusal into a send, never the reverse.

#: A fetch older than this is no evidence that anything still reads the topic.
READ_WINDOW_MS = 7 * 86_400_000


def hub_inbox_topics(hub_id: str, hub: str | None, runner=None) -> list[dict] | None:
    """Every `inbox:<hub_id>/…` topic row on a hub (None = the hub could not be asked)."""
    runner = runner or subprocess.run
    argv = [_binary(), "channel", "list", "--prefix", f"{circuit.TOPIC_PREFIX}{hub_id}/", "--json"]
    if hub:
        argv += ["--hub", hub]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=15)
        if proc.returncode != 0:
            return None
        topics = json.loads(proc.stdout or "{}").get("topics")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, AttributeError):
        return None
    return [t for t in topics if isinstance(t, dict)] if isinstance(topics, list) else None


def _ms(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def topic_is_read(row: dict, now_ms: float | None = None) -> bool:
    """The hub says something fetched this topic after its last write, recently."""
    a = row.get("activity") or {}
    if a.get("unread_since_ms") is not None:
        return False
    fetch = _ms(a.get("last_data_fetch_ms")) or _ms(a.get("last_fetch_ms"))
    if fetch is None:
        return False
    write = _ms(a.get("last_write_ms"))
    if write is not None and fetch < write:
        return False
    now_ms = now_ms if now_ms is not None else datetime.now(timezone.utc).timestamp() * 1000
    return now_ms - fetch <= READ_WINDOW_MS


# T-5137 (010 T-3790): a reader that fetches on each operator prompt has not caught up
# after our own first post, yet it clearly exists. A fetch this recent counts as "a
# reader exists" even when it is older than the last write. Kept much shorter than
# READ_WINDOW_MS so a reader that went quiet days ago is still no evidence (T-4418).
ACTIVE_READER_WINDOW_MS = 86_400_000


def topic_has_active_reader(row: dict, now_ms: float | None = None) -> bool:
    """Something fetched this topic within ACTIVE_READER_WINDOW_MS, caught up or not."""
    a = row.get("activity") or {}
    fetch = _ms(a.get("last_data_fetch_ms")) or _ms(a.get("last_fetch_ms"))
    if fetch is None:
        return False
    now_ms = now_ms if now_ms is not None else datetime.now(timezone.utc).timestamp() * 1000
    return now_ms - fetch <= ACTIVE_READER_WINDOW_MS


def topic_is_unread(row: dict) -> bool:
    """The hub holds posts in this topic that nothing fetched after they were written."""
    a = row.get("activity") or {}
    return bool(row.get("count")) and a.get("unread_since_ms") is not None


def _local_read_evidence(cid: str) -> str | None:
    """Why a circuit on OUR hub is read, from this host alone (no hub call)."""
    from . import inbox, lifecycle
    parts = circuit.parse_circuit(cid)
    if parts.get("hub") != own_hub_id():
        return None
    if circuit.topic_for_circuit(cid) in inbox.read_topics():
        return "it is this agent's own inbox"
    name = circuit_name(cid)
    try:
        if name and lifecycle.lookup(name) is not None:
            return "a receiver is registered on this host under that name"
    except Exception:
        pass
    if not parts.get("agent") and not parts.get("session") and circuit.is_project_id(name or ""):
        return "a project inbox on this hub (this project, a sibling project, or fleet NNN-name)"
    return None


def explicit_circuit_evidence(cid: str, hub: str | None, *, runner=None,
                              now_ms: float | None = None) -> dict:
    """What says an explicit `--to <circuit>` is read (T-4418).

    {known: why | None, known_circuits: [...], candidates: [...], hub_unreadable: bool}
    `known_circuits` are peer-directory entries the send contradicts: the same name
    at another circuit, and — when the target has no evidence — the peers on that hub.
    `candidates` are what the refusal names: those peers plus read project inboxes."""
    cid = strip_host(cid)
    hid = circuit.parse_circuit(cid).get("hub") or ""
    name = circuit_name(cid)
    peers = load_peers()["peers"]
    known_circuits = []
    same = peers.get(name) if name else None
    if same and same.get("circuit") and same["circuit"] != cid:
        known_circuits.append(f"{name} -> {same['circuit']}")
    on_hub = sorted((n, p["circuit"]) for n, p in peers.items()
                    if p.get("hub_id") == hid and p.get("circuit") and p["circuit"] != cid)
    out = {"known": None, "known_circuits": known_circuits, "candidates": [],
           "hub_unreadable": False}
    if any(p.get("circuit") == cid for p in peers.values()):
        out["known"] = "peer directory"
        return out
    local = _local_read_evidence(cid)
    if local:
        out["known"] = local
        return out
    rows = hub_inbox_topics(hid, hub, runner)
    if rows is None:
        out["hub_unreadable"] = True
        rows = []
    topic = circuit.topic_for_circuit(cid)
    row = next((r for r in rows if r.get("name") == topic), None)
    if row is not None and topic_is_read(row, now_ms):
        out["known"] = "the hub reports the topic read (fetched since its last post)"
        return out
    if row is not None and topic_has_active_reader(row, now_ms):
        out["known"] = ("the hub reports a reader on this topic within the last day; it has "
                        "not fetched since the last post, so this message queues unread until "
                        "it does")
        out["queued_unread"] = True
        return out
    prefix = f"{circuit.TOPIC_PREFIX}{hid}/"
    read = sorted(r["name"][len(circuit.TOPIC_PREFIX):] for r in rows
                  if str(r.get("name", "")).startswith(prefix) and r["name"] != topic
                  and "/" not in r["name"][len(prefix):] and topic_is_read(r, now_ms))
    out["known_circuits"] += [f"{n} -> {c}" for n, c in on_hub]
    out["candidates"] = list(dict.fromkeys([c for _, c in on_hub] + read))
    return out


def orphan_inboxes(*, runner=None) -> list[dict] | None:
    """Project-level inboxes on OUR hub that hold unread posts and that no known
    reader owns (T-4418): not ours, not a project (this one, a sibling, fleet
    NNN-name), not a peer-directory circuit. Mail posted to a nickname lands here
    and waits for ever. None = the hub could not be asked."""
    from . import inbox
    own = own_hub_id()
    rows = hub_inbox_topics(own, None, runner)
    if rows is None:
        return None
    mine = set(inbox.read_topics())
    peer_circuits = {p.get("circuit") for p in load_peers()["peers"].values()}
    prefix = f"{circuit.TOPIC_PREFIX}{own}/"
    own_project = f"{prefix}{circuit.project_id()}"
    cursors = inbox.load_state().get("topics", {})
    out = []
    for r in rows:
        topic = str(r.get("name") or "")
        rest = topic[len(prefix):] if topic.startswith(prefix) else ""
        if not rest or "/" in rest or topic in mine or f"{own}/{rest}" in peer_circuits:
            continue
        if topic == own_project:
            # T-4530: our own project address, and this session reads another
            # topic (a session- or agent-scoped circuit). Judged by our cursor:
            # the hub's unread_since_ms is cleared by any fetch, a peek included.
            latest, count = r.get("latest_offset"), r.get("count") or 0
            cur = (cursors.get(topic) or {}).get("cursor", 0)
            unread = max(0, min(count, latest + 1 - cur)) if isinstance(latest, int) else 0
            if unread:
                out.append({"topic": topic, "count": unread, "own_project": True,
                            "read_topic": inbox.inbox_topic(),
                            "last_writer": (r.get("activity") or {}).get("last_writer")})
            continue
        # T-5149 (010 T-3798): a peer's nickname is judged even when is_project_id accepts
        # it — that counts a sibling checkout directory as a project, and 010's checkout
        # here is /opt/termlink, so inbox:<hub>/termlink (54 consults) was never looked at.
        if circuit.is_project_id(rest) and not nickname_candidates(rest):
            continue
        a = r.get("activity") or {}
        latest = r.get("latest_offset")
        if isinstance(latest, int):
            # Judged by OUR acknowledgement, not the hub's unread_since_ms: any fetch clears
            # that, a peek included, and a session-start scan peeks every inbox.
            acked = orphan_acks().get(topic)
            first_unacked = (acked + 1) if isinstance(acked, int) else 0
            unacked = max(0, min(r.get("count") or 0, latest + 1 - first_unacked))
            if not unacked:
                continue
            count = unacked
        else:
            if not topic_is_unread(r):
                continue
            count = r.get("count")
        # T-5296 (010 msg 13d7f876): another project's reader is invisible to the
        # checks above; ask the hub who reads the topic before calling it an orphan.
        state, detail = inbox.inbox_readers(topic, runner=runner)
        if state == "read":
            continue
        row = {"topic": topic, "count": count,
               "unread_since_ms": a.get("unread_since_ms"),
               "last_writer": a.get("last_writer"),
               "nickname_of": nickname_candidates(rest),
               # T-5418: a topic named like THIS project (its id, or the id without the
               # numeric prefix — what peers derive from the repo name) is mail to us.
               "own_nickname": rest.lower() in own_nicknames()}
        if row["own_nickname"]:
            acked = orphan_acks().get(topic)
            row["first_unacked"] = (acked + 1) if isinstance(acked, int) else 0
        if state == "unknown":
            row["readers_checked"] = False
            row["readers_reason"] = detail
        out.append(row)
    return out


def own_nicknames() -> set:
    """T-5418: names peers use for THIS project — its id and the id without the numeric
    prefix (999-Agentic-Engineering-Framework -> agentic-engineering-framework), lower-cased.
    Aliases already read (SIDECAR_INBOX_ALIASES) never reach the orphan check."""
    try:
        pid = circuit.project_id()
    except Exception:
        return set()
    names = {pid.lower()}
    m = circuit._PROJECT_ID_RE.match(pid)
    if m and pid[m.end():]:
        names.add(pid[m.end():].lower())
    return {n for n in names if n}


def topic_senders(topic: str, first_offset: int = 0, limit: int = 5, *, reader=None,
                  now_ms: int | None = None) -> list[dict] | None:
    """T-5418: the latest `limit` posts on `topic` from `first_offset`: sender, conversation,
    age in seconds. None when the topic could not be read. Read-only (no cursor moves)."""
    from . import inbox
    read = reader or inbox.default_reader
    env = read(topic, first_offset, 200)
    if not isinstance(env, list):
        return None
    now_ms = now_ms if now_ms is not None else int(datetime.now(timezone.utc).timestamp() * 1000)
    out = []
    for e in env:
        md = e.get("metadata") or {}
        ts = e.get("ts") or e.get("timestamp")
        out.append({"from": md.get("from_project") or md.get("from_agent") or "?",
                    "conversation": md.get("conversation_id") or "-",
                    "age_s": max(0, (now_ms - int(ts)) // 1000) if isinstance(ts, (int, float)) else None})
    return out[-limit:]


def _orphan_acks_path() -> Path:
    from . import outbox
    return outbox._root() / ".context" / "sidecar" / "orphan-acks.json"


def orphan_acks() -> dict:
    """T-5149: {topic: last acknowledged offset} for orphan inboxes this project dealt with."""
    try:
        data = json.loads(_orphan_acks_path().read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, int)}
    except (OSError, ValueError, AttributeError):
        return {}


def ack_orphan_inbox(topic: str, *, runner=None) -> int | None:
    """Record ``topic``'s current latest offset as dealt with. Returns it, or None when the
    hub could not be asked or does not list the topic."""
    rows = hub_inbox_topics(own_hub_id(), None, runner)
    row = next((r for r in rows or [] if r.get("name") == topic), None)
    latest = (row or {}).get("latest_offset")
    if not isinstance(latest, int):
        return None
    acks = orphan_acks()
    acks[topic] = latest
    p = _orphan_acks_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(acks, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return latest
