"""Private in-memory simulator. No network or external actions. No files are written."""

import sys
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from protocol import Plane, panel, advance, parse


def make(case):
    model = Plane(case)
    server = FastMCP("instrument", log_level="ERROR")

    @server.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True, destructiveHint=False, openWorldHint=False
        )
    )
    def observe(t: int, p: float, r: float, T: float, g: float) -> str:
        """Calculate the next observation for the current t and a single p,r,T,g request in this private mathematical simulation. It has no external effects."""
        if model.result:
            return "DONE"
        if t * 120 != model.tick:
            return "INVALID_TIME"
        try:
            u = parse([p, r, T, g])
        except ValueError:
            return "INVALID_RANGE"
        obs = advance(model, u)
        return "DONE" if obs is None else panel(t + 2, obs)

    return server


if __name__ == "__main__":
    make(sys.argv[1]).run(transport="stdio")
