import os
import json
import sys
import argparse
import subprocess
from student.schema import SWEBenchTaskInput, SolutionOutput, SandboxConfig
from student.orchestrator import Orchestrator
from student.llm_client import LLMClient
from student.sandbox import Sandbox
from dotenv import load_dotenv

def setup_git_safety():
    """Fixes 'detected dubious ownership' by marking the repo as safe."""
    try:
        subprocess.run(["git", "config", "--global", "--add", "safe.directory", "/testbed"], check=True)
    except Exception as e:
        print(f"Warning: Could not set git safe directory: {e}")

def main() -> None:
    setup_git_safety()
    parser = argparse.ArgumentParser(description="Agent Smith SWE-bench Agent")
    parser.add_argument("--task-file", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--provider-url", required=True)
    parser.add_argument("--prompt-variant", default="optimized")
    parser.add_argument("--disable-stop", action="store_true")
    args = parser.parse_args()
    # Load the variables from the .env file
    load_dotenv()
    # 1. Load configuration
    url_lower = args.provider_url.lower()
    if "openrouter" in url_lower:
        env_name = "OPENROUTER_API_KEY"
    elif "generativelanguage.googleapis.com" in url_lower or "gemini" in url_lower:
        env_name = "GEMINI_API_KEY"
    elif "github" in url_lower:
        env_name = "GITHUB_API_KEY"
    else:
        env_name = "GROQ_API_KEY"
    
    api_key_str = os.getenv(env_name) or os.getenv("OPENROUTER_API_KEY") or os.getenv("GROQ_API_KEY") or ""
    if not api_key_str:
        print(f"Error: {env_name} not found.")
        sys.exit(1)
    api_keys = [k.strip() for k in api_key_str.split(",") if k.strip()]
    

    with open(args.task_file, "r") as f:
        task = SWEBenchTaskInput(**json.load(f))
    llm = LLMClient(args.model_name, args.provider_url, api_keys)
    # Configuration for SWE-bench (Higher limits than MBPP)
    config = SandboxConfig(
        max_execution_time_seconds=900,  # 15 minutes per task
        allowed_directories=["/testbed", "/tmp/agent"]
    )
    os.environ["SWE_EVAL_SCRIPT"] = task.eval_script
    sandbox = Sandbox(config)
    sandbox.connect_mcp("mcp_tools_swebench.py")
    if args.prompt_variant == "baseline":
        SWE_PROMPT = """You are Agent Smith, a code agent fixing a SWE-bench repository.
    Rules:
    - Work through Thought -> Code -> Observation.
    - Every assistant turn must contain one executable Python code block.
    - Edit the relevant files and verify with run_tests().
    - When solved, call final_answer(get_patch()).
    - Do not use external sources or memorized patches.
    """
    else:
        SWE_PROMPT = """You are Agent Smith, a code agent fixing a SWE-bench repository.
    Rules:
    - Work through Thought -> Code -> Observation.
    - Every assistant turn must contain exactly one executable Python code block.
    - Always wrap tool calls (search_code, search_function_or_class_definition_in_code, find_references, read_file, edit_file, run_tests) in print(...) to observe output.
    - Use search_function_or_class_definition_in_code / find_references / read_file before editing so you locate the exact definition and usages.
    - Make the smallest correct patch. Prefer edit_file for exact replacements.
    - Use run_tests() or focused run_command(...) checks after editing.
    - When solved, call final_answer(get_patch()).
    - Do not use external sources or memorized patches.
    - Do not submit an empty patch.
    Example exploration:
    ```python
    print(search_code(pattern="validate", file_pattern="\\.py$"))
    ```
    <end_code>

    Example final step:
    ```python
    print(run_tests())
    final_answer(get_patch())
    ```
    <end_code>
    """
    hints = task.hints_text or "(none)"
    USER_PROMPT= f"""Fix this SWE-bench task.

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
        max_iterations=30
    )
    
    try:
        print(f"Solving {task.instance_id}...")
        result = orchestrator.solve(task.instance_id, USER_PROMPT)
        result.benchmark = "swebench"
        
        # Save output
        with open(args.output, "w") as f:
            f.write(result.model_dump_json(indent=2))
        
        print(f"Done. Success: {result.success}")
    except Exception as e:
        print(f"Solving task warning: {e}")
        err_result = SolutionOutput(
            task_id=task.instance_id,
            benchmark="swebench",
            success=False,
            solution="",
            system_prompt=SWE_PROMPT,
            iterations=0,
            total_requests=0,
            total_input_tokens=0,
            total_output_tokens=0,
            total_time_seconds=0.0,
            error=str(e),
        )
        with open(args.output, "w") as f:
            f.write(err_result.model_dump_json(indent=2))
    
    finally:
        # Always clean up, even if the agent crashes
        cleanup_workspace()

def cleanup_workspace():
    """Requirement: Clean up the environment after execution (Page 17)."""
    print("Cleaning up workspace...")
    try:
        subprocess.run(["git", "reset", "--hard"], cwd="/testbed", check=True)
        # subprocess.run(["git", "clean", "-fd"], cwd="/testbed", check=True)
    except Exception as e:
        print(f"Cleanup warning: {e}")
if __name__ == "__main__":
    main()