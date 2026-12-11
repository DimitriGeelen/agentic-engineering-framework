# T-5682: Peer messages never reach idle sessions, and the sender is told it worked

Gap: G-142 (high). Inception, EXPLORING.

## What happened (2026-12-10)

The operator asked AEF to broadcast a reboot notice to the projects on host .107. AEF sent 10 sidecar messages; every
send returned a `client_msg_id` (accepted by the hub), and receivers were alive for 8 of the 10 projects. Only 2
sessions saw the notice before the reboot.

Evidence, read from each master session's screen through `termlink output` (read-only), notice sent 10:15Z:

| Project | Saw it before the reboot? | Last completed turn before the notice |
|---|---|---|
| 832-Workflow-designer | yes, acted on it | active |
| AEF-ontology-agent | yes, replied "ready" | active |
| 1409-sprind | yes, later (its operator typed) | idle at send time |
| 010-termlink | no; saw it ~10 min after the reboot, at the first operator prompt | idle |
| 117-android-game-player | no; no receiver | idle |
| 050-email-archive | no | idle since 06:53 |
| 055-agentic-fleet-cockpit | no; an unsent operator draft sat in the prompt box | idle since the previous evening |
| 0506-Voxtype-extention | answered after the reboot | idle since Friday |
| 1023-portable-encrypted-chromium-vault | no | idle since 2026-11-22 |
| CashWeb integration | no; a service agent, not a Claude session; no receiver | — |

**It has happened before.** `fw sidecar waiting` (2026-12-10) lists 85 messages waiting for a recipient. The 13 escalated
ones are outbound notices from two earlier host-shutdown broadcasts, `host107-shutdown-2026-10-28` (still waiting after
1,022 h) and `host-shutdown-2026-11-07`, addressed to projects with no live session (0235-voice-features,
0909-boot-into-timeshift-snapshots, rules-extract, greenfield-v22-p2, 003-Vailliant-diagnosis). They were escalated
(warn, overdue) inside our own tooling, but nothing put "your broadcast did not reach N projects" in front of the
operator who asked for it.

## Why

Mail reaches a Claude session only on its next turn (the UserPromptSubmit hook surfaces it). An idle session takes no
turn until someone types, so a message can wait unseen for weeks. The sender's `fw sidecar send` reports success at
"accepted", so a broadcast that reached 2 of 10 looks the same as one that reached 10.

No safe wake exists: `termlink inject` types into the prompt box and would be appended to an operator's unsent draft
(055 had one: it would have started work the operator had not asked for).

## Evidence from TermLink (msg 93a6accf; their view, nothing promised)

- The arc-011 sidecar meters PTY input and holds its doorbell while typing happened in the last 30 s, but cannot see an
  older draft; a ring would be appended to it. A wake that starts a turn without touching the input needs a harness
  event. The doorbell only runs for sessions bound to an arc-011 sidecar.
- Per-message state exists for mail sent through an arc-011 sidecar: SENT, RECEIVED, STORED, HANDED_OVER (frame found
  in the session transcript = seen), REPLIED (`termlink sidecar status --msg-id <id>`). AEF's send stops at RECEIVED.
- Proposed split (their operator has not ruled): TermLink owns a per-recipient query over the stage records; AEF
  builds the broadcast reach report over it. Related TermLink tasks: T-3928, T-3930.

## Open questions

IW-1 delivery states a sender sees; IW-2 a safe wake; IW-3 the broadcast reach report and its owner; IW-4 projects
without a receiver. See the task.

## Dialogue Log

- 2026-12-10, operator: "Please broadcast to all we need to prepare for a shutdown, for a reboot", then "on .107 only".
- Operator: "almost very little of our projects received this message. Can you investigate and also share with
  Termlink ... it sounds like we've got a structural issue here." → investigation above, G-142, this inception,
  findings sent to TermLink.
- Operator chose option 1: reboot as things stood, without force-waking idle sessions (an inject could have merged
  with 055's unsent draft).
- 2026-12-10 16:02Z: 055-agentic-fleet-cockpit sent "ready for reboot" (msg d269663a) after the reboot had already
  happened. Its table row ("no; an unsent operator draft sat in the prompt box") stands for the pre-reboot window.
  It saw the notice only on a later turn: the same gap, recurring.
- 2026-12-10 (010-termlink msg a112ec6a, on the four-party thread): in arc-011 the idle-session wake is the doorbell
  (plan units P-7 and P-9), "built but not switched on in the field". Multi-member conversations are P-58 (PH-4, not
  started). TermLink asks AEF not to build a second delivery path without stages.
- 2026-12-11 (010-termlink msg f2c45322): the doorbell (P-7/P-9) is built and off; switching it on is their operator's
  decision (their W2 go), now asked. Still missing on their side first: their own stop hook writes no READY/BUSY record
  (their T-3935), which the doorbell needs to know a session is idle. On an AEF host it would need a TermLink sidecar
  for the agent (P-36a, our T-5707), our P-44 adapter reporting turn_stop and ready (built since be.50), and the four
  session hooks. P-45's signal is computed by whichever receiver holds the mail (our T-5695 for framework inboxes).
