# T-5695 — `main.mail_waiting` per project, and one notice after 30 minutes

010-termlink request P-45 (msg c471418b); definition msg f2c45322 (their source of
truth: `crates/termlink-sidecar/src/mail_waiting.rs`). Serves G-142 / T-5682.

## What was built

| Piece | Where |
|---|---|
| The signal, computed from the framework receiver's own store | `lib/sidecar/mail_waiting.py` `compute()` / `tick()` / `view()` |
| A TermLink sidecar inbox's value, read from its status socket and not recomputed | `mail_waiting.sidecar_read()` (`termlink sidecar status --json`, `TERMLINK_SIDECAR_STATUS_SOCKET=/var/lib/termlink/sidecar/<agent>.status.sock`) |
| Every project on this host | `mail_waiting.host_snapshot()`: projects from the receiver host registry (`~/.local/state/fw-sidecar/receivers/*.json` → `project_root`) plus this project |
| Watchtower page and JSON route | `/mail-waiting`, `/api/mail-waiting` (`web/blueprints/mail_waiting.py`), linked from the dashboard (cockpit) |
| The periodic check and the notice | `watcher.run_tick` calls `mail_waiting.tick()` every watcher tick (30 s) |
| Episode and notice state | `<project>/.context/working/mail-waiting/state.json` (ignored: `lib/working-gitignore.sh`, `.context/working/.gitignore`) |

Definition as implemented (constants `WAIT_S=600`, `READING_S=600`, `OOB_S=1800`, `OOB_CAP_S=3600`):

- **Role mail**: `to` empty, `main`, `<project>`, `<project>/main`, optionally behind a 16-hex hub id. Anything naming an instance (`<project>/<instance>`) is excluded.
- **Waiting**: message file and ready flag present, not `HANDED_OVER` (`.pending`), not dropped, stored for at least 10 minutes.
- **Reading main**: `termlink main status --project <id> --json` says `held`, not provisional, `holder_human_age_s` ≤ 600, and the holder is not another agent's session. Anything else (vacant, lapsed, provisional, unknown state, human age unknown or older) is not reading.
- **Raised** when waiting role mail exists and nobody is reading main. **Cleared** only when no role mail older than 10 minutes is left. A human prompt during an episode does not clear it.
- **Value**: `null`; `{"state":"unknown","why":…}` when the store cannot be read or, outside an episode, `termlink main status` cannot be read; or `{count, oldest_age_s, holder, holder_human_age_s, lease_state, since_ms, oob, episodes}`.
- **Notice**: at `oldest_age_s ≥ 1800`, once per episode, at most one per project per hour. `oob` is `sent` only when the channel returns a receipt, `not confirmed` for a send without one (including a failed send), `not available` when no channel is configured (`fw notify` disabled). The Watchtower view never sends and never writes state.

## Results

**E-28 PASS: signal raised and shown.**
`python3 -m pytest tests/unit/test_mail_waiting_t5695.py -q` → 43 passed. The relevant tests:
`test_active_after_10_min_with_vacant_lease`, `test_reading_main_test` (7 lease cases),
`test_holder_of_another_agent_is_not_reading`, `test_episode_persists_through_a_human_prompt_and_clears_on_handover`,
`test_watchtower_page_and_json` (the page and `/api/mail-waiting` show the same values),
`test_sidecar_value_read_from_status` (a sidecar inbox is read, not recomputed).
Live on this host: `curl -sf "$(bin/fw watchtower url)/api/mail-waiting"` lists every project with a
receiver; at the time of writing 16 projects had role mail stored and not handed over with no reading
main (for example `055-agentic-fleet-cockpit`: 27 messages, oldest 57 days, lease `lapsed`), and the
two `claude-termlink` sidecar inboxes reported `{"state":"unknown","why":"not computed yet"}` from their own status.

**E-29 PASS: one notice, rate-limited.**
`test_no_notice_before_30_min`, `test_notice_once_per_episode_with_receipt` (five ticks over 80 minutes, one notice),
`test_hourly_cap_across_episodes` (a second episode two minutes after the first notice gets none until the hour has passed),
`test_not_confirmed_without_receipt`, `test_failed_send_is_not_confirmed`,
`test_not_available_without_channel_then_sends_when_configured`, `test_watcher_tick_runs_mail_waiting`.

**Negative control PASS: no mail waiting, no signal, no notice.**
`test_negative_control_no_signal_no_notice` (handed-over mail plus fresh mail: `null` on every tick, no notice, no episode),
`test_negative_control_reading_main_no_notice` (45-minute-old mail, holder prompted 60 s ago: `null`, no notice),
`test_instance_handed_dropped_unflagged_excluded`, `test_null_when_mail_younger_than_10_min`.

## Limits, stated plainly

1. **No `sent` on today's channel.** The framework channel (`lib/notify.sh` → skills-manager dispatcher via
   `lib/notify_dispatch.py`) reports dispatched / disabled / failed but returns no receipt from ntfy. So a real
   notice records `not confirmed`, never `sent`. Getting `sent` needs the dispatcher to return the ntfy message
   id. In this project notify is disabled (`.context/notify-config.yaml: enabled: false`), so `oob` reads
   `not available` here.
2. **"At most one per project per hour across all receivers"** is enforced per framework receiver (the state
   file in that project). There is no claim shared with a TermLink sidecar serving the same project
   (TermLink's `OOB_CLAIM_MS`); today no project is served by both.
3. **Read-only view of other projects.** A project whose watcher runs an older framework has no state file:
   Watchtower then shows `since_ms` as the moment the oldest message became 10 minutes old, `episodes` 0 and
   `oob` null until that project's watcher has ticked with this code.
4. `attention_error` is never emitted: this receiver writes no needs-attention entry.
5. The backlog is real: once projects run this code, each of the projects above gets one notice when its
   watcher first ticks (they are all past 30 minutes), subject to its notify configuration.
