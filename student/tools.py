import os
import re
from typing import List
from pathlib import Path
import subprocess


class Toolset:
    """Implementations for mandatory file and search tools."""
    SENSITIVE_PATTERNS = [
        r"^\.env$",
        r"^\.git.*",
        r"\.docker.*",
        r"__pycache__",
        r"^\.secrets$"
    ]
    ROOT = "/testbed"

    @staticmethod
    def _get_secure_path(path: str, workdir: str = "/testbed") -> str:
        """
        Validates that the requested path stays within the workdir
          (textually).
        Does NOT check os.path.exists() locally, because paths may exist
        only inside the remote Docker container.
        """
        # Ensure workdir is absolute
        base = os.path.abspath(workdir)

        # Handle relative paths or empty paths by defaulting to workdir
        if not path or path == ".":
            path = workdir

        # If path is relative, join it with workdir
        if not os.path.isabs(path):
            path = os.path.join(workdir, path)

        requested = os.path.abspath(path)

        # Security: Check if requested path starts with base
        if not requested.startswith(base):
            raise PermissionError(f"Security Violation: Path {path}"
                                  f" is outside of {workdir} directory")

        return requested

    @staticmethod
    def read_file(
        filepath: str,
        start_line: int = 1,
        end_line: int = 10
    ) -> str:
        """Read file with line numbers (cat -n format)."""
        try:
            filepath = Toolset._get_secure_path(filepath)
            # filepath = Path(filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # Line numbers are 1-indexed
            start = max(0, start_line - 1)
            end = end_line if end_line is not None else len(lines)

            output = []
            for i, line in enumerate(lines[start:end], start=start + 1):
                output.append(f"{i:6}: {line}")
            return "".join(output)
        except Exception as e:
            return f"Error reading file: {e}"

    @staticmethod
    def edit_file(filepath: str, old_str: str, new_str: str) -> str:
        """Exact string replacement in a file."""
        try:
            Toolset._get_secure_path(filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            if old_str not in content:
                return f"Error: '{old_str}' not found in {filepath}."

            new_content = content.replace(old_str, new_str)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            return (
                f"Successfully edited {filepath}.\n"
                f"Replaced:\n{old_str}\n"
                f"With:\n{new_str}\n"
            )
        except Exception as e:
            return f"Error editing file: {e}"

    @staticmethod
    def run_tests(code: str, tests: List[str]) -> str:
        """
        Executes code followed by a series of assert statements.
        Returns 'All tests passed' or the failure message.
        """
        test_script = code + "\n" + "\n".join(tests)
        # We can use a temporary local execution for tests
        # as they run outside the primary agent loop sandbox.
        try:
            exec(test_script, {"__builtins__": __import__("builtins")})
            return "PASSED: All tests passed."
        except Exception as e:
            return f"FAILED: {str(e)}"

# @staticmethod
# def run_tests() -> str:
#     """Executes the official (or extracted fast) test script."""
#     eval_script = os.getenv("SWE_EVAL_SCRIPT")
#     if not eval_script:
#         return "FAILED: SWE_EVAL_SCRIPT environment variable is not set."
#     return Toolset.run_command(eval_script, Toolset.ROOT)


class SweBenchTools(Toolset):

    @staticmethod
    def _is_docker_env() -> bool:
        """Returns True if running locally inside a container where /testbed
          exists."""
        import os
        # If active container env var is set, we are using host-to-docker
        #  bridging
        if os.getenv("ACTIVE_SWEBENCH_CONTAINER"):
            return False
        # Otherwise, check if /testbed actually exists locally
        return os.path.exists("/testbed")

    @staticmethod
    def read_file(
        filepath: str,
        start_line: int = 1,
        end_line: int = 10
    ) -> str:
        """Read file with line numbers (cat -n format). Bridges to Docker
          if not local."""
        try:
            filepath = Toolset._get_secure_path(filepath)
        except Exception as e:
            return f"Security Error: {e}"

        if not SweBenchTools._is_docker_env():
            # Bridge to Docker: run the read-file logic inside the container
            container_script = f"""
filepath = "{filepath}"
start_line = {start_line}
end_line = {end_line if end_line is not None else 'None'}
try:
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()
    start = max(0, start_line - 1)
    end = end_line if end_line is not None else len(lines)
    output = []
    for i, line in enumerate(lines[start:end], start=start + 1):
        output.append(f"{{i:6}}: {{line}}")
    print("".join(output))
except Exception as e:
    print(f"Error reading file: {{e}}")
"""
            return SweBenchTools._run_container_command(container_script)

        # --- Local Execution (if running directly inside the container) ---
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # Line numbers are 1-indexed
            start = max(0, start_line - 1)
            end = end_line if end_line is not None else len(lines)

            output = []
            for i, line in enumerate(lines[start:end], start=start + 1):
                output.append(f"{i:6}: {line}")
            return "".join(output)
        except Exception as e:
            return f"Error reading file: {e}"

    @staticmethod
    def edit_file(filepath: str, old_str: str, new_str: str) -> str:
        """Exact string replacement in a file. Bridges to Docker if not
          local."""
        # Ensure path security check runs first
        try:
            Toolset._get_secure_path(filepath)
        except Exception as e:
            return f"Security Error: {e}"

        if not SweBenchTools._is_docker_env():
            # Bridge to Docker: use a python script inside the container to
            # safely edit the file use base64 or repr to avoid quote-escaping
            # issues in bash commands
            container_script = f"""
filepath = "{filepath}"
old_str = {repr(old_str)}
new_str = {repr(new_str)}
try:
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    if old_str not in content:
        print(f"Error: '{{old_str}}' not found in {{filepath}}.")
    else:
        new_content = content.replace(old_str, new_str)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Successfully edited {{filepath}}.")
except Exception as e:
    print(f"Error editing file: {{e}}")
"""
            return SweBenchTools._run_container_command(container_script)

        # --- Local Execution (if running directly inside the container) ---
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            if old_str not in content:
                return f"Error: '{old_str}' not found in {filepath}."

            new_content = content.replace(old_str, new_str)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            return (
                f"Successfully edited {filepath}.\n"
                f"Replaced:\n{old_str}\n"
                f"With:\n{new_str}\n"
            )
        except Exception as e:
            return f"Error editing file: {e}"

    @staticmethod
    def list_files(directory: str = "/testbed", pattern: str = ".*") -> str:
        """List files matching a pattern inside the container,
          excluding sensitive files."""
        # If running on host bridging to container),
        # run a python script inside the container to do the walking securely.
        if not SweBenchTools._is_docker_env():
            # Python snippet to execute inside the container
            container_script = f"""
import os, re
directory = "{directory}"
sensitive_patterns = {Toolset.SENSITIVE_PATTERNS}
regex = re.compile(r"{pattern}")
results = []
for item in os.listdir(directory):
    full_path = os.path.join(directory, item)
    is_dir = os.path.isdir(full_path)
    display_name = item + ("/" if is_dir else "")
    if (not any(re.search(p, item) for p in sensitive_patterns)
            and regex.search(item)):
        results.append(display_name)

print("\\n".join(sorted(results)) if results else "No files found.")
"""
            # Execute it via docker exec
            return SweBenchTools._run_container_command(container_script)

        # --- Local Execution (if running directly inside the container) ---
        try:
            directory = Toolset._get_secure_path(directory)
            results = []
            regex = re.compile(pattern)

            for item in os.listdir(directory):
                full_path = os.path.join(directory, item)
                is_dir = os.path.isdir(full_path)
                display_name = item + ("/" if is_dir else "")
                if (not any(re.search(p, item) for p
                    in Toolset.SENSITIVE_PATTERNS)
                        and regex.search(item)):
                    results.append(display_name)

            return ("\n".join(sorted(results)) if results
                    else "No files found.")
        except Exception as e:
            return f"Error listing files: {e}"

    @staticmethod
    def _run_container_command(container_script: str) -> str:
        container_id = os.getenv("ACTIVE_SWEBENCH_CONTAINER")
        if not container_id:
            return "Error: No active SWE-bench container ID set."

        try:
            res = subprocess.run(
                ["docker", "exec", "-i", "-w", "/testbed",
                 container_id, "python3"],
                input=container_script,
                capture_output=True, text=True, timeout=60
            )
            return f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        except Exception as e:
            return f"Docker exec error: {e}"

    @staticmethod
    def run_command(command: str, workdir: str = "/testbed") -> str:
        """Executes a shell command inside the container's 'testbed'
          conda environment."""
        import subprocess
        import os

        # Security check: ensure workdir starts with ROOT (/testbed)
        if not workdir.startswith(Toolset.ROOT):
            workdir = Toolset.ROOT
        # Always activate conda 'testbed' if available inside the container
        wrapped_cmd = (
            "if [ -f /opt/miniconda3/bin/activate ]; then "
            "source /opt/miniconda3/bin/activate && conda activate testbed; "
            "fi && " + command
        )

        container_id = os.getenv("ACTIVE_SWEBENCH_CONTAINER")
        if container_id:
            try:
                process = subprocess.run(
                    ["docker", "exec", "-w", workdir,
                     container_id, "bash", "-c", wrapped_cmd],
                    capture_output=True,
                    text=True,
                    timeout=120
                )

                if process.returncode == 0:
                    if (not process.stdout.strip()
                            and not process.stderr.strip()):
                        return ("SUCCESS: Command executed successfully with"
                                " no output.")
                    return f"SUCCESS (Exit Code 0):\nSTDOUT:\n"\
                        f"{process.stdout}\nSTDERR:\n{process.stderr}"
                else:
                    return f"FAILED (Exit Code {process.returncode}):\n"\
                        f"STDOUT:\n{process.stdout}\nSTDERR:\n{process.stderr}"

            except subprocess.TimeoutExpired:
                return "FAILED: Command timed out after 120 seconds."
            except Exception as e:
                return f"Docker exec error: {e}"

        # --- Local Execution Fallback (for MBPP or non-Docker) ---
        try:
            process = subprocess.run(
                ["bash", "-c", command],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=120
            )
            if process.returncode == 0:
                if not process.stdout.strip() and not process.stderr.strip():
                    return "SUCCESS: Command executed successfully " \
                            "with no output."
                return f"SUCCESS (Exit Code 0):\nSTDOUT:\n{process.stdout}\n"\
                    "STDERR:\n{process.stderr}"
            else:
                return f"FAILED (Exit Code {process.returncode}):\nSTDOUT:\n" \
                        f"{process.stdout}\nSTDERR:\n{process.stderr}"
        except Exception as e:
            return f"Command execution failed: {e}"

    @staticmethod
    def get_patch() -> str:
        """Retrieves the unified git diff of changes. Bridges to Docker
          if not local."""
        import subprocess
        import os

        # Mandatory command from PDF (Page 17): 'git -c core.fileMode=false
        # diff'
        git_cmd = ['git', '-c', 'core.fileMode=false', 'diff']

        if not SweBenchTools._is_docker_env():
            container_id = os.getenv("ACTIVE_SWEBENCH_CONTAINER")
            if not container_id:
                return "Error: No active SWE-bench container ID" \
                    "found for get_patch."

            try:
                # Execute git diff inside the container at /testbed
                res = subprocess.run(
                    ["docker", "exec", "-w", Toolset.ROOT,
                     container_id] + git_cmd,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if res.returncode != 0:
                    return f"Error getting patch: {res.stderr}"
                return res.stdout
            except Exception as e:
                return f"Docker execution failed for get_patch: {e}"

        # --- Local Execution (if running directly inside the container) ---
        try:
            result = subprocess.run(
                git_cmd,
                cwd=Toolset.ROOT,
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode != 0:
                return f"Error getting patch: {result.stderr}"
            return result.stdout
        except Exception as e:
            return f"Failed to get patch: {e}"

    @staticmethod
    def __get_testbed_root() -> Path:
        # Start from the current file's directory
        current_dir = Path(__file__).resolve().parent
        target_dir = current_dir.parent / Toolset.ROOT
        # Look at the current directory and all its parents
        if target_dir.is_dir():
            return target_dir
        else:
            raise Exception(f"{Toolset.ROOT} not found")

    @staticmethod
    def run_tests() -> str:
        """Executes the official (or extracted fast) test script."""
        eval_script = os.getenv("SWE_EVAL_SCRIPT")
        if not eval_script:
            return "FAILED: SWE_EVAL_SCRIPT environment variable is not set."
        return SweBenchTools.run_command(eval_script, Toolset.ROOT)

    @staticmethod
    def search_function_or_class_definition_in_code(name: str) -> str:
        safe_name = re.escape(name)
        pattern = rf"^\s*(?:(?:async\s+)?def|class)\s+{safe_name}\s*[\(:]"
        return SweBenchTools.search_code(pattern=pattern,
                                         file_pattern=r"\.py$")

    @staticmethod
    def find_references(name: str, filepath: str, line: int) -> str:
        """Find all usages of a symbol (function or class), bridging to Docker
          if needed."""
        safe_name = re.escape(name)

        # Resolve real path safely (handles Docker vs Host if necessary)
        if SweBenchTools._is_docker_env():
            real_path = os.path.realpath(filepath)
        else:
            # If bridging to Docker, we normalize the path relative to /testbed
            real_path = (filepath if filepath.startswith("/testbed") else
                         os.path.normpath(os.path.join("/testbed", filepath)))

        pattern = rf"\b{safe_name}\b"
        code = SweBenchTools.search_code(pattern=pattern,
                                         file_pattern=r"\.py$")
        if code == "No matches found." or code.startswith("Search error:"):
            return code

        results = []
        for entry in code.splitlines():
            loc = entry.split(" ", 1)[0]
            if ":" in loc:
                matched_path, matched_line = loc.rsplit(":", 1)

                # Normalize matched path for comparison
                matched_real_path = (matched_path if
                                     SweBenchTools._is_docker_env()
                                     else os.path.normpath(matched_path))

                if (matched_real_path == real_path
                        and matched_line == str(line)):
                    continue
            results.append(entry)

        return "\n".join(results) if results else "No matches found."

    @staticmethod
    def search_code(pattern: str, file_pattern: str = ".*") -> str:
        """Grep-like search strictly restricted to the workspace directory."""

        # Helper to validate paths against sandbox rules
        def is_safe_path(target_path: str, base_dir: str) -> bool:
            abs_base = os.path.abspath(base_dir)
            abs_target = os.path.abspath(target_path)
            # Ensure target is strictly inside base and exists
            return (abs_target.startswith(abs_base)
                    and os.path.exists(abs_target))

        if not SweBenchTools._is_docker_env():
            # Bridge to Docker with explicit path validation
            # built into the container script
            container_script = f"""
import os, re
from pathlib import Path

pattern = {repr(pattern)}
file_pattern = {repr(file_pattern)}
search_root = os.path.abspath("{Toolset.ROOT}")
sensitive_patterns = {Toolset.SENSITIVE_PATTERNS}
results = []

try:
    regex = re.compile(pattern)
    f_regex = re.compile(file_pattern)
    for root, _, filenames in os.walk(search_root):
        for filename in filenames:
            path = os.path.abspath(os.path.join(root, filename))

            # STRICT PATH RESTRICTION CHECK
            if not path.startswith(search_root):
                continue

            rel_path = os.path.relpath(path, search_root)

            if any(re.search(p, rel_path) for p in sensitive_patterns):
                continue
            if not f_regex.search(rel_path):
                continue

            try:
                with open(path, "r", encoding="utf-8") as f:
                    for i, line in enumerate(f, 1):
                        if regex.search(line):
                            results.append(f"{{path}}:{{i}} {{line.strip()}}")
            except (UnicodeDecodeError, PermissionError):
                continue

    print("\\n".join(results) if results else "No matches found.")
except Exception as e:
    print(f"Search error: {{e}}")
"""
            return SweBenchTools._run_container_command(container_script)

        # --- Local Execution (Strict Path Enforcement) ---
        results = []
        try:
            search_root = os.path.abspath(SweBenchTools.__get_testbed_root())
        except Exception:
            return f"Error: Search root {Toolset.ROOT} does not exist."

        try:
            regex = re.compile(pattern)
            f_regex = re.compile(file_pattern)

            for root, _, filenames in os.walk(search_root):
                for filename in filenames:
                    path = os.path.abspath(os.path.join(root, filename))
                    # STRICT PATH RESTRICTION CHECK:
                    # Prevent directory traversal
                    if not path.startswith(search_root):
                        continue
                    rel_path = os.path.relpath(path, search_root)
                    if any(re.search(p, rel_path)
                           for p in Toolset.SENSITIVE_PATTERNS):
                        continue
                    if not f_regex.search(rel_path):
                        continue
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            for i, line in enumerate(f, 1):
                                if regex.search(line):
                                    results.append(
                                        f"{path}:{i} {line.strip()}")
                    except (UnicodeDecodeError, PermissionError):
                        continue
            return "\n".join(results) if results else "No matches found."
        except Exception as e:
            return f"Search error: {e}"

# @staticmethod
    # def _run_eval_script(command: str, workdir: str = "/testbed") -> str:
    #     """Executes a shell command. Bridges to Docker container if running
    #  on host."""
    #     import subprocess

    #     # bridging from host to Docker container:
    #     container_id = os.getenv("ACTIVE_SWEBENCH_CONTAINER")
    #     if container_id:
    #         try:
    #             # Run the command inside the Docker container using docker
    #  exec
    #             process = subprocess.run(
    #                 ["docker", "exec", "-w", workdir, container_id, "bash",
    # "-c", command],
    #                 capture_output=True,
    #                 text=True,
    #                 timeout=120
    #             )

    #             if process.returncode == 0:
    #                 if not process.stdout.strip() and not
    # process.stderr.strip():
    #                     return "SUCCESS: Command executed successfully with
    # no output (All tests passed)."
    #                 return f"SUCCESS (Exit Code 0):\nSTDOUT:
    # \n{process.stdout}\nSTDERR:\n{process.stderr}"
    #             else:
    #                 return f"FAILED (Exit Code {process.returncode})
    # :\nSTDOUT:\n{process.stdout}\nSTDERR:\n{process.stderr}"
    #         except subprocess.TimeoutExpired:
    #             return "FAILED: Command timed out after 120 seconds."
    #         except Exception as e:
    #             return f"Docker exec error: {e}"

    #     # --- Local Execution ---
    #     try:
    #         process = subprocess.run(
    #             ["bash", "-c", command],
    #             cwd=workdir,
    #             capture_output=True,
    #             text=True,
    #             timeout=120
    #         )
    #         if process.returncode == 0:
    #             if not process.stdout.strip() and not process.stderr
    # .strip():
    #                 return "SUCCESS: Command executed successfully with
    #  no output (All tests passed)."
    #             return f"SUCCESS (Exit Code 0):\nSTDOUT:\n{process.stdout}
    # \nSTDERR:\n{process.stderr}"
    #         else:
    #             return f"FAILED (Exit Code {process.returncode}):\nSTDOUT:
    # \n{process.stdout}\nSTDERR:\n{process.stderr}"

    #     except subprocess.TimeoutExpired:
    #         return "FAILED: Command timed out after 120 seconds."
    #     except Exception as e:
    #         return f"Command execution failed: {e}"
    #     except Exception as e:
    #         return f"Command execution failed: {e}"
