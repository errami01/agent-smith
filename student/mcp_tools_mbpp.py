from mcp.server.fastmcp import FastMCP
from student.tools import Toolset
from typing import Optional, List

mcp = FastMCP("MbppTools")


@mcp.tool()
def read_file(filepath: str,
              start_line: int = 1,
              end_line: Optional[int] = None
              ) -> str:
    """Read a file with line numbers."""
    return Toolset.read_file(filepath, start_line, end_line)


@mcp.tool()
def edit_file(filepath: str, old_str: str, new_str: str) -> str:
    """Replace exact string in file."""
    return Toolset.edit_file(filepath, old_str, new_str)


@mcp.tool()
def run_tests(code: str, tests: List[str]) -> str:
    """
    Executes code followed by a series of assert statements.
    Returns 'All tests passed' or the failure message.
    """
    return Toolset.run_tests(code, tests)


if __name__ == "__main__":
    mcp.run()
