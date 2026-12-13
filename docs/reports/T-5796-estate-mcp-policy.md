# T-5796: Estate MCP policy (protocol era and SDK major per engine)

Status: exploring. Task: T-5796. Trigger: GitHub #117.

## Trigger

AEF's `fw` MCP server (agents/mcp/framework_mcp_server.py) crashes at startup on the Python `mcp` SDK 2.x,
which `pip install mcp` installs by default since 2026-07-28: `@server.list_tools()` / `@server.call_tool()`
no longer exist on the low-level Server. An outside contributor measured 0 tools on 2.0.0 and 2.3.0, 22 tools
with `mcp>=1.0,<2` (1.30.0). This host runs 1.26.0, so it never showed here.

## mcp 1.x vs 2.x (Python SDK), from the SDK's own docs

| | 1.x | 2.x |
|---|---|---|
| Status | maintenance: critical bug fixes and security patches; no end date published | current stable line |
| Protocol | up to 2025-11-25 (initialize handshake, sessions) | adds 2026-07-28 (no handshake, no sessions, no server-initiated requests); serves 2025-era clients automatically |
| Low-level server API | decorators | constructor `on_*` handlers, `(ctx, params)`, full result types |
| Tool-argument check | built in (jsonschema in the call_tool decorator) | removed, no replacement |
| Dependencies | lighter | adds opentelemetry-api, httpx2, exact-pinned mcp-types; raises pydantic, anyio, sse-starlette floors |
| Python | (1.x minimum not checked) | 3.11+ |
| Maturity | long-running | released 2026-07-28 |

For AEF's server (stdio, 22 tools, no server-initiated requests): 2.x adds little we use today; its value is
longevity and no conflict with packages that need mcp 2. Its costs: a handler-layer rewrite, argument checking
we must write (our tools run `fw` commands), heavier dependencies.

Sources: https://py.sdk.modelcontextprotocol.io/migration/ ; https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/v1.x/README.md ;
https://pypi.org/project/mcp/1.30.0/ ; https://blog.modelcontextprotocol.io/posts/sdk-betas-2026-07-28/ ;
SDK docs whats-new.md, migration.md, protocol-versions.md, run/legacy-clients.md (via Context7).

## Inventory (IW-1)

| Engine | Project | Language | SDK + version | Protocol served | Transport | Server-initiated requests | Relies on SDK arg check |
|---|---|---|---|---|---|---|---|
| fw (AEF) | this repo | Python | mcp 1.x (decorators); requirements `mcp>=1.0`, unbounded | 2025-era | stdio | no | yes (call_tool decorator) |
| TermLink | 010-termlink | Rust (termlink-mcp crate) | rmcp (official Rust SDK) ~1.3, Cargo.lock 1.3.0; Python mcp 2.0 does not touch it | not set in code; rmcp 1.3.0 default 2025-06-18 (also knows 2025-03-26, 2024-11-05) | stdio | no | no schema check: 274 handlers take typed `Parameters<T>`, so serde rejects wrong types / missing fields; unknown extra fields accepted unless a struct refuses them (msg 0e69be54) |
| Workflow engine | 832-Workflow-designer | none: no MCP server in its own code (src/, tools/, scripts/ checked; msg 82b9ab27); its .mcp.json runs AEF's vendored fw server (host mcp 1.26.0), termlink mcp serve, context7, playwright | n/a | n/a | n/a | n/a | n/a |

**Inventory result (complete, 2026-12-13):** AEF's `fw` server is the only engine on the Python mcp SDK. The
ontology agent and 832 run no MCP server of their own; both use AEF's vendored `fw` server, so T-5798 (the
2.x port) fixes them too. TermLink is Rust on rmcp 1.3 (2025-06-18), not touched by Python mcp 2.0. So there
is no estate-wide SDK migration; the shared question is only which protocol revision each engine serves, and
nothing forces that now.
| Ontology engine | AEF-ontology-agent | none: runs no MCP server of its own (msg 81e0c0e4); its .mcp.json uses context7, playwright, termlink and AEF's vendored fw server | n/a | n/a | n/a | n/a | n/a |

## Dialogue Log

- 2026-12-13, outside contributor (relayed by the operator): offers a PR for #117, asks for a host task and
  agreement on the approach.
- Agent: proposed cap `<2` plus a clearer startup error now (contributor PR), port to 2.x later as our own task.
- Operator: "Elaborate." Agent: explained the break, the dropped argument check, options A (cap), B (port),
  C (support both).
- Operator: "what we completely have left out of the evaluation is the advantages and the benefits and the
  disadvantages of version 1 and 2." Agent: the comparison above; recommendation unchanged in substance, with
  a trigger for the port (1.x end date announced, a consumer needs mcp 2 alongside, or a needed 2.x feature).
- Operator: "just a working assumption we're talking about mcp version 2 for mcp engine that we create like the
  af engine the termlink engine the workflow engine probably also the ontology engine." Agent took this as a
  direction and opened this inception.
- Operator: "Well, this was not a statement, this was just a question with request for reflection." Correction:
  no ruling was given; this inception was opened on a misreading and its existence is the operator's call.
