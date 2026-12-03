# T-5481: the outcome of an act that has already happened, judged from read-only evidence

Inception. Question: when an act-in-the-world criterion's act has already happened and a read-only check can see its
outcome, may the independent reviewer judge that outcome, so the operator is not asked for a confirm-click?

## Trigger

Operator, 2026-12-03, after being asked to tick three criteria the agent had already verified: "Why do I need to tick
the three? We don't do rubber stamping anymore. Please learn from this for once." Recorded as a learning. This
inception fixes the route, so the agent does not ask again.

## Why the class exists (lib/delegation.py, T-3457, T-4901)

act-in-the-world keeps a criterion with the operator when it names an act that (a) is irreversible and outside the repo
(publish, deploy, pay, push), (b) needs the operator's own machine or credentials (install, log in, 2FA), or (c) changes a
live system or a real external entity. The origin is T-3456: `[RUBBER-STAMP] pi /login` was nearly auto-ticked by a
scanner that cannot observe a login, which would have been a false green on the operator's own account. That danger is
real. But the class makes no distinction between "the act still has to be done" and "the act is done and here is the
proof".

## The cases

- T-4706, install the Watchtower keep-alive cron job: installed; the job is in /etc/cron.d and `fw doctor` reports the
  cron registry in sync. The outcome is observable on this host with no secret.
- Other act-in-the-world outcomes that are observable: a file, service or cron entry on this host; a page that answers;
  a tag or release on a remote (read-only API).
- NOT observable without a secret or an external act: a login, a credential, 2FA, a payment, an account at another
  service. These are the T-3456 danger and must stay with the operator.

(T-2787 and T-2167 are other classes: "Tier 0" as a mention and "operator-sovereign". The T-5480 mention mark covers
those; this inception does not.)

## Options

**A. Status quo.** The operator ticks outcomes the agent already verified. That is the rubber stamp the operator has
ruled out.

**B. Outcome evidence, judged by the reviewer (recommended).** A criterion in act-in-the-world, outside the secret-bound
families, becomes reviewer-judged. The reviewer votes green only with command evidence that observes the outcome
(`Location: command: <read-only command>`, output quoted), and votes amber when the outcome is not visible. The agent
never performs the act on the operator's behalf. Neither does the reviewer, which runs read-only. If the outcome is
absent, the criterion stays open, and an amber says what is missing.

  Boundaries:
  - Excluded, staying operator-only: log in / sign in / /login / authenticate, enter or paste a key, token, password or
    passphrase, 2FA/MFA/one-time code, ssh or gpg key, payment or invoice, and creating or removing an account, user,
    peer or certificate at an external service. These are the T-3456 and T-4901(b) families.
  - Tier0-or-bypass and sovereignty: unchanged.
  - The rung follows the normal impact policy. A high-impact criterion still needs the rung-5 panel.

**C. Recorded operator ruling per criterion (exists: T-5235).** It lifts act-in-the-world, but it is again one operator
action per criterion, so a confirm-click in another form.

**D. The agent closes it on its own verification.** Rejected: the agent is the producer, so agent ticks of Human
criteria are forbidden (T-1731), and the independent reviewer exists for exactly this.

## Recommendation

**GO, option B**, as one build task: split act-in-the-world into "secret or external-account bound" (operator-only, as
today) and "outcome observable" (reviewer-judged), tell the reviewer brief that a green needs read-only command evidence
of the outcome, and test it on T-4706 (green), a login criterion (still operator-only), and an outcome that is absent
(amber). Then run the reviewer on the open act-in-the-world criteria. The operator sees only what the reviewer could not
settle.

## Dialogue log

- 2026-12-03, operator: "We don't do rubber stamping anymore. Please learn from this for once." The agent recorded a
  learning and proposed this route fix; the operator: "proceed as suggested".
