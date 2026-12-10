"""Credential-free MCP integration fixture. Not a production service."""
import os
import sys
from pathlib import Path
from importlib.metadata import version
from mcp.server.fastmcp import FastMCP

assert sys.prefix != sys.base_prefix, "Expected isolated dependency environment"
assert version("mcp") == "1.26.0"
mcp = FastMCP("fixture", host="0.0.0.0", port=int(os.environ["MCP_PORT"]),
              stateless_http=True)
counter = Path(os.environ["STATE_DIR"]) / "counter"

@mcp.tool()
def increment() -> str:
    n = int(counter.read_text()) + 1 if counter.exists() else 1
    counter.write_text(str(n))
    return "v1:" + str(n)

if __name__ == "__main__":
    mcp.run(transport=os.environ["FIXTURE_TRANSPORT"])
