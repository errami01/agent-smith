import sys
import multiprocessing
import os
import traceback
from typing import Dict, Any, Optional
from types import ModuleType
from student.schema import SandboxConfig
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.streamable_http import streamablehttp_client
from mcp.client.stdio import stdio_client
import asyncio
import shlex


class Sandbox:
    def __init__(self, config: SandboxConfig) -> None:
        self.config = config
        self.loop = asyncio.new_event_loop()
        self.exit_stack = AsyncExitStack()
        self.session = None
        # Persistent state for the REPL/Agent loop
        self.namespace: Dict[str, Any] = {
            "__builtins__": __builtins__.copy(),
            "final_answer": self._final_answer_callback,
        }
        for name in ("eval", "exec", "compile"):
            self.namespace["__builtins__"].pop(name, None)
        # Override import in the namespace
        self.namespace["__builtins__"]["__import__"] = self._safe_import
        self.namespace["__builtins__"]["open"] = self._safe_open

    def _final_answer_callback(self, answer: Any) -> None:
        print(f"FINAL_ANSWER_TRIGGERED: {answer}")

    def _safe_import(
        self,
        name: str,
        globals: Optional[Dict[str, Any]] = None,
        locals: Optional[Dict[str, Any]] = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0
    ) -> ModuleType:
        allowed = False
        for pattern in self.config.authorized_imports:
            if pattern.endswith(".*"):
                base = pattern[:-2]
                if name == base or name.startswith(base + "."):
                    allowed = True
                    break
            elif name == pattern:
                allowed = True
                break

        if not allowed:
            raise ImportError(f"Import of '{name}' is forbidden.")

        return __import__(name, globals, locals, fromlist, level)

    def _safe_open(self, file: str, *args, **kwargs):
        real_path = os.path.realpath(file)

        for path in self.config.allowed_directories:
            allowed_dir = os.path.realpath(path)
            if real_path.startswith(allowed_dir + os.sep):
                return open(real_path, *args, **kwargs)
        raise PermissionError(f"{file} is forbidden!")

    class _SharedStream:
        def __init__(self, shared_list: Any) -> None:
            self.shared_list = shared_list

        def write(self, text: str) -> int:
            if text:
                self.shared_list.append(text)
            return len(text)

        def flush(self) -> None:
            pass

    def run_code(self, code: str) -> str:
        """Executes code and returns stdout/stderr string."""
        with multiprocessing.Manager() as manager:
            # We use a manager dict to capture the output and updated namespace
            shared_output = manager.list()
            # We use a manager dict to capture the output and updated namespace
            parent_conn, child_conn = multiprocessing.Pipe()
            process = multiprocessing.Process(
                target=self._execute_wrapper,
                args=(code, child_conn, self.namespace, shared_output)
            )
            process.start()
            # Close child end in parent
            child_conn.close()
            process.join(timeout=self.config.max_execution_time_seconds)
            if process.is_alive():
                process.terminate()
                process.join()
                partial = "".join(shared_output)
                return (f"{partial}\nError: Execution timed out."
                        if partial else "Error: Execution timed out.")

            # Receive the output string from the child
            if parent_conn.poll():
                return parent_conn.recv()
            if process.exitcode and process.exitcode != 0:
                partial = "".join(shared_output)
                err = (
                    f"Error: Process terminated (exit code "
                    f"{process.exitcode}, possible memory limit exceeded)."
                )
                return f"{partial}\n{err}" if partial else err
            return "Error: No output received from sandbox."

    def _execute_wrapper(
        self,
        code: str,
        conn: Any,
        current_ns: Dict[str, Any],
        shared_output: Any
    ) -> None:
        stream = self._SharedStream(shared_output)
        sys.stdout = stream
        sys.stderr = stream

        try:
            import resource
            limit = self.config.max_memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        except (ImportError, ValueError):
            pass

        output = ""
        try:
            exec(code, current_ns)
            output = "".join(shared_output)
        except Exception:
            output = "".join(shared_output) + traceback.format_exc()
        finally:
            sys.stdout = sys.__stdout__
            sys.stderr = sys.__stderr__
            conn.send(output)
            conn.close()

    def connect_mcp(self, server_script: str) -> None:
        """Synchronously connects to the MCP server."""
        parts = shlex.split(server_script)
        if len(parts) == 1:
            command = sys.executable
            args = parts
        else:
            command = sys.executable if parts[0] in (
                "python", "python3") else parts[0]
            args = parts[1:]

        server_params = StdioServerParameters(
            command=command,
            args=args,
            env=os.environ.copy()
        )

        # Force execution of the async connection stack synchronously
        self.loop.run_until_complete(self._async_connect(server_params))

        # Pull tools synchronously using the event loop
        tools_result = self.loop.run_until_complete(self.session.list_tools())

        # Register tools (adjust based on SDK v1 or v2 object structures)
        # Note: list_tools returns a list wrapped in a ToolsResult object
        # usually
        for tool in getattr(tools_result, 'tools', tools_result):
            self.namespace[tool.name] = self._create_tool_wrapper(tool.name)

    async def _async_connect(self,
                             server_params: StdioServerParameters) -> None:
        """Internal async method to construct the connection state."""
        # Enter the async context managers and store them on the exit stack
        read, write = await self.exit_stack.enter_async_context(
            stdio_client(server_params))
        self.session = await self.exit_stack.enter_async_context(
            ClientSession(read, write))

        # Initialize the connection protocol
        await self.session.initialize()

    def connect_mcp_server(self, url: str) -> None:
        self.loop.run_until_complete(self._async_connect_server(url))
        tools_result = self.loop.run_until_complete(self.session.list_tools())
        for tool in getattr(tools_result, 'tools', tools_result):
            self.namespace[tool.name] = self._create_tool_wrapper(tool.name)

    async def _async_connect_server(self, url: str) -> None:
        for attempt in range(20):
            try:
                read, write, _ = await self.exit_stack.enter_async_context(
                    streamablehttp_client(url))
                self.session = await self.exit_stack.enter_async_context(
                    ClientSession(read, write))
                await self.session.initialize()
                return
            except (Exception, asyncio.CancelledError):
                try:
                    await self.exit_stack.aclose()
                except (Exception, asyncio.CancelledError):
                    pass
                self.exit_stack = AsyncExitStack()
                if attempt == 19:
                    raise
                await asyncio.sleep(0.5)

    def _create_tool_wrapper(self, tool_name: str):
        def wrapper(*args, **kwargs):
            # No async/await! This is purely synchronous.
            if not self.session:
                return "Error: MCP session not connected."

            result = self.loop.run_until_complete(
                self.session.call_tool(tool_name, arguments=kwargs)
            )
            # Access text content (simplified for standard MCP tool responses)
            tool_output = result.content[0].text
            print(f"{tool_output}")
            return tool_output
        return wrapper

    def close(self):
        """Ensure cleanup of the subprocess and loop when sandbox
          terminates."""
        self.loop.run_until_complete(self.exit_stack.aclose())
        self.loop.close()

    def get_tool_manual(self) -> str:
        """Dynamically generates a manual from the MCP server's tool
          schemas."""
        if not self.session:
            return "No tools connected."

        tools_result = self.loop.run_until_complete(self.session.list_tools())
        tools = getattr(tools_result, 'tools', tools_result)

        manual = (
            "AVAILABLE FUNCTIONS (Use these as Python functions "
            "inside a markdown block):\n"
        )
        for tool in tools:
            # tool.name, tool.description, and tool.inputSchema are standard
            # MCP fields
            desc = tool.description or "No description provided."
            manual += f"- {tool.name}(...): {desc}\n"
            schema = getattr(tool, "input_schema",
                             None) or getattr(tool, "inputSchema", {})
            manual += f"  Parameters: {schema.get('properties', {})}\n"

        manual += """\n- You MUST use keyword arguments when calling tools:
        Example: read_file(filepath="/testbed/main.py").
        DO NOT write: read_file("/testbed/main.py")"""
        return manual
