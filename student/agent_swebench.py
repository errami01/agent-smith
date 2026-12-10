import os
import json
import signal
import sys
import argparse
import subprocess
from student.schema import SWEBenchTaskInput, SandboxConfig
from student.orchestrator import Orchestrator
from student.llm_client import LLMClient
from student.sandbox import Sandbox
from dotenv import load_dotenv
from pathlib import Path
from types import FrameType
from typing import Optional


def start_swebench_container(
        docker_image: str
        ) -> str:
    """Spins up the SWE-bench container in the background and returns ID."""
    print(f"Starting Docker container: {docker_image}...")
    # Run container in detached mode so it stays alive
    result = subprocess.run(
        ["docker", "run", "-d", "--rm", docker_image, "sleep", "infinity"],
        capture_output=True, text=True, check=True
    )
    container_id = result.stdout.strip()
    print(f"Container started: {container_id}")
    return container_id


def stop_swebench_container(container_id: str):
    """Stops and removes the SWE-bench container."""
    if container_id:
        print(f"Stopping Docker container: {container_id}...")
        subprocess.run(
            ["docker", "rm", "-f", container_id], capture_output=True
        )

# def setup_git_safety():
#     """Fixes 'detected dubious ownership' by marking the repo as safe."""
#     try:
#         subprocess.run(
#             ["git", "config", "--global", "--add",
#              "safe.directory", "/testbed"],
#             check=True,
#         )
#     except Exception as e:
#         print(f"Warning: Could not set git safe directory: {e}")


def extract_test_command(eval_script: str) -> str:
    """
    Extracts the exact test execution command sitting between
    '>>>>> Start Test Output' and '>>>>> End Test Output' in SWE-bench
    eval scripts.
    """
    lines = eval_script.splitlines()
    for i, line in enumerate(lines):
        if ">>>>> Start Test Output" in line and i + 1 < len(lines):
            # Return the line right after Start Test Output
            test_cmd = lines[i + 1].strip()
            if (test_cmd and
                    not test_cmd.startswith(": '>>>>> End Test Output")):
                return test_cmd

    # Fallback if markers aren't present
    for line in lines:
        line = line.strip()
        markers = ("pytest", "bin/test", "runtests.py", "manage.py test")
        if any(k in line for k in markers):
            return line
    return "pytest"


def _handle_sigterm(signum: int, frame: Optional[FrameType]) -> None:
    """Exit cleanly on SIGTERM so finally blocks still run."""
    raise SystemExit(1)


def main() -> None:
    signal.signal(signal.SIGTERM, _handle_sigterm)
    # setup_git_safety()
    parser = argparse.ArgumentParser(description="Agent Smith SWE-bench Agent")
    parser.add_argument("--task-file", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-name", default="qwen/qwen3.8-27b")
    parser.add_argument(
        "--provider-url",
        default="https://api.groq.com/openai/v1/chat/completions",
    )
    parser.add_argument("--prompt-variant", default="optimized")
    parser.add_argument("--disable-stop", action="store_true")
    args = parser.parse_args()
    # Load the variables from the .env file
    load_dotenv()
    # 1. Load configuration
    url_lower = args.provider_url.lower()
    if "openrouter" in url_lower:
        env_name = "OPENROUTER_API_KEY"
    elif (
        "generativelanguage.googleapis.com" in url_lower
        or "gemini" in url_lower
    ):
        env_name = "GEMINI_API_KEY"
    else:
        env_name = "GROQ_API_KEY"

    api_key_str = (
        os.getenv(env_name)
        or os.getenv("OPENROUTER_API_KEY")
        or os.getenv("GROQ_API_KEY")
        or ""
    )
    if not api_key_str:
        print(f"Error: {env_name} not found.")
        sys.exit(1)
    api_keys = [k.strip() for k in api_key_str.split(",") if k.strip()]

    with open(args.task_file, "r") as f:
        task = SWEBenchTaskInput(**json.load(f))
    inside_container = (
        os.path.exists("/testbed")
        and not os.getenv("ACTIVE_SWEBENCH_CONTAINER")
    )
    container_id = None
    if not inside_container:
        container_id = start_swebench_container(task.docker_image)
        os.environ["ACTIVE_SWEBENCH_CONTAINER"] = container_id
    llm = LLMClient(
        args.model_name,
        args.provider_url,
        api_keys,
        disable_stop=args.disable_stop,
    )
    # Configuration for SWE-bench (Higher limits than MBPP)
    config = SandboxConfig(
        max_execution_time_seconds=900,  # 15 minutes per task
        allowed_directories=["/testbed", "/tmp/agent"]
    )
    fast_test_cmd = extract_test_command(task.eval_script)
    os.environ["SWE_EVAL_SCRIPT"] = fast_test_cmd
    sandbox = Sandbox(config)
    mcp_script = Path(__file__).parent / "mcp_tools_swebench.py"
    sandbox.connect_mcp(str(mcp_script))
    fast_test_cmd = extract_test_command(task.eval_script)

    if args.prompt_variant == "baseline":
        SWE_PROMPT = f"""You are Agent Smith, fixing a SWE-bench repository.
        Rules:
        - Work through Thought -> Code -> Observation.
        - Every assistant turn must contain one executable Python block.
        - Do NOT use native tool/function calling. Write plain text
            with a ```python ... ``` markdown code block.
        -  Run `run_tests()` first to reproduce the bug and see the
          exact failing test and traceback.
        - Use search_code/list_files/read_file to fix the bug.
        - Make the smallest correct patch. Prefer edit_file for
            exact replacements.
        - Use run_tests() or focused checks after editing.
        - When solved, call final_answer(get_patch()).

            Example final step:
            ```python
            final_answer(get_patch())
            ```"""
    else:
        SWE_PROMPT = """You are Agent Smith, a code agent fixing a
        SWE-bench repository.
        Rules:
        - Work through Thought -> Code -> Observation.
        - Every assistant turn must contain exactly one executable
          Python code block.
        - Run `run_tests()` first to reproduce the bug and see the
          exact failing test and traceback.
        - Use search_code/list_files/read_file to fix the bug.
        - Make the smallest correct patch. Prefer edit_file for exact
          replacements.
        - Use run_tests() or focused  checks after editing.
        - When solved, call final_answer(get_patch()).
        Example exploration:
        ```python
        search_code(pattern="validate", file_pattern="\\.py$"))
        ```

    Example final step:
    ```python
    final_answer(get_patch())
    ```
    """
    hints = task.hints_text or "(none)"
    USER_PROMPT = f"""Fix this SWE-bench task.

        repo: {task.repo}
        problem_statement:
        {task.problem_statement}
        hints:
        {hints}
        """

    orchestrator = Orchestrator(
        llm=llm,
        sandbox=sandbox,
        system_prompt=SWE_PROMPT,
        max_iterations=30,
        max_input_tokens=300000,
        max_output_tokens=10000,
        max_time_seconds=900,
    )

    try:
        print(f"Solving {task.instance_id}...")
        result = orchestrator.solve(task.instance_id, USER_PROMPT, "swebench")
        result.benchmark = "swebench"

        # Save output
        with open(args.output, "w") as f:
            f.write(result.model_dump_json(indent=2))

        print(f"Done. Success: {result.success}")
    except Exception as e:
        print(f"Solving task warning: {e}")

    finally:
        # Always clean up, even if the agent crashes
        # cleanup_workspace()
        stop_swebench_container(container_id)


def cleanup_workspace():
    """Requirement: Clean up the environment after execution"""
    print("Cleaning up workspace...")
    try:
        subprocess.run(["git", "reset", "--hard"], cwd="/testbed", check=True)
        # subprocess.run(["git", "clean", "-fd"], cwd="/testbed", check=True)
    except Exception as e:
        print(f"Cleanup warning: {e}")


if __name__ == "__main__":
    main()
