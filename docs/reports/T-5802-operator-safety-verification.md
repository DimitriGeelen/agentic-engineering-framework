# T-5802: an operator-safety class for verification harnesses

Status: exploring. Task: T-5802. Source: proposal by an opencode agent in 0506-Voxtype-extention, 2026-08-31,
misrouted to 010-termlink (their P-054), forwarded 2026-12-13 (msg a6c3e0f0, resent as e69a6a28).

## The incident (as reported)

A P-011 verification command, the regression harness m6-audio.sh, ran while the operator was working. It
switched the session's default microphone to a synthetic source, drove the live production speech daemon,
opened popups and injected keystrokes on the real display, and replaced the clipboard. The close gate ran it
twice. Results were false (collisions with the operator's activity) and the desktop was hijacked.

Their fix: a fully isolated harness (own daemon, own config/socket, own Xvfb display, per-process audio
override instead of the global default, clipboard on another X server) plus a self-audit, `--check-isolation`,
that scans the harness's own comment-stripped source for forbidden global-touch patterns and required
isolation pieces, and runs as the FIRST verification line.

## What AEF already has

T-5268 (lib/unattended_verification.py), from the same project after an unattended re-run SIGTERMed their live
services: one predicate for both unattended runners (CTL-013, verify-queue) skips destructive, outward-facing
and process-control lines, and any line marked `# needs: fixture`. The close gate still runs every line.

## Gaps

1. The close gate runs every line, declared or not; the incident happened at close.
2. No pattern recognises session-global state: audio default (pactl set-default-sink/source), input injection
   (xdotool, ydotool, uinput), the real DISPLAY, clipboard (xclip, xsel, wl-copy), the operator's daemons
   (pgrep, systemctl --user).
3. A text check cannot see inside the script a line calls (Tier 0 boundary, T-2742): declarations and
   self-audits have to carry it.

## Open questions

IW-1 to IW-4 in the task file.

## Dialogue Log

- 2026-12-13, operator asked for an elaboration of T-5802, then: "2 do now". Template filled; spikes wait for
  the operator's look at the template (inception rule).
- 2026-12-13, agent: scan of every `## Verification` here: 0 lines naming session-global commands in 5,780
  task files; 0506-Voxtype-extention asked for their count. Close-gate integration point: the per-line loop in
  agents/task-create/update-task.sh run_verification_commands (~1892), before `eval "$cmd"`.
- Operator, asked which close-gate behaviour (a ask / b queue / c idle-detect), agent suggesting (a):
  "proceed as suggestion". Recommendation written: GO, design in the task's Recommendation.
