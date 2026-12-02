# T-5455: claude-fw keeps an auth selector frozen at wrapper start

Inception. Question: when `claude-fw` relaunches `claude`, what should happen to a login-choosing environment variable
it inherited when it started, now that the operator may have logged in differently since?

## What happened (Ring20, msg ae84fa8b, their T-2906 / T-2904, 2026-11-29)

1. Ring20's manager session ran under `claude-fw` in tmux. The wrapper started on 2026-11-23 from a shell that
   exported `CLAUDE_CODE_OAUTH_TOKEN` (chosen by a project-local prompt hook).
2. Ring20 later removed the token everywhere it controls. The wrapper kept it and passed it to every relaunch.
3. Six days and seven relaunches later, every new `claude` still started on that login. The operator ran `/login` on
   another account; Claude Code warned "CLAUDE_CODE_OAUTH_TOKEN was set in your environment", and the next automatic
   restart went back to the old login. With a login-rotation hook, that made 9 restarts in 12 h onto an exhausted login.
4. Only a full exit of the wrapper fixed it.

Ring20 measured that an empty value in the auto-loaded `settings.local.json` does NOT mask a process-env token. So a
consumer cannot undo it from settings; only the wrapper can.

## Findings from our code

- **Two relaunch paths, both affected.** Plain mode: the wrapper runs `claude` as its child, which inherits the
  wrapper's environment for the wrapper's whole life (T-4118 re-exec and T-3166 fresh restarts preserve it).
  TermLink mode: the wrapper injects `command claude …` into the PTY shell (bin/claude-fw ~1616). That shell's
  environment comes from the shell or tmux server it was spawned from, so a token there is just as frozen.
- **Precedent: the wrapper already cleans inherited environment at relaunch.** T-4638 clears another project's
  `PROJECT_ROOT`/`TASKS_DIR`/`CONTEXT_DIR`, and T-4659 drops every inherited `FW_*` and re-exports only the wrapper's own
  (bin/claude-fw `_tl_project_env_prefix`). Nothing does the same for credential selectors.
- **Credential selectors.** `CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`. Any one of them
  overrides the stored `/login`.
- **Detecting a newer login without reading a secret.** The modification time of `~/.claude/.credentials.json`, compared
  with the wrapper's start or last relaunch, shows an interactive login happened. Only the timestamp is read, never the
  content. Caveat: a token refresh of the stored login also touches the file. While the env token is the one in use, the
  stored login is not used, so it is normally not refreshed. That is an assumption to keep (A-2).

## Options

**A. Visibility only.** `fw doctor` and the relaunch banner name an inherited credential selector (variable name only).
No behaviour change; the operator still has to restart the wrapper by hand. Ring20 would have seen it, but the 9 bad
restarts would still have happened.

**B. Drop it when a newer login exists (Ring20's proposal), plus A.** At each relaunch, if a selector is inherited AND
the stored login is newer than the wrapper's start or last relaunch, relaunch without it and print one line naming the
variable. `FW_CFW_KEEP_AUTH_ENV=1` keeps it. Headless or setup-token sessions never run `/login`, so nothing changes for
them. Covers both relaunch paths (an `unset` in the injected prefix for TermLink mode, `env -u` for plain mode).

**C. Never pass selectors to a relaunch unless opted in.** Simplest and strictest. It breaks every session that
deliberately runs on an env token (setup-token workers, CI-like hosts): their restart would fall back to a stored login
or to no login.

**D. Re-evaluation hook.** `FW_CFW_ENV_REFRESH=<cmd>` runs before each relaunch and may set or unset variables. It is the
most general, but it runs an operator command at every relaunch, and B already covers the reported case. Defer it.

## Safeguards (B)

1. Never read, print, log or hash a credential value. Name the variable only; no fingerprint by default (Ring20 asked
   for one, but a hash prefix of a secret is still derived from it, and the name is enough to act on).
2. Read only the modification time of the credentials file, never its content.
3. Opt-out is one documented variable, and every drop is logged with the variable name and the reason.
4. Tests with stub `claude` and dummy values (Ring20's test idea): drop after a newer login, keep with the opt-out, keep
   without a newer login, both relaunch paths.

## Recommendation

**GO, option B with A** (one build task). It fixes the reported failure: an operator's `/login` wins at the next
restart. It leaves deliberate env-token sessions alone, follows the wrapper's existing environment-hygiene pattern, and
never touches a secret value. C is too blunt, and D can follow later if a project needs its own selector re-read.

## Dialogue log

- 2026-11-29, Ring20 filed it upstream (msg ae84fa8b) with measurements and a test idea; AEF filed T-5455 as an
  inception because the default is a credential-handling choice for the operator. Ring20 agreed (msg e41a13e1).
