import time
import httpx
from typing import List, Dict, Optional
from student.schema import StepMetrics


class LLMClient:
    def __init__(
        self,
        model_name: str,
        api_url: str,
        api_keys: List[str],
        disable_stop: bool = False
    ) -> None:
        self.model_name = model_name
        self.api_url = api_url
        self.api_keys = api_keys
        self.current_key_idx = 0
        self.disable_stop = disable_stop

    def _get_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_keys[self.current_key_idx]}",
            "Content-Type": "application/json"
        }

    def _rotate_key(self) -> None:
        self.current_key_idx = (self.current_key_idx + 1) % len(self.api_keys)

    def request(
        self,
        messages: List[Dict[str, str]],
        step_idx: int,
        stop_sequences: Optional[List[str]] = None
    ) -> StepMetrics:
        """Performs a request with retry logic and token rotation."""
        payload = {
            "model": self.model_name,
            "messages": messages,
            "stop": stop_sequences or ["Observation:", "<end_code>"],
            "temperature": 0.0,  # Coding agents require determinism
        }
        if not self.disable_stop:
            payload["stop"] = stop_sequences or ["Observation:", "<end_code>"]

        start_time = time.time()
        retries = 0

        while retries < len(self.api_keys) * 3:
            try:
                with httpx.Client(timeout=60.0) as client:
                    response = client.post(
                        self.api_url,
                        headers=self._get_headers(),
                        json=payload
                    )

                if response.status_code == 429:  # Rate limit
                    print(response.text)
                    retry_after = float(
                        response.headers.get("retry-after", 10)
                    )
                    print(f"Rate limit (429), waiting {retry_after}s...")
                    time.sleep(min(retry_after + 5, 60))
                    self._rotate_key()
                    retries += 1
                    continue

                # if response.status_code == 503:
                print("DEBUG ERROR:", response.json())
                response.raise_for_status()
                data = response.json()
                print(f"llm data: {data}")
                msg = data["choices"][0]["message"]
                content = msg.get("content") or ""
                usage = data.get("usage", {})

                return StepMetrics(
                    step=step_idx,
                    input_tokens=usage.get("prompt_tokens", 0),
                    output_tokens=usage.get("completion_tokens", 0),
                    request_time_ms=(time.time() - start_time) * 1000,
                    api_url=self.api_url,
                    model_name=self.model_name,
                    llm_output=content,
                    retries=retries
                )
            except Exception as e:
                retries += 1
                self._rotate_key()
                if retries >= len(self.api_keys) * 2:
                    raise RuntimeError(
                        f"LLM Request failed after retries: {e}"
                    )

        raise RuntimeError(
            "LLM Request failed: rate limit (429) exceeded after retries"
        )
