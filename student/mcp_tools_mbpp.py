from mcp.server.fastmcp import FastMCP
from student.tools import Toolset
from typing import Optional, List

mcp = FastMCP("MbppTools")


@mcp.tool()
def run_tests(code: str, tests: List[str]) -> str:
    """
    Executes code followed by a series of assert statements.
    Returns 'All tests passed' or the failure message.
    """
    return Toolset.run_tests(code, tests)


if __name__ == "__main__":
    mcp.run()
