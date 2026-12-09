*This project has been created as part of the 42 curriculum by aberrami, vokotera*

## Description

**Agent Smith** is an autonomous AI software engineering agent capable of reasoning, writing, executing, and refining code to solve algorithmic and real-world debugging challenges. 

Unlike traditional LLM approaches that output a static final answer, Agent Smith operates through a continuous, closed-loop **Thought → Code → Observation** paradigm. It leverages a secure, highly configurable Python sandbox to execute generated code and uses the **Model Context Protocol (MCP)** to interact dynamically with external tools (such as file systems, code search, and test execution environments). 

The project targets two primary benchmarks:
1. **MBPP (Mostly Basic Python Problems):** Solving algorithmic coding tasks.
2. **SWE-bench:** Resolving real-world bug fixes and issues in production repositories via Dockerized environments.

---

## Instructions

### Prerequisites
- **Python 3.10**
- **uv** (Package manager)
- An API key from a supported provider (e.g., OpenRouter, Gemini, Groq) exported as an environment variable.

### Installation
Clone the repository and sync dependencies using `uv`:
```bash
git clone <repository-url>
cd agent_smith
uv sync or make
```
### Configuration
Create a ```.env``` file at the root of your repository and add your API keys:
```ENV
OPENROUTER_API_KEY=your_api_key_here
```
### Execution
1. Running the MBPP Agent
To execute an MBPP task:
```Bash
uv run python -m student.agent_mbpp --task-file mbpp_task.json --output mbpp_solution.json --model-name "qwen/qwen3.8-27b" --provider-url "https://api.groq.com/openai/v1/chat/completions"
```
Example of a mbpp task
```json 
< > mbpp_task.json
{
  "task_id": 123,
  "task_definition": "Write a function to find the maximum of two numbers.",
  "function_definition": "def max_of_two(a, b):",
  "test_imports": [],
  "test_list": [
    "assert max_of_two(5, 10) == 10",
    "assert max_of_two(-1, -5) == -1",
    "assert max_of_two(7, 7) == 7"
  ]
}
```

2. Running the SWE-bench Agent
To execute a SWE-bench task inside the Docker environment:
- Docker run command
```Bash
docker run -it --rm \
  -v $(pwd)/student:/app/student \
  -v $(pwd)/testbed:/testbed \
  -v $(pwd)/test_swebench_task.json:/swebench_task.json \
  --env-file .env \
  myswebench-app /bin/bash
```
- Inside the container run the command
```Bash
uv run python -m student.agent_swebench   --task-file /swebench_task.json   --output /cache/solution.json   --model-name "qwen/qwen3.8-27b"   --provider-url "https://api.groq.com/openai/v1/chat/completions"
```
Example of swebech task:
```json
< > swebench_task.json
{
  "instance_id": "test_001",
  "problem_statement": "The function 'calculate' in main.py returns a string instead of an int. Please fix it.",
  "docker_image": "python:3.10-slim",
  "eval_script": "python -c 'from main import calculate; assert calculate(2, 2) == 4'",
  "hints_text": "Look at the return statement in main.py.",
  "repo": "testbed"
}
```
## System Architecture
Agent Smith is built using a clean, modular architecture separating the agent's reasoning loop from the execution environment and tool interfaces:
- Orchestrator (orchestrator.py): Manages the central while loop, handles multi-turn LLM requests, extracts code blocks, and tracks cumulative token usage and execution metrics.
- LLM Client (llm_client.py): Provides provider-agnostic API calling with automatic multi-token rotation to handle rate limits and quotas.
- Sandbox (sandbox.py): Acts as the primary security boundary between the LLM and the real world.
- MCP Servers (`mcp_tools_mbpp.py`, `mcp_tools_swebench.py`, & `tools.py`): Expose mandatory file system, search, and execution tools via the Model Context Protocol.


```mermaid
flowchart TB
 subgraph User["Agent Host"]
    direction TB
        Agent["Orchestrator"]
        Task["Task Input"]
  end
 subgraph Agent_Core["Agent Core"]
    direction TB
        Sandbox["Secure Sandbox"]
        LLM["LLM API"]
  end
 subgraph Boundaries["Execution Environment"]
    direction TB
        Workspace[("Testbed Repository")]
        Tools["File & Search Tools"]
  end
    Task --> Agent
    LLM -- Python code --> Sandbox
    Tools -- Update --> Workspace
    Agent -- Prompt --> LLM
    Sandbox -- MCP tools --> Tools
    Workspace -- Tests & diff --> Sandbox
    Sandbox -- Patch --> Output["Solution Output"]

    style Output fill:#064e3b,stroke:#34d399,stroke-width:2px,color:#fff
    style Agent_Core fill:#1e293b,stroke:#38bdf8,stroke-width:2px,color:#fff
    style Boundaries fill:#0f172a,stroke:#a855f7,stroke-width:2px,color:#fff
    style User fill:#020617,stroke:#64748b,stroke-width:2px,color:#fff
```

## Agent Loop Explanation
The agent operates through an iterative Thought → Code → Observation cycle:
1. Thought: The LLM receives the system prompt, tool manual, and problem description, and outputs its reasoning along with a Python code block.
2. Code Extraction & Sandbox Execution: The orchestrator extracts the Python code and sends it to the Sandbox. The sandbox executes the code in a restricted namespace.
3. Observation: The execution result (stdout, stderr, or tool output) is captured and fed back into the LLM's message history as an Observation.
4. Termination: The loop continues until the model calls the built-in final_answer(solution) function, or until hard limits (maximum iterations, token caps, or timeouts) are reached.

## Sandbox Design
Running untrusted LLM-generated code presents severe security risks. Agent Smith implements a rigorous sandbox using only standard Python libraries and builtins (no external packages like RestrictedPython):
- Import Restrictions: Uses a strict allowlist. Any unlisted module import (e.g., os, subprocess) raises an ImportError.
- Process Isolation: Code execution runs in a separate subprocess, enabling reliable termination for infinite loops or runaway code via execution timeouts (max_execution_time_seconds).
- Filesystem Boundaries: File access is restricted to authorized directories (e.g., /testbed, /tmp/agent).
- Dynamic Tool Discovery: The sandbox dynamically queries the connected MCP server at runtime to discover tools, generating an automated tool manual that is injected into the LLM system prompt.
- Exception Propagation: Control-flow exceptions like KeyboardInterrupt and SystemExit are correctly propagated for safe shutdown.

## Tool Implementation Details
All mandatory tools are exposed via an MCP server and callable as native Python functions from within the sandbox:

- File System Tools:
    - read_file(filepath, start_line, end_line): Reads file content with explicit line numbers (similar to cat -n).
    - edit_file(filepath, old_str, new_str): Performs precise string replacements.
    - list_files(directory, pattern): Recursively lists files matching a given regex pattern.
- Code Search Tools:
    - `search_code(pattern, file_pattern)`: Grep-like search across the repository.
    - `search_function_or_class_definition_in_code(name)`: Finds the definition of a function or class.
    - `find_references(name, filepath, line)`: Finds all usages of a symbol across the repository.
- Execution Tools:
    - run_command(command, workdir): Executes shell commands in the repository sandbox.
    - get_patch(): Retrieves the unified git diff (git -c core.fileMode=false diff) of all changes made to the repository.
    - run_tests(): Executes the task's official evaluation script.

---

## Benchmark Results and Analysis

We evaluated **5 free-tier LLMs** across **3 providers** (Groq, OpenRouter, and Google AI Studio) on **3 SWE-bench tasks** (`pydata__xarray-4629`, `sympy__sympy-18189`, `django__django-15851`). Full tables, intermediary metrics, and ablation results are documented in [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md).

Key findings:
- **`qwen/qwen3.8-27b` (Groq)** performed best overall, solving `pydata__xarray-4629` (23 iterations, 420.0s) and `sympy__sympy-18189` (18 iterations, 352.2s) with disciplined minimal patches and reliable tool-call formatting, despite rate-limit retries.
- **`nvidia/nemotron-3.5-super-vl` (OpenRouter)** located and edited the bug quickly on `pydata__xarray-4629`, but emitted multiple code blocks per turn and looped on container Python environment errors until hitting the 30-iteration cap.
- **Gemini models (`gemini-4-hydrogen`, `gemini-3.6-flash`)** were limited by Google AI Studio's strict 20 requests/day free-tier quota (`RESOURCE_EXHAUSTED`), and `gemini-4-hydrogen` repeatedly triggered `MALFORMED_FUNCTION_CALL` filters on the OpenAI-compatible endpoint.

---

## Resources

### References
- [Model Context Protocol (MCP) Documentation](https://modelcontextprotocol.io/)
- [SWE-bench Benchmark & Evaluation](https://www.swebench.com/)
- [Executable Code Actions Elicit Better LLM Agents (CodeAct)](https://arxiv.org/abs/2402.01030)
- [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629)

### Use of AI
AI coding assistants were used as a collaborative development aid for:
- Debugging provider-specific API quirks, sandbox isolation edge cases, and `flake8` formatting compliance.
- Reviewing requirement coverage against the project specification and drafting benchmark analysis and documentation sections.

All core architecture, agent loop logic, sandbox security boundaries, MCP tool implementations, and benchmark evaluations were reviewed, tested, and verified by the authors.