import re
import time
import json
from typing import List, Optional, Tuple, Dict
from student.schema import SolutionOutput, StepMetrics
from student.sandbox import Sandbox
from student.llm_client import LLMClient


class Orchestrator:
    def __init__(
        self,
        llm: LLMClient,
        sandbox: Sandbox,
        system_prompt: str,
        max_iterations: int = 3,
        max_input_tokens: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        max_time_seconds: Optional[float] = None,
    ) -> None:
        self.llm = llm
        self.sandbox = sandbox
        self.max_iterations = max_iterations
        self.max_input_tokens = max_input_tokens
        self.max_output_tokens = max_output_tokens
        self.max_time_seconds = max_time_seconds
        # DYNAMIC INJECTION:
        # Get the tool manual from the sandbox and append it to the prompt
        tool_manual = self.sandbox.get_tool_manual()
        self.full_system_prompt = f"{system_prompt}\n\n{tool_manual}"

    def _extract_code(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """Extracts Python code from various formats."""
        # 1. Standard Markdown blocks
        match = re.search(r"```python\n(.*?)\n```", text, re.DOTALL)
        if match:
            return match.group(1), None

        # 2. Custom tags mentioned
        match = re.search(r"<code>(.*?)</code>", text, re.DOTALL)
        if match:
            return match.group(1), None

        # 3. Malformed: missing 'python' language tag
        match = re.search(r"```\s*\n(.*?)\n```", text, re.DOTALL)
        if match:
            return match.group(1), (
                "Warning: Code block was malformed (missing 'python' tag), "
                "but was interpreted anyway. Always use ```python ... ```."
            )

        # 4. Malformed: unclosed ```python block
        match = re.search(r"```(?:python)?\s*\n(.+)", text, re.DOTALL)
        if match:
            return match.group(1).strip(), (
                "Warning: Code block was malformed (missing closing ```), "
                "but was interpreted anyway. Always close blocks with ```."
            )
        # 3. XML <tool_call>...<arg_key> format
        xml_code = self._extract_xml_tool_calls(text)
        if xml_code:
            return xml_code, None

        return None, None

    def _truncate_observation(self, text: str, max_chars: int = 5000) -> str:
        """Truncates overly long tool outputs (head + tail) to save tokens."""
        if len(text) <= max_chars or "FINAL_ANSWER_TRIGGERED:" in text:
            return text
        half = max_chars // 2
        omitted = len(text) - max_chars
        notice = (
            f"\n\n... [Tool output was truncated due to size limits: "
            f"{omitted} chars omitted out of {len(text)}. "
            f"Narrow your search.] ...\n\n"
        )
        return text[:half] + notice + text[-half:]

    def _check_token_limits(
        self, running_in: int, running_out: int
    ) -> Optional[str]:
        if (
            self.max_input_tokens is not None
            and running_in >= self.max_input_tokens
        ):
            return f"Input token limit ({self.max_input_tokens}) reached."
        if (
            self.max_output_tokens is not None
            and running_out >= self.max_output_tokens
        ):
            return f"Output token limit ({self.max_output_tokens}) reached."
        return None

    def solve(self, task_id: str, problem_desc: str) -> SolutionOutput:
        print(self.full_system_prompt)
        print(problem_desc)
        # exit()
        messages = [
            {"role": "system", "content": self.full_system_prompt},
            {"role": "user", "content": problem_desc}
        ]

        steps: List[StepMetrics] = []
        start_time = time.time()
        final_solution = ""
        success = False
        error: Optional[str] = None
        running_input_tokens = 0
        running_output_tokens = 0

        for i in range(1, self.max_iterations + 1):
            if (
                self.max_time_seconds is not None
                and (time.time() - start_time) >= self.max_time_seconds
            ):
                error = f"Timeout limit ({self.max_time_seconds}s) reached."
                break

            # Build the token-optimized message history
            context_to_send = self._build_optimized_context(
                messages, keep_last_n=2
            )
            # 1. Get LLM Response (Thought + Code)
            step_metrics = self.llm.request(context_to_send, i)
            running_input_tokens += step_metrics.input_tokens
            running_output_tokens += step_metrics.output_tokens
            print(f"llm:\n{step_metrics.llm_output}")
            # 2. Extract Code
            code, format_warning = self._extract_code(step_metrics.llm_output)
            print(f"Extracted code: \n{code}")
            step_metrics.sandbox_input = code or ""

            if not code:
                if not step_metrics.llm_output.strip():
                    step_metrics.sandbox_output = (
                        "Error: Empty response (possibly blocked native tool "
                        "call). Do NOT use native tool/function calling. "
                        "Always write plain text with a ```python ... ``` "
                        "markdown code block."
                    )
                else:
                    step_metrics.sandbox_output = (
                        "Error: No valid code block found. Wrap ALL Python "
                        "code (including final_answer(...)) in "
                        "```python ... ```."
                    )
                steps.append(step_metrics)
                error = self._check_token_limits(
                    running_input_tokens, running_output_tokens
                )
                if error:
                    break
                messages.append(
                    {"role": "assistant", "content": step_metrics.llm_output}
                )
                messages.append(
                    {"role": "user", "content": step_metrics.sandbox_output}
                )
                continue

            # 3. Execute in Sandbox (Observation)
            observation = self.sandbox.run_code(code)
            if not observation.strip():
                observation = "Code executed with no output. Run tests"
            observation = self._truncate_observation(observation)
            if format_warning:
                observation = f"{format_warning}\n\n{observation}"
            print(f"Observations: \n {observation}")
            step_metrics.sandbox_output = observation
            steps.append(step_metrics)

            # Check for termination
            if "FINAL_ANSWER_TRIGGERED:" in observation:
                candidate = observation.split(
                    "FINAL_ANSWER_TRIGGERED:", 1
                )[1].strip()
                if not candidate:
                    observation = (
                        "Error: Empty final_answer. Edit the repository "
                        "files and verify tests before calling "
                        "final_answer(get_patch())."
                    )
                    step_metrics.sandbox_output = observation
                else:
                    success = True
                    final_solution = candidate
                    break

            error = self._check_token_limits(
                running_input_tokens, running_output_tokens
            )
            if error:
                break

            # 4. Feed back to loop
            messages.append(
                {"role": "assistant", "content": step_metrics.llm_output}
            )
            messages.append(
                {"role": "user", "content": f"Observation: {observation}"}
            )

        return SolutionOutput(
            task_id=task_id,
            benchmark="mbpp",  # Default for now
            success=success,
            solution=final_solution,
            system_prompt=self.full_system_prompt,
            iterations=len(steps),
            total_requests=sum(1 + s.retries for s in steps),
            total_input_tokens=sum(s.input_tokens for s in steps),
            total_output_tokens=sum(s.output_tokens for s in steps),
            total_time_seconds=time.time() - start_time,
            steps=steps,
            error=error,
        )

    def _parse_arg_value(self, raw_val: str) -> str:
        """Converts a raw XML arg value into a safe Python literal string."""
        stripped = raw_val.strip()
        try:
            # Handles numbers (1, 50), booleans (true/false), lists, dicts
            parsed = json.loads(stripped)
            return repr(parsed)
        except json.JSONDecodeError:
            # Falls back to safely quoted string (e.g., 'ls /testbed')
            return repr(stripped)

    def _extract_xml_tool_calls(self, text: str) -> Optional[str]:
        """Converts <tool_call> XML blocks to Python calls."""
        if "<tool_call>" not in text:
            return None

        # Handle case where stop_sequences stripped the closing </tool_call>
        normalized = text
        if normalized.count("<tool_call>") > normalized.count("</tool_call>"):
            normalized += "</tool_call>"

        blocks = re.findall(
            r"<tool_call>(.*?)</tool_call>", normalized, re.DOTALL
        )
        if not blocks:
            return None

        python_calls: List[str] = []
        arg_pattern = re.compile(
            r"<arg_key>(.*?)</arg_key>\s*<arg_value>(.*?)</arg_value>",
            re.DOTALL,
        )

        for block in blocks:
            # Function name is everything before the first <arg_key>
            name_part = block.split("<arg_key>", 1)[0].strip()
            if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name_part):
                continue

            args: List[str] = []
            for key, val in arg_pattern.findall(block):
                clean_key = key.strip()
                py_val = self._parse_arg_value(val)
                args.append(f"{clean_key}={py_val}")

            python_calls.append(f"{name_part}({', '.join(args)})")

        return "\n".join(python_calls) if python_calls else None

    def _build_optimized_context(
            self,
            messages: List[Dict[str, str]],
            keep_last_n: int = 2
            ) -> List[Dict[str, str]]:
        """
        Keeps System Prompt, User Task, and Assistant thoughts/code intact,
        truncating older Observation messages beyond the last N turns.
        """
        if len(messages) <= 2 + (keep_last_n * 2):
            return messages

        optimized = []
        # Always keep System Prompt (idx 0) and Initial Task (idx 1)
        optimized.append(messages[0])
        optimized.append(messages[1])

        # Remaining messages alternate: Assistant -> User (Observation)
        history = messages[2:]

        # Cutoff index (each turn is 2 messages: assistant + user)
        cutoff = len(history) - (keep_last_n * 2)

        for idx, msg in enumerate(history):
            # If it's an older User message (Observation) before the cutoff:
            if idx < cutoff and msg["role"] == "user":
                # Keep a tiny placeholder instead of the massive dump
                optimized.append({
                    "role": "user",
                    "content": (
                        "Observation: [Previous output truncated "
                        "to save tokens.]"
                    ),
                })
            else:
                optimized.append(msg)

        return optimized
