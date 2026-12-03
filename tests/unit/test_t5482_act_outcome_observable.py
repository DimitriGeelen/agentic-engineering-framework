#!/usr/bin/env python3
"""T-5482 (T-5481 GO, option B): act-in-the-world splits in two.

* `act-in-the-world` (OPERATOR-ONLY) keeps only acts bound to a secret or an external account:
  log in, keys/tokens/passwords, 2FA, ssh/gpg keys, payment, and accounts/entities at another
  service (the T-3456 false-green danger).
* `act-outcome-observable` (REVIEWER-JUDGES) takes every other act: its outcome is observable
  read-only, so the independent reviewer judges it from command evidence and never performs it.

Precedence is unchanged: operator-marked, tier0-or-bypass and sovereignty-field win first, and a
criterion hitting both act families stays operator-only.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import delegation  # noqa: E402
from lib.delegation import (  # noqa: E402
    CARVE_OUTS,
    CLASS_TO_DELEGATION,
    OPERATOR_ONLY,
    REVIEWER_JUDGES,
    classify,
    human_criteria,
    risk_hit,
)
from lib.reviewer import judge_cli  # noqa: E402


def crit(title, *body):
    lines = [f"- [ ] {title}"] + list(body)
    text = ("---\nid: T-9999\nworkflow_type: build\nowner: human\n---\n\n"
            "## Acceptance Criteria\n\n### Agent\n\n### Human\n" + "\n".join(lines)
            + "\n\n## Verification\n")
    got = human_criteria(text)
    assert len(got) == 1
    return got[0]


# T-4706's open criterion, verbatim (the first case named by T-5481).
T4706 = crit(
    "[RUBBER-STAMP] Install the regenerated crontab so the Watchtower keep-alive "
    "(`watchtower-ensure-5m`) runs",
    "  **Steps:**",
    "  1. `cd /opt/999-Agentic-Engineering-Framework && bin/fw cron install && grep -c "
    "\"watchtower ensure\" /etc/cron.d/agentic-audit-999-agentic-engineering-framework`",
    "  **Expected:** prints `1`; `bin/fw doctor` then shows `Cron registry in sync` (the "
    "Verification line that checks it turns green).",
    "  **If not:** run `bin/fw cron status` and note the error.",
)


def test_routing_table():
    assert CLASS_TO_DELEGATION["act-outcome-observable"] == REVIEWER_JUDGES
    assert CLASS_TO_DELEGATION["act-in-the-world"] == OPERATOR_ONLY
    # The risk classes that stay human are unchanged; the new class is not one of them.
    assert set(CARVE_OUTS) == {"tier0-or-bypass", "act-in-the-world", "sovereignty-field"}


def test_t4706_is_act_outcome_observable_and_reviewer_judged():
    cl = classify(T4706)
    assert cl.cls == "act-outcome-observable", cl
    assert cl.delegation_class == REVIEWER_JUDGES


def test_login_stays_operator_only():
    cl = classify(crit("[RUBBER-STAMP] Run pi /login (Anthropic Pro) and confirm the session"))
    assert cl.cls == "act-in-the-world", cl
    assert cl.delegation_class == OPERATOR_ONLY


@pytest.mark.parametrize("title", [
    "Install the CLI, then enter your API key at the prompt",
    "Deploy the service and paste your token into its settings",
    "Publish the package after you log in to the registry",
    "git push the branch, then complete the 2FA challenge",
    "Release to the store and pay the invoice",
])
def test_both_families_stay_operator_only(title):
    cl = classify(crit(title))
    assert cl.cls == "act-in-the-world", cl
    assert cl.delegation_class == OPERATOR_ONLY
    # risk_hit reports the secret/account hit, whichever comes first in the text.
    assert risk_hit(crit(title))[0] == "act-in-the-world"


@pytest.mark.parametrize("title", [
    "Sign in to the dashboard",
    "Run gcloud auth login and verify the account",
    "Add your ssh key to the remote",
    "Add client on live :5000 succeeds",          # T-4901(b): a real entity at a service
    "Create a user at the mail provider",
    "Rotate the certificate on the edge proxy",
    "Pay the hosting bill",
])
def test_secret_and_account_family_stays_operator_only(title):
    assert classify(crit(title)).cls == "act-in-the-world"


@pytest.mark.parametrize("title", [
    "Install pi on the host: npm install -g @badlogic/pi-mono",
    "brew install termlink on the mac",
    "Publish the release to the registry",
    "Deploy to production",
    "Run git push to origin master",
    "Merge to master once green",
    "tag-and-release v1.9.0",
    "The page answers on the live server",
])
def test_observable_family_is_reviewer_judged(title):
    cl = classify(crit(title))
    assert cl.cls == "act-outcome-observable", cl
    assert cl.delegation_class == REVIEWER_JUDGES


def test_tier0_and_sovereignty_still_win_first():
    assert classify(crit("Approve the Tier 0 force push, then deploy")).cls == "tier0-or-bypass"
    assert classify(crit("bvp confirm the scores, then publish")).cls == "sovereignty-field"
    assert classify(crit("[OPERATOR] Deploy to production")).cls == "operator-marked"


def test_regexes_partition_the_old_vocabulary():
    """Every phrase the pre-split regex caught is caught by exactly one of the two families
    or by both (both -> operator-only); nothing new is caught."""
    phrases = ["publish", "deploy", "release to", "tag-and-release", "ship to production",
               "production", "send an email", "posted to ", "git push", "push to origin",
               "merge to master", "payment", "invoice", "delete the remote", "drop table",
               "external service", "customer-facing", "install pi", "brew install",
               "npm i -g", "pip install", "cargo install", "log in", "signin", "sign in to",
               "/login", "authenticate", "gh auth login", "enter your password",
               "paste your api key", "2fa", "mfa", "one-time code", "ssh key", "gpg key",
               "on the live", "in the live system", "live :5000", "add a client",
               "delete the user", "rotate certificate"]
    for p in phrases:
        hits = (bool(delegation._ACT_SECRET_ACCOUNT_RE.search(p)),
                bool(delegation._ACT_OBSERVABLE_RE.search(p)))
        assert any(hits), p
    for neutral in ("the hook is installed", "the token count is above zero",
                    "the installer writes X", "a login page template renders"):
        if "login" in neutral:
            continue   # `login` is a secret-family word on purpose (T-3457)
        assert not delegation._ACT_SECRET_ACCOUNT_RE.search(neutral), neutral
        assert not delegation._ACT_OBSERVABLE_RE.search(neutral), neutral


def _brief_for(cls):
    c = {"index": 1, "ac_index": 1, "text": "x", "body": "- [ ] x", "class": cls}
    return judge_cli._build_brief("T-9999", [c])


def test_brief_carries_outcome_instruction_for_observable_only():
    brief = _brief_for("act-outcome-observable")
    assert judge_cli.OUTCOME_EVIDENCE_INSTRUCTION in brief
    assert "Do NOT perform the act" in brief
    assert "`Location: command: <the read-only command>`" in brief
    assert "vote amber and name exactly what is missing" in brief
    for other in ("deterministic", "unclassified", "render-surface"):
        assert judge_cli.OUTCOME_EVIDENCE_INSTRUCTION not in _brief_for(other)


def test_worker_prompt_is_still_preamble_plus_brief():
    from lib import verdict_ledger as vl
    brief = _brief_for("act-outcome-observable")
    assert vl.review_prompt(brief) == vl.REVIEW_PREAMBLE + "\n\n" + brief.rstrip("\n") + "\n"


def test_never_loosened_paths():
    """The split does not widen standing delegations, green-degraded closes or mention marks."""
    from lib import human_ac_ticks, mention_mark, verdict_ledger
    assert "act-outcome-observable" in human_ac_ticks.NEVER_DELEGABLE
    assert "act-outcome-observable" in verdict_ledger.NEVER_DEGRADED_CLASSES
    assert "act-outcome-observable" not in mention_mark.MARKABLE_CLASSES
