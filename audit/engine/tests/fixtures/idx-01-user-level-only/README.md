# idx-01-user-level-only

A minimal repository that commits **no** MCP configuration. Its test seeds the isolated `HOME` with a user-level
`~/.config/opencode/opencode.json` that names `codebase-memory-mcp`. That registration reaches one machine only, so
`IDX-01` must be `PARTIAL` here, not `PASS` (ruleset `2026-12-03.2`). Without the seeded `HOME`, or under
`--no-user-config`, `IDX-01` is `FAIL`.
