# MCP Host Git fixture

- Test-only, credential-free MCP server with a persistent counter.
- Install with the `python-requirements` recipe; launch `python ${APP_DIR}/mcp_fixture.py`.
- Set `FIXTURE_TRANSPORT` to `stdio` or `streamable-http`.
- Pin commits; v1/v2 have identical tool contracts and different return prefixes.
- Never merge this fixture branch into Shared main.
