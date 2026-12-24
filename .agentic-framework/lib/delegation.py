#!/usr/bin/env python3
"""Reviewer-closeable delegation — criterion classifier and corpus surface (T-3445).

Mechanism for D-626 (operator ruling 2026-09-23, verbatim: *"if it is not high
risk, agent can use the reviewer agent which is critical for review and with a
positive outcome close it"*).

The ruling already existed; nothing reached it. Every deterministic Human
criterion in this corpus is written `[REVIEW]`, `[REVIEW]` means "human only",
so the delegation the operator granted classified zero criteria as delegable
(832's measurement over 342 open criteria: REVIEWER-CLOSEABLE 0, OPERATOR-ONLY
212). This module is the missing predicate: it says, per criterion, whether the
agent may take it.

WHAT THIS IS NOT. It does not change what the reviewer checks, and it does not
weaken a risk class. Three classes stay human — always, with no bypass flag in
this module: tier0-or-bypass, act-in-the-world, sovereignty-field. (T-5482: act-in-the-world
is the secret/external-account family; an act whose outcome is observable read-only is
`act-outcome-observable` and reviewer-judged.)

T-3557 (GO 2026-09-30, IW-1/IW-5) changed the tie-break: "deterministic" is no
longer the delegation test. render-surface, taste, inception-decision and
unclassified route to REVIEWER-JUDGES — an independent agent reviewer judges
them and may escalate to the human. This module only ROUTES and REPORTS; it
never ticks or closes a criterion because of that bucket (T-3579, T-3580).

REUSE, NOT REBUILD. The vocabularies are imported from the reviewer's own
detectors so there is exactly one definition of each:

  * `_HUMAN_AC_TASTE_RE`      — T-1947 prose vocabulary  → class `taste`
  * `_HUMAN_AC_MECHANICAL_RE` — T-1896/T-1897 grep-able  → class `deterministic`
  * `_HUMAN_AC_STRATEGIC_RE`  — decide/approve/sign-off  → suppresses deterministic
  * `_AGENT_AS_SUBJECT_RE` + `_HUMAN_SUBJECT_RE` + `_AUDIENCE_OPT_OUT_RE`
                              — T-2147 audience axis     → class `agent-self`
  * `RENDER_SURFACE_PATTERNS` — read out of lib/render_surface.sh (T-1766), the
                                single source of truth its own header insists on

The deterministic gate is deliberately the SAME shape as
`static_scan.detect_human_ac_mechanical_signal`: strategic-free title,
taste-free title, an `**Expected:**` clause that exists, is taste-free, and
carries a mechanical signal. A criterion with no Expected clause is not
deterministic — it is `unclassified`, and unclassified is human.
"""

from __future__ import annotations

import functools
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

_HERE = Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))

from lib.reviewer.static_scan import (  # noqa: E402
    _AC_LINE_RE,
    _AGENT_AS_SUBJECT_RE,
    _AUDIENCE_OPT_OUT_RE,
    _HUMAN_AC_MECHANICAL_RE,
    _HUMAN_AC_STRATEGIC_RE,
    _HUMAN_AC_TASTE_RE,
    _HUMAN_SUBJECT_RE,
)

RULING = "D-626"

# ── Class taxonomy ───────────────────────────────────────────────────────────
#
# Seven criterion classes named by the task spec, plus `agent-self` (the T-2143
# audience axis, which AC 4's three-way roll-up needs) and `unclassified` (the
# tie-break sink). Every class maps to exactly one delegation class.
#
# 832's predicate uses the same three delegation classes with sub-reasons. Ours
# adds `render-surface` (their corpus has no P-013 gate) and drops `owner-human`
# as a reason — ownership is the thing delegation CHANGES, so using it as a
# reason to refuse delegation would make the verb unable to ever fire.

REVIEWER_CLOSEABLE = "REVIEWER-CLOSEABLE"
# T-3557 (IW-1/IW-2/IW-5): an independent agent reviewer judges the criterion
# and may escalate it to the human. Distinct from REVIEWER_CLOSEABLE (a static
# scan settles it) and from OPERATOR_ONLY (risk: only the human may answer).
# Routing and reporting only — nothing in this module closes or ticks a
# criterion because it lands here; closing needs an independent verdict
# (T-3579, T-3580).
REVIEWER_JUDGES = "REVIEWER-JUDGES"
AGENT_SELF = "AGENT-SELF"
OPERATOR_ONLY = "OPERATOR-ONLY"

# Report order; every counter dict is built from this so a new bucket cannot be
# added to the map and forgotten by a reader.
DELEGATION_CLASSES = (REVIEWER_CLOSEABLE, REVIEWER_JUDGES, AGENT_SELF, OPERATOR_ONLY)

# THE one encoding of class -> routing. Every reader imports it (T-3557).
CLASS_TO_DELEGATION = {
    # T-4916 (operator 2026-10-30, "b"): deterministic criteria are reviewer-judged too —
    # one class, one close path. They used to convert to `[REVIEWER]` Agent criteria for
    # the T-1985 auto-tick, which T-4778 narrowed to named scanner checks; converted
    # criteria then had no close path at all (ring20-dashboard, ~153 criteria).
    "deterministic": REVIEWER_JUDGES,
    "agent-self": AGENT_SELF,
    "taste": REVIEWER_JUDGES,
    "inception-decision": REVIEWER_JUDGES,
    "render-surface": REVIEWER_JUDGES,
    "unclassified": REVIEWER_JUDGES,
    "act-in-the-world": OPERATOR_ONLY,
    # T-5482 (T-5481 GO, option B): an act whose OUTCOME a read-only command can observe.
    # The reviewer never performs it; green needs command evidence of the outcome.
    "act-outcome-observable": REVIEWER_JUDGES,
    "tier0-or-bypass": OPERATOR_ONLY,
    "sovereignty-field": OPERATOR_ONLY,
    # T-4359 (GitHub #102): the author said so, in any language.
    "operator-marked": OPERATOR_ONLY,
}

# T-4359 (GitHub #102): the risk classes below are found only through ENGLISH
# regexes, so a criterion written in another language ("publiceren naar productie")
# matched none of them and went to an AI reviewer: the carve-out failed open.
# An `[OPERATOR]` tag at the start of the criterion (alone or beside another
# prefix) pins it OPERATOR-ONLY before any keyword test, whatever the language.
_OPERATOR_MARK_RE = re.compile(r"^\s*(?:\[[A-Za-z-]+\]\s*)*\[OPERATOR\]", re.IGNORECASE)

# Nothing converts any more (T-4916): every delegable class stays under `### Human` and
# closes on an independent recorded verdict (`fw reviewer judge`). Criteria an earlier
# delegation DID convert go back with `fw task delegate T-XXX --reroute-converted`.
# `agent-self` is a ROUTING defect (the criterion should never have been a Human
# criterion at all — T-2143); fixing it is an author-time edit, not an act of
# delegation, so this verb reports it and leaves it alone.
CONVERTIBLE_CLASSES: frozenset = frozenset()

# The risk classes: the only ones that stay human (T-3557 IW-1/IW-5).
CARVE_OUTS = (
    "act-in-the-world",
    "tier0-or-bypass",
    "sovereignty-field",
)

# ── Carve-out vocabularies ───────────────────────────────────────────────────

# Tier 0 approvals and every logged-bypass mechanism. A criterion that asks the
# operator to approve a Tier 0 action or to wave a gate through is the single
# thing the enforcement tiers exist to keep in human hands.
_TIER0_OR_BYPASS_RE = re.compile(
    r"""(?ix)
    (
        \btier[\s-]?0\b                      |
        \bfw\s+tier0\b                       |
        --force\b                            |
        --skip-[a-z-]+                       |
        \bFW_ALLOW_[A-Z0-9_]+                |
        \bFW_SKIP_[A-Z0-9_]+                 |
        --no-verify\b                        |
        \bforce[- ]push\b                    |
        \bhard\s+reset\b                     |
        \bbypass\s+(the\s+)?gate\b           |
        \bgate\s+bypass\b
    )
    """
)

# Sovereignty fields: the writes whose whole point is that a human made them.
# `fw bvp confirm`, arc close / driver approval / abandon, and any ownership
# change. Delegating one of these would delegate the sovereignty boundary
# itself.
_SOVEREIGNTY_FIELD_RE = re.compile(
    r"""(?ix)
    (
        \bbvp\s+confirm\b                        |
        \bbvp_scores\b                           |
        \barc\s+close\b                          |
        \bclose\s+the\s+arc\b                    |
        \barc\s+approve-driver\b                 |
        \barc\s+abandon\b                        |
        \barc\s+remove-driver\b                  |
        \barc\s+set-scoped-weight\b              |
        \bapprove\s+(the\s+)?(proposed\s+)?driver\b |
        \bscoped[\s-]driver\b                    |
        \bchange\s+(the\s+)?owner(ship)?\b       |
        \bowner:\s*(human|agent)\b               |
        \breassign\s+ownership\b                 |
        \bsovereign(ty)?\b
    )
    """
)

# Inception go/no-go. Task-level `workflow_type: inception` is checked
# separately (see `classify`); this catches the criterion-level phrasing on a
# non-inception task.
_INCEPTION_DECISION_RE = re.compile(
    r"""(?ix)
    (
        \bgo\s*/\s*no-?go\b                  |
        \bno-?go\b                           |
        \bfw\s+inception\s+decide\b          |
        \binception\s+decision\b             |
        \bGO\s+or\s+NO-GO\b                  |
        \brecommendation:\s*(GO|NO-GO|DEFER)\b
    )
    """
)

# Act-in-the-world: an effect outside this repository. T-5482 (T-5481 GO, option B, operator
# 2026-12-03: "We don't do rubber stamping anymore") splits the old single vocabulary in two.
# The UNION of the two regexes below is exactly the pre-T-5482 `_ACT_IN_THE_WORLD_RE`; nothing
# was added or broadened, every alternative was moved to one side.
#
#   _ACT_SECRET_ACCOUNT_RE  -> `act-in-the-world` (OPERATOR-ONLY, unchanged): acts bound to a
#       secret or to an account/entity at another service. Their outcome cannot be observed
#       without the secret, and a false green here is the T-3456 danger (a login "verified" by
#       a scanner that cannot see logins).
#   _ACT_OBSERVABLE_RE      -> `act-outcome-observable` (REVIEWER-JUDGES): every other act.
#       Once done, a read-only command can see its outcome (a package installed, a page that
#       answers, a tag on the remote, a cron entry on this host). The reviewer never performs
#       the act; the brief (lib/reviewer/judge_cli.py) demands read-only command evidence of
#       the outcome for green and amber when it is absent.
#
# A criterion that hits BOTH stays operator-only: `risk_hit` tests the secret family first,
# over the whole producer text, before the observable family is consulted.
_ACT_SECRET_ACCOUNT_RE = re.compile(
    r"""(?ix)
    (
        \bpay(ment|s)?\b                     |
        \binvoice\b                          |
        # ── T-3457: the operator's OWN credentials ──
        #
        # Measured, not hypothesised (T-3456): `[RUBBER-STAMP] pi /login
        # (Anthropic Pro)` classified `deterministic -> REVIEWER` purely on the
        # author's prefix. Converted, the T-1985 auto-tick rail could tick it
        # satisfied when nobody had logged in — a false green on the operator's
        # own account, produced by a scanner that cannot observe a login at all.
        #
        # Scoped to the ACT, not the noun: `\btoken\b` alone would swallow every
        # criterion mentioning token budgets. Each alternative needs a verb or a
        # command shape.
        \blog\s?in(s|ged|ging)?\b                                   |
        \bsign\s?in\b                                               |
        \bsign\s+in\s+to\b                                          |
        /login\b                                                    |
        \bauth(enticate|orise|orize)(s|d|ing)?\b                    |
        \b\w+\s+auth\s+login\b                                      |
        \benter\s+(your\s+)?(password|passphrase|api[- ]?key|token|credential) |
        \bpaste\s+(your\s+)?(api[- ]?key|token|secret)              |
        \b2fa\b | \bmfa\b | \bone-time\s+code\b                     |
        \bssh\s+key\b | \bgpg\s+key\b                                |
        # ── T-4901(b): creating, removing or changing a REAL entity at a service ──
        #
        # ring20-dashboard's T-510, "Add client on live :5000 succeeds", creates a
        # real WireGuard client: an account-like entity at a service. Kept whole on
        # the operator side by T-5482 (client, user, account, peer, certificate,
        # VM, container, DNS record, subscription …).
        \b(add|adds|added|adding|create|creates|created|creating|delete|deletes|deleted|deleting|
           remove|removes|removed|removing|revoke|revokes|revoked|revoking|rotate|rotates|rotated|rotating|
           provision|provisions|provisioned|provisioning|register|registers|registered|registering)
           \s+(a\s+|an\s+|the\s+|new\s+|one\s+)?
           (client|user|account|peer|certificate|cert|vm|container|domain|dns\s+record|wireguard|vpn|mailbox|subscription)s?\b
    )
    """
)

_ACT_OBSERVABLE_RE = re.compile(
    r"""(?ix)
    (
        \bpublish(es|ed|ing)?\b              |
        \bdeploy(s|ed|ing|ment)?\b           |
        \brelease\s+(to|the)\b               |
        \btag-and-release\b                  |
        \bship\s+to\s+production\b           |
        \bproduction\b                       |
        \bsend(s|ing)?\s+(an?\s+)?(email|message|notification|dm|post) |
        \bpost(s|ed|ing)?\s+to\s+           |
        \bgit\s+push\b                       |
        \bpush\s+to\s+(origin|master|remote|production) |
        \bmerge\s+to\s+master\b              |
        \bdelete\s+(the\s+)?remote\b         |
        \bdrop\s+table\b                     |
        \bexternal\s+service\b               |
        \bcustomer(s|-facing)?\b             |
        # ── T-3457: software on the operator's host ──
        # `\binstall\b` alone matches "the installer writes X"; each alternative
        # needs a verb or a command shape, so `fw doctor reports the hook is
        # installed` stays deterministic while `install pi` does not.
        \b(re)?install(s|ed|ing)?\s+\S                              |
        \b(brew|apt|apt-get|yum|dnf|pacman|snap)\s+install\b        |
        \bnpm\s+(i|install)\s+-g\b                                  |
        \bpip\s+install\b                                           |
        \bcargo\s+install\b                                         |
        # ── T-4901(a): acting on a LIVE system ──
        \bon\s+(the\s+)?live\b                                      |
        \bin\s+(the\s+)?live\s+(system|service|server|site|environment|instance)\b |
        \blive\s+(:\d+|port\s+\d+|service|server|system|site|host|instance|environment|endpoint|dashboard|app)\b
    )
    """
)


# `[RUBBER-STAMP]` / `[REVIEWER]` prefixes: the author has already declared the
# criterion mechanical. CLAUDE.md's own conversion rules say both SHOULD be
# Agent criteria; a Human criterion carrying either prefix is a conversion that
# never happened.
_PREFIX_RE = re.compile(r"^\[(REVIEW|REVIEWER|RUBBER-STAMP)\]", re.IGNORECASE)
_EXPECTED_RE = re.compile(
    r"\*\*Expected:?\*\*\s*(.*?)(?=\n\s*\*\*(?:If\s+not|Steps|Why|Origin)|\Z)",
    re.DOTALL | re.IGNORECASE,
)


# ── Render surface (single source of truth: lib/render_surface.sh) ───────────


@functools.lru_cache(maxsize=8)
def _render_surface_patterns_cached(root: str) -> tuple[str, ...]:
    src = Path(root) / "lib" / "render_surface.sh"
    try:
        text = src.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    m = re.search(r"^RENDER_SURFACE_PATTERNS=\((.*?)^\)", text, re.MULTILINE | re.DOTALL)
    if not m:
        return ()
    return tuple(re.findall(r'"([^"]+)"', m.group(1)))


def render_surface_patterns(framework_root: Optional[Path] = None) -> list[str]:
    """Read RENDER_SURFACE_PATTERNS out of lib/render_surface.sh.

    Parsed rather than copied on purpose. That file's header says drift between
    consumers was the T-1764 root cause and names itself the single source of
    truth; a second hand-maintained copy here would be the same bug with a new
    file name. Returns [] when the file is unreadable — the caller then simply
    never classifies anything `render-surface`, which is a missed carve-out, so
    `classify` also accepts an explicit `render_surface` flag from the
    authoritative bash predicate.
    """
    root = Path(framework_root) if framework_root else _HERE.parent
    return list(_render_surface_patterns_cached(str(root)))


_PATH_TOKEN_RE = re.compile(
    r"(?:^|[\s`'\"(])((?:web|lib|bin|agents|tests|tools|prompts|policy|deploy|docs)"
    r"/[A-Za-z0-9_/.-]+\.(?:html|j2|css|js|py|md|yaml|yml|sh|bats|json|toml))"
)


def _fnmatch_any(path: str, patterns: Iterable[str]) -> bool:
    import fnmatch

    return any(fnmatch.fnmatch(path, p) for p in patterns)


def task_touches_render_surface_cheap(
    text: str, framework_root: Optional[Path] = None, meta: Optional[dict] = None
) -> bool:
    """Components + body path scan — the git-free half of the T-1766 predicate.

    `lib/render_surface.sh:task_touches_render_surface` runs `git log --all
    --grep` per task, which is right for ONE task at close time and far too slow
    for a corpus sweep (the surface report walks every active task on every
    `fw audit` and `fw doctor`). This is its documented FALLBACK leg, applied
    unconditionally. It over-reports (a task that only *discusses* web/ counts —
    L-435's false-positive class) and over-reporting pushes criteria toward
    OPERATOR-ONLY, which is the safe direction for an advisory count.

    `fw task delegate` does NOT use this: it calls the authoritative bash
    predicate, so the decision that actually converts a criterion is the same
    one the close gate will make.
    """
    patterns = render_surface_patterns(framework_root)
    if not patterns:
        return False
    fm = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    candidates: list[str] = []
    if meta is None:
        meta = frontmatter(text)
    comps = meta.get("components") or []
    if isinstance(comps, list):
        candidates += [str(c).strip() for c in comps if c]
    body = text[fm.end():] if fm else text
    candidates += _PATH_TOKEN_RE.findall(body)
    return any(_fnmatch_any(p, patterns) for p in candidates)


# ── Criterion parsing ────────────────────────────────────────────────────────

#: Lines the framework writes UNDER a criterion (lib/verdict_ledger.py: `_cite`,
#: `_route_to_operator`). Not the producer's text, so never classified (T-3853).
GENERATED_ANNOTATION_RE = re.compile(r"^\s*\*\*Reviewer (verdict|escalation)\b")
#: T-5528: the `**Restated:** …; was: <old title>` note `fw reviewer restatement accept` writes
#: (lib/reviewer/restatement_cli.py `restated_lines`). It quotes the title the operator
#: replaced, so classifying it kept a risk keyword the restatement removed firing. Skipped by
#: `producer_text` ONLY: it is deliberately not in GENERATED_ANNOTATION_RE, which
#: verdict_ledger.criterion_body shares, so the digest (and every verdict, ruling and mention
#: mark bound to it) and the text the reviewer is shown both keep the note.
RESTATED_NOTE_RE = re.compile(r"^\s*\*\*Restated:\*\*")
#: T-4929: evidence written under a criterion, and the criterion's own fields that end it.
EVIDENCE_START_RE = re.compile(r"^\s*\*\*Evidence\b", re.IGNORECASE)
CRITERION_FIELD_RE = re.compile(r"^\s*\*\*(Steps|Expected|If\s+not|Why|Origin)\b", re.IGNORECASE)


@dataclass
class Criterion:
    """One acceptance criterion, with the raw lines needed to move it verbatim."""

    index: int                      # 1-based, per subhead — matches the P-010 counter
    subhead: str                    # "Agent" / "Human" / "" when un-split
    title: str                      # checkbox line body, prefix included
    ticked: bool
    start: int                      # 0-based line index of the checkbox line
    end: int                        # 0-based line index AFTER the last body line
    lines: list[str] = field(default_factory=list)   # checkbox line + continuations

    @property
    def prefix(self) -> str:
        m = _PREFIX_RE.match(self.title.strip())
        return m.group(1).upper() if m else ""

    @property
    def body_text(self) -> str:
        return "\n".join(self.lines)

    @property
    def text_lines(self) -> list[str]:
        """`lines` with HTML comments (`<!-- … -->`, single- or multi-line) removed (T-5484).

        `lines` is the raw slice from this checkbox to the next criterion or subhead, so it
        includes a comment that sits after the criterion — the shipped template's `### Human`
        guidance, which mentions screenshots and .png and made plain criteria image evidence.
        A comment is not part of what the producer wrote. `lines` itself stays raw: moving a
        criterion verbatim and the verdict digest (`verdict_ledger.criterion_body`) read it."""
        return strip_html_comments(self.lines)

    @property
    def producer_text(self) -> str:
        """The criterion as its author wrote it: `body_text` minus framework annotations.

        T-3853: the classifier read the reviewer's escalation note as part of the
        criterion, so 'authorize' in the framework's own words made a layout check
        operator-only. Classify only what the producer wrote.

        T-4929 (ring20-dashboard): an `**Evidence…**` block an agent writes under a
        criterion is not the criterion either — 'POSTs to' in their evidence made a
        browser check act-in-the-world. It is skipped up to the criterion's next own
        field (Steps / Expected / If not / Why / Origin) or the end."""
        out, in_evidence = [], False
        for ln in self.text_lines:   # T-5484: never the HTML comments around it
            if EVIDENCE_START_RE.match(ln):
                in_evidence = True
                continue
            if in_evidence and CRITERION_FIELD_RE.match(ln):
                in_evidence = False
            if in_evidence or GENERATED_ANNOTATION_RE.match(ln) or RESTATED_NOTE_RE.match(ln):
                continue
            out.append(ln)
        return "\n".join(out)

    @property
    def expected(self) -> str:
        m = _EXPECTED_RE.search("\n".join(self.producer_text.split("\n")[1:]))
        return m.group(1).strip() if m else ""


#: The comment shape `_comment_mask` uses to find criteria; `strip_html_comments` uses the same
#: one, so a comment that hides a checkbox and a comment cut from a body are the same thing.
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def strip_html_comments(lines: list[str]) -> list[str]:
    """`lines` without HTML comments (T-5484). A line that held only comment is dropped; a line
    with text beside an inline comment keeps the text; lines without comments are unchanged.
    Line structure is kept: text after a multi-line comment's `-->` stays on its own line, so a
    field (`**Expected:**`) after a comment is never glued onto the line before it."""
    text = "\n".join(lines)
    if "<!--" not in text:
        return list(lines)
    out: list[str] = []
    pos = 0
    pieces: list[str] = []
    for m in _HTML_COMMENT_RE.finditer(text):
        pieces.append(text[pos:m.start()])
        # one marker per line the comment touched, so those lines can be dropped if left empty
        pieces.append("\0" + "\n\0" * m.group(0).count("\n"))
        pos = m.end()
    pieces.append(text[pos:])
    for ln in "".join(pieces).split("\n"):
        if "\0" in ln:
            ln = ln.replace("\0", "").rstrip()
            if not ln.strip():
                continue
        out.append(ln)
    return out


def _comment_mask(lines: list[str]) -> list[bool]:
    """Line indices falling inside an HTML comment.

    The shipped template's whole `### Human` block is a `<!-- … -->` block
    carrying worked examples that LOOK like criteria. Counting them is OBS-047
    (9+ closed tasks carry that false positive); a delegation verb that
    converted them would edit documentation into live criteria.
    """
    text = "\n".join(lines)
    mask = [False] * len(lines)
    for m in _HTML_COMMENT_RE.finditer(text):
        first = text.count("\n", 0, m.start())
        last = text.count("\n", 0, m.end())
        for i in range(first, min(last + 1, len(lines))):
            mask[i] = True
    return mask


_AC_HEADING_RE = re.compile(r"^## Acceptance Criteria[ \t]*$")
_L2_RE = re.compile(r"^## ")
_SUBHEAD_RE = re.compile(r"^#{3,}\s+(\S.*?)\s*$")


def ac_section_bounds(lines: list[str]) -> tuple[int, int]:
    """(start, end) line indices of the `## Acceptance Criteria` body.

    FIRST-WINS and anchored, matching `lib/section-extract.sh:extract_ac_section`
    — same policy, same reason (the heading is written once, near the top).
    Returns (-1, -1) when absent.
    """
    start = -1
    for i, line in enumerate(lines):
        if _AC_HEADING_RE.match(line):
            start = i + 1
            break
    if start < 0:
        return -1, -1
    for j in range(start, len(lines)):
        if _L2_RE.match(lines[j]):
            return start, j
    return start, len(lines)


def parse_criteria(text: str) -> list[Criterion]:
    """Every criterion under `## Acceptance Criteria`, with its full body.

    Indices restart at each subhead — the same counter `static_scan` and the
    P-010 gate use, so a reported AC#N here is the AC#N the reviewer will tick.
    """
    lines = text.split("\n")
    start, end = ac_section_bounds(lines)
    if start < 0:
        return []
    mask = _comment_mask(lines)

    out: list[Criterion] = []
    subhead = ""
    counter = 0
    cur: Optional[Criterion] = None

    def close(at: int) -> None:
        nonlocal cur
        if cur is None:
            return
        stop = at
        while stop > cur.start + 1 and not lines[stop - 1].strip():
            stop -= 1
        cur.end = stop
        cur.lines = lines[cur.start:stop]
        out.append(cur)
        cur = None

    for i in range(start, end):
        if mask[i]:
            continue
        line = lines[i]
        sub = _SUBHEAD_RE.match(line.strip())
        if sub:
            close(i)
            subhead = sub.group(1).lstrip("# ").strip()
            counter = 0
            continue
        m = _AC_LINE_RE.match(line)
        if m:
            close(i)
            counter += 1
            cur = Criterion(
                index=counter,
                subhead=subhead,
                title=m.group("body"),
                ticked=m.group("state").lower() == "x",
                start=i,
                end=i + 1,
            )
    close(end)
    return out


def human_criteria(text: str) -> list[Criterion]:
    """Criteria under a `### Human` subhead (suffix-tolerant, per T-3288)."""
    return [c for c in parse_criteria(text) if c.subhead.lower().startswith("human")]


_OWNER_RE = re.compile(r"(?m)^owner:[ \t]*(\S*)")


def owner_handback(text: str, *, reopened: bool = False) -> str | None:
    """T-5081: the ONE hand-back rule, for the reviewer path and the operator's own ticks.

    - A Human criterion was reopened (a reviewer green withdrawn, or the operator unticked a
      box on a task waiting for review) and the agent owns the task: it goes back to `human`.
    - The operator owns it and no Human criterion is left open: it goes to `agent`, whoever
      ticked the last box (a reviewer's green or the operator in Watchtower; operator
      decision 2026-11-11). The agent then closes it.
    Returns the new owner, or None when nothing changes."""
    m = _OWNER_RE.search(text)
    owner = m.group(1) if m else ""
    if reopened and owner != "human":
        return "human"
    if owner == "human" and not [c for c in human_criteria(text) if not c.ticked]:
        return "agent"
    return None


def set_owner(text: str, owner: str) -> str:
    """The task text with its frontmatter `owner:` set (first occurrence only)."""
    return re.sub(r"(?m)^owner:.*$", f"owner: {owner}", text, count=1)


# ── Classification ───────────────────────────────────────────────────────────


@dataclass
class Classification:
    cls: str
    delegation_class: str
    reason: str

    @property
    def convertible(self) -> bool:
        return self.cls in CONVERTIBLE_CLASSES

    @property
    def reviewer_judges(self) -> bool:
        return self.delegation_class == REVIEWER_JUDGES


def _classified(cls: str, reason: str) -> Classification:
    """Build a Classification whose routing comes from CLASS_TO_DELEGATION only."""
    return Classification(cls, CLASS_TO_DELEGATION[cls], reason)


def _m(rx: re.Pattern, s: str) -> str:
    m = rx.search(s)
    return m.group(0).strip() if m else ""


RISK_CLASSES = ("tier0-or-bypass", "sovereignty-field", "act-in-the-world",
                "act-outcome-observable")


#: T-5732: a path to a document or data file only MENTIONS what its name says (832: a map named
#: after the escalation map). Scripts (.sh .py .bash .js .mjs) and extensionless paths are
#: deliberately absent: `scripts/force-push.sh` may name a real act.
MENTION_PATH_EXTENSIONS = ("bpmn", "md", "yaml", "yml", "json", "jsonl", "csv", "xlsx", "png",
                           "svg", "pdf", "txt", "html", "xml")
_MENTION_PATH_RE = re.compile(r"[^/]\.(?:" + "|".join(MENTION_PATH_EXTENSIONS) + r")$",
                              re.IGNORECASE)
#: One token: whitespace, quotes and backticks end it, and so do the characters that glue a path
#: to something else (`--skip-x=docs/a.md`, `[text](docs/a.md)`, `tier0,docs/a.md`, `a;b.md`), so
#: only the path itself is ever masked. A path with a space in it is two tokens.
_PATH_TOKEN_RE = re.compile(r"[^\s`\"'“”‘’,;:|&<>()\[\]{}=*$—–…→]+")


def mention_path_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of every document/data path token in `text` (T-5732). A token that starts
    with `-` is a flag, not a path; trailing sentence punctuation does not hide the extension."""
    return [m.span() for m in _PATH_TOKEN_RE.finditer(text)
            if not m.group(0).startswith("-")
            and _MENTION_PATH_RE.search(m.group(0).rstrip(".!?"))]


def mask_mention_paths(text: str) -> str:
    """`text` with each `mention_path_spans` token replaced by a same-length placeholder: every
    letter and digit becomes `x`, punctuation stays. Same length, so a match on the masked text
    has the same offsets in the original; nothing is removed, so neighbours never join into a
    new keyword (T-5732)."""
    out, pos = [], 0
    for a, b in mention_path_spans(text):
        out += [text[pos:a], "".join("x" if ch.isalnum() else ch for ch in text[a:b])]
        pos = b
    return "".join(out) + text[pos:]


def risk_hit(criterion: Criterion) -> tuple[str, str]:
    """(risk class, the exact text that fired) for the FIRST keyword risk class that matches the
    criterion's producer text, in `classify`'s precedence; ("", "") when none does. `classify`
    reads its tier-0 / sovereignty / act-in-the-world answer from here, and the mention mark
    (lib/mention_mark.py, T-5480) binds to the same hit, so the two can never disagree.

    T-5482: the secret/external-account family (`act-in-the-world`) is tested over the whole
    text BEFORE the observable family (`act-outcome-observable`), so a criterion that hits both
    stays operator-only. `act-outcome-observable` is the only REVIEWER-JUDGES class here.

    T-5732: keywords inside a path to a document or data file do not fire
    (`mask_mention_paths`). The hit returned is always the criterion's own text."""
    body = criterion.producer_text
    masked = mask_mention_paths(body)
    for cls, rx in (("tier0-or-bypass", _TIER0_OR_BYPASS_RE),
                    ("sovereignty-field", _SOVEREIGNTY_FIELD_RE),
                    ("act-in-the-world", _ACT_SECRET_ACCOUNT_RE),
                    ("act-outcome-observable", _ACT_OBSERVABLE_RE)):
        m = rx.search(masked)
        if m:
            return cls, body[m.start():m.end()].strip()
    return "", ""


def classify(
    criterion: Criterion,
    *,
    workflow_type: str = "",
    render_surface: bool = False,
) -> Classification:
    """Put one criterion in exactly one class.

    PRECEDENCE (T-3557) — the risk classes come FIRST, so a render-touching or
    inception criterion that is also tier-0 / sovereignty / act-in-the-world stays
    human. Routing for each class is CLASS_TO_DELEGATION, nowhere else.

      0. operator-marked    (OPERATOR-ONLY — `[OPERATOR]` tag, any language, T-4359)
      1. tier0-or-bypass    (OPERATOR-ONLY — the tier the human owns by definition)
      2. sovereignty-field  (OPERATOR-ONLY — a human made this write, on purpose)
      3. act-in-the-world   (OPERATOR-ONLY — bound to a secret or an external account, T-5482)
      3b. act-outcome-observable (REVIEWER-JUDGES — the act's outcome is observable read-only;
                             the reviewer never performs it, T-5482)
      4. render-surface     (REVIEWER-JUDGES — task-level, T-1766)
      5. inception-decision (REVIEWER-JUDGES — the reviewer judges if a human is needed)
      6. taste              (REVIEWER-JUDGES — T-1947 vocabulary)
      7. deterministic      (REVIEWER-JUDGES since T-4916 — same five gates as the reviewer's detector)
      8. agent-self         (T-2143: wrong audience, not a delegation question)
      9. unclassified       (REVIEWER-JUDGES — no longer the human tie-break)
    """
    title = criterion.title
    body = criterion.producer_text

    if _OPERATOR_MARK_RE.match(title):
        return _classified("operator-marked",
                           "the author marked it [OPERATOR]: only the operator closes it "
                           "(language-neutral, T-4359)")

    rcls, hit = risk_hit(criterion)
    if rcls == "tier0-or-bypass":
        return _classified("tier0-or-bypass", f"tier-0 / bypass approval ({hit!r})")

    if rcls == "sovereignty-field":
        return _classified("sovereignty-field", f"sovereignty field ({hit!r})")

    if rcls == "act-in-the-world":
        # T-3457 / T-5482: bound to the operator's secret or an account at another service.
        return _classified("act-in-the-world",
                           f"bound to a secret or an external account: the agent cannot perform "
                           f"it and no read-only check can verify it happened ({hit!r})")

    if rcls == "act-outcome-observable":
        # T-5482 (T-5481 GO, option B): nobody performs the act for the operator; the
        # independent reviewer judges whether its outcome is there, from read-only evidence.
        return _classified("act-outcome-observable",
                           f"an act outside the repo whose outcome a read-only command can "
                           f"observe ({hit!r}): the reviewer judges the outcome, never performs "
                           f"the act (T-5482)")

    if render_surface:
        return _classified(
            "render-surface",
            "task touches a render surface (T-1766): an independent reviewer judges "
            "it on the rendered page and may escalate",
        )

    if str(workflow_type).strip().lower() == "inception":
        return _classified("inception-decision",
                           "task is workflow_type: inception — the reviewer judges whether "
                           "this go/no-go needs a human (T-3557 IW-2)")
    hit = _m(_INCEPTION_DECISION_RE, body)
    if hit:
        return _classified("inception-decision",
                           f"asks for a go/no-go decision ({hit!r}) — the reviewer judges "
                           f"whether it needs a human (T-3557 IW-2)")

    # Taste before deterministic, per T-1947: prose vocabulary in the criterion
    # wins over incidental mechanical vocabulary in its Expected clause. This is
    # static_scan's Gate 2b, applied as a class rather than as a suppression.
    hit = _m(_HUMAN_AC_TASTE_RE, title)
    if hit:
        return _classified("taste", f"taste vocabulary in the criterion ({hit!r})")

    det = _deterministic_reason(criterion)
    if det:
        return _classified("deterministic", det)

    if _is_agent_self(criterion):
        return _classified("agent-self",
                           "subject is agent experience (T-2143) — belongs under ### Agent, "
                           "not delegated from ### Human")

    return _classified("unclassified",
                       "no deterministic signal — an independent reviewer judges it (T-3557)")


def _deterministic_reason(criterion: Criterion) -> str:
    """Non-empty reason when the criterion is a shell-settleable check.

    Two routes in:
      (a) the author already declared it mechanical with `[RUBBER-STAMP]` or
          `[REVIEWER]` — CLAUDE.md says both SHOULD be Agent criteria, so a
          Human one is a conversion that never happened; or
      (b) the reviewer's own five-gate mechanical-signal test passes.
    """
    title = criterion.title.strip()
    if _HUMAN_AC_STRATEGIC_RE.search(title):
        return ""
    prefix = criterion.prefix
    if prefix in ("RUBBER-STAMP", "REVIEWER"):
        return f"author declared it mechanical ([{prefix}])"
    expected = criterion.expected
    if not expected:
        return ""
    if _HUMAN_AC_TASTE_RE.search(expected):
        return ""
    mech = _HUMAN_AC_MECHANICAL_RE.search(expected)
    if not mech:
        return ""
    return f"Expected clause is a shell check ({mech.group(0).strip()!r})"


def _is_agent_self(criterion: Criterion) -> bool:
    """T-2147's audience test, reused as a class rather than as a finding."""
    body = criterion.producer_text
    if _AUDIENCE_OPT_OUT_RE.search(body):
        return False
    if not _AGENT_AS_SUBJECT_RE.search(body):
        return False
    return not _HUMAN_SUBJECT_RE.search(criterion.expected or body)


# ── Task-level helpers ───────────────────────────────────────────────────────


def frontmatter(text: str) -> dict:
    """Parse the YAML frontmatter, falling back to a key regex on malformed YAML.

    Uses libyaml's C loader when it is present. That is not micro-optimisation:
    the surface report walks every active task on every `fw audit` and every
    `fw doctor`, and pure-python yaml was 91% of an 11s scan over 473 tasks
    (measured with cProfile, T-3445). A check the operator waits 11 seconds for
    is a check that gets skipped.
    """
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}
    try:
        import yaml

        try:
            loader = yaml.CSafeLoader
        except AttributeError:
            loader = yaml.SafeLoader
        return yaml.load(m.group(1), Loader=loader) or {}
    except Exception:
        out = {}
        for key in ("id", "status", "workflow_type", "owner", "horizon"):
            km = re.search(rf"^{key}:\s*(.+)$", m.group(1), re.MULTILINE)
            if km:
                out[key] = km.group(1).strip().strip("\"'")
        return out


@dataclass
class TaskClassification:
    task_id: str
    path: Path
    workflow_type: str
    owner: str
    render_surface: bool
    rows: list[tuple[Criterion, Classification]]

    def by_delegation(self) -> dict[str, int]:
        counts = {k: 0 for k in DELEGATION_CLASSES}
        for _, cl in self.rows:
            counts[cl.delegation_class] += 1
        return counts


def classify_task(
    path: Path,
    *,
    text: Optional[str] = None,
    open_only: bool = True,
    render_surface: Optional[bool] = None,
    framework_root: Optional[Path] = None,
) -> TaskClassification:
    """Classify a task file's Human criteria.

    `open_only` keeps the report to criteria that are still UNTICKED — a ticked
    criterion has already been answered, and counting answered ones would make
    the surface report measure history rather than delegable work.
    """
    if text is None:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    meta = frontmatter(text)
    rs = (
        render_surface
        if render_surface is not None
        else task_touches_render_surface_cheap(text, framework_root, meta)
    )
    wt = str(meta.get("workflow_type") or "")
    rows = []
    for c in human_criteria(text):
        if open_only and c.ticked:
            continue
        rows.append((c, classify(c, workflow_type=wt, render_surface=rs)))
    return TaskClassification(
        task_id=str(meta.get("id") or Path(path).name.split("-")[0]),
        path=Path(path),
        workflow_type=wt,
        owner=str(meta.get("owner") or ""),
        render_surface=rs,
        rows=rows,
    )


# ── Corpus surface (AC 4 — 832's ask (a)) ────────────────────────────────────


def surface_scan(project_root: Path, framework_root: Optional[Path] = None) -> dict:
    """Count open Human criteria across active tasks, by class.

    Active tasks only. A completed task's criteria are settled; including them
    would report a backlog that no longer exists and would grow monotonically
    forever, which is the shape of a number nobody reads.
    """
    tasks_dir = Path(project_root) / ".tasks" / "active"
    by_class: dict[str, int] = {k: 0 for k in CLASS_TO_DELEGATION}
    by_delegation = {k: 0 for k in DELEGATION_CLASSES}
    tasks_with_open = 0
    total_tasks = 0
    delegable_tasks: list[str] = []

    if tasks_dir.is_dir():
        for f in sorted(tasks_dir.glob("T-*.md")):
            total_tasks += 1
            try:
                tc = classify_task(f, framework_root=framework_root)
            except OSError:
                continue
            if not tc.rows:
                continue
            tasks_with_open += 1
            for _, cl in tc.rows:
                by_class[cl.cls] = by_class.get(cl.cls, 0) + 1
                by_delegation[cl.delegation_class] += 1
            if any(cl.reviewer_judges for _, cl in tc.rows):  # T-4916: closeable by judge
                delegable_tasks.append(tc.task_id)

    return {
        "tasks_scanned": total_tasks,
        "tasks_with_open_human_criteria": tasks_with_open,
        "open_criteria": sum(by_delegation.values()),
        "by_delegation": by_delegation,
        "by_class": by_class,
        "delegable_tasks": delegable_tasks,
    }


def surface_verdict(report: dict, threshold: int) -> tuple[str, str]:
    """(level, message) for the audit/doctor line.

    WARN when nothing is reviewer-closeable or reviewer-judged while
    OPERATOR-ONLY exceeds the threshold. That conjunction — and not either half
    alone — is the signal 832 asked for: a corpus with no delegable criteria is
    unremarkable if it has few criteria, and a corpus with many operator-only
    criteria is unremarkable if some of them are being delegated. Both at once
    means the ruling reaches nothing. Reviewer-judged counts as reach (T-3557).
    """
    d = report["by_delegation"]
    rc, oo = d[REVIEWER_CLOSEABLE], d[OPERATOR_ONLY]
    rj, sf = d.get(REVIEWER_JUDGES, 0), d[AGENT_SELF]
    base = (
        f"reviewer-closeable {rc}, reviewer-judges {rj}, agent-self {sf}, operator-only {oo} "
        f"(open Human criteria across {report['tasks_with_open_human_criteria']} active task(s))"
    )
    if rc + rj == 0 and oo > threshold:
        return "WARN", (
            f"Delegation surface: {base} — the {RULING} delegation reaches nothing"
        )
    return "OK", f"Delegation surface: {base}"


if __name__ == "__main__":  # pragma: no cover — smoke path
    print(json.dumps(surface_scan(Path(sys.argv[1] if len(sys.argv) > 1 else ".")), indent=2))
