# T-5893 build report: a targeted egress approval covers only its target

## What changed
- `lib/mcp_egress.py:71-73`, `:186-193`: a policy rule may declare `target_fields`, a non-empty list of dotted paths into the tool input. An invalid value makes the policy unreadable, so the hook refuses every MCP tool, as for other policy errors.
- `lib/mcp_egress.py:321` `target_fields()`: the fields for a tool, taken from the first matching rule of each source. A project rule that shadows a framework rule cannot drop its fields.
- `lib/mcp_egress.py:337-382` `_values_at`, `_same_path`, `_uncovered`, `_target_ok`: with fields, every value found must equal the target and at least one must exist. Non-string, empty and oddly shaped values refuse. Without fields, the old text match is unchanged.
- File-path fields (`path`, `paths`, `local_path`, ...) compare `normpath`, relative to PROJECT_ROOT. They also compare `realpath`, which the brief did not ask for: `link/../f.txt` normalises to `f.txt`, but the kernel opens a different file.
- `lib/mcp_egress.py:385` `target_mismatch()`: the block message names the open approval and the first value it does not cover. A refused call does not spend the approval.
- `consume` takes the fields; one approval is still one call. The T-5885 release logic is untouched.
- `approve` prints whether the target is bound to fields or is a loose text match. The block message and `--target` help say the same.

## Tools given `target_fields`
Field names were read from the live tool schemas.

| Tool | Fields | Why |
|---|---|---|
| Playwright `browser_file_upload` | `paths` | the only input; the files uploaded |
| `termlink_file_send` | `path` | the file sent |
| skills `nas_file_service_push` | `local_path`, `args` | the file pushed; `args` is free CLI text that could name a second file, so any other text there refuses |

Behaviour change: for the last two, `--target` must now be the file. A target naming the destination (session or remote path) no longer matches and is refused. The destination itself is not bound.

Left loose: tools whose schema has separate destination and content fields with no single clear one (`termlink_send`, `emit_to`, `broadcast`, `kv_set`, `channel_post`, `agent_contact`, `remote_*`), `certificate_manager_copy_to_target` (certificate and key are two files), tools that run code or commands, and egress tools whose schema I did not check.

## Tests
| Suite | Result |
|---|---|
| `tests/unit/test_t5893_egress_target_fields.py` (new) | 32 passed |
| `tests/unit/test_t5885_mcp_egress_release.py` | 30 passed |
| `tests/unit/t5394_mcp_egress.bats` | 26 ok |
| `tests/unit/t5891_egress_uses_guard.bats` | 4 ok |
| `tests/unit/t5405_publish_ban.bats` | 13 ok |
| `bin/fw test invariants` | 175 ok |

No skips. The first invariants run had one red: the new test file was not yet in git. It passed once the file was added.

## Found, not changed
- Playwright `browser_drop` takes `paths` and drops local files onto a page, like an upload, but the policy's Playwright catch-all classes it `local`. It needs no approval today. Needs its own task.
