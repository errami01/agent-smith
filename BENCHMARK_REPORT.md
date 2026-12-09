
Benchmark Report
================

# 1. Setup

## Models and Providers Compared


Five text/models across three inference providers were selected to compare diverse model families and sizes,accessible on free/developer tiers, while evaluating provider reliability, rate-limit behavior, and latency.

|Model ID|Model Name|Provider|API Key|
| :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|qwen/qwen3.8-27b|https://api.groq.com/openai/v1/chat/completions|GROQ_API_KEY|
|nvidia/nemotron-3.5-super-vl|nvidia/nemotron-3.5-super-vl:free|https://openrouter.ai/api/v1/chat/completions|OPENROUTER_API_KEY|
|gemini-4-hydrogen|gemini-4-hydrogen|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|GEMINI_API_KEY|
|gemini-3.6-flash|gemini-3.6-flash|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|GEMINI_API_KEY|
|baidu/ernie-5.5-flash-preview|baidu/ernie-5.5-flash-preview:free|https://openrouter.ai/api/v1/chat/completions|OPENROUTER_API_KEY|

## Tasks Used and Selection Rationale


Three SWE-bench tasks from distinct Python domains were selected to avoid single-repository bias and test different agent capabilities: scientific data structures (pydata__xarray-4629), symbolic mathematics (sympy__sympy-18189), and web framework database CLI (django__django-15851). Each task requires locating the relevant code in a multi-file codebase, applying a minimal surgical patch, and verifying the fix with the project's test suite.

|Instance ID|Repository|Difficulty|Why Selected|
| :--- | :--- | :--- | :--- |
|pydata__xarray-4629|pydata/xarray|-|Scientific data structures (dict shallow-copy bug in merge_attrs)|
|sympy__sympy-18189|sympy/sympy|-|Symbolic math (diophantine permutation/parameter order bug)|
|django__django-15851|django/django|-|Web framework CLI (dbshell PostgreSQL argument ordering bug)|

# 2. Results Table

|Tag|Model|Task|Pass/Fail|Iterations|Total Input Tokens|Total Output Tokens|Wall-Clock Time (s)|
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
|optimized|qwen/qwen3.8-27b|pydata__xarray-4629|PASS|23|63409|1024|420.01|
|optimized|qwen/qwen3.8-27b|sympy__sympy-18189|PASS|18|51274|1181|352.16|
|optimized|qwen/qwen3.8-27b|django__django-15851|PASS|19|42849|1095|269.63|
|optimized|nvidia/nemotron-3.5-super-vl|pydata__xarray-4629|FAIL|30|149825|5382|82.84|
|optimized|nvidia/nemotron-3.5-super-vl|sympy__sympy-18189|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|nvidia/nemotron-3.5-super-vl|django__django-15851|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|gemini-4-hydrogen|pydata__xarray-4629|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|gemini-4-hydrogen|sympy__sympy-18189|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|gemini-4-hydrogen|django__django-15851|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|gemini-3.6-flash|pydata__xarray-4629|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|gemini-3.6-flash|sympy__sympy-18189|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|gemini-3.6-flash|django__django-15851|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|baidu/ernie-5.5-flash-preview|pydata__xarray-4629|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|baidu/ernie-5.5-flash-preview|sympy__sympy-18189|FAIL (CRASH/QUOTA)|-|-|-|-|
|optimized|baidu/ernie-5.5-flash-preview|django__django-15851|FAIL (CRASH/QUOTA)|-|-|-|-|



Interpretation: Across solved tasks, qwen/qwen3.8-27b spent initial iterations locating or configuring the container test runner (e.g., pytest/numpy environment setup), then located and patched the target file by steps 11-19 and verified with focused tests before calling final_answer(get_patch()).
# 3. Provider Reliability

|Model|Provider|Avg Response Time (ms)|Total Retries|Availability (Completed / Attempted)|
| :--- | :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|https://api.groq.com/openai/v1/chat/completions|15942.2|46|3/3 (100%)|
|nvidia/nemotron-3.5-super-vl|https://openrouter.ai/api/v1/chat/completions|2318.1|0|1/3 (33%)|
|gemini-4-hydrogen|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|-|0|0/3 (0%)|
|gemini-3.6-flash|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|-|0|0/3 (0%)|
|baidu/ernie-5.5-flash-preview|https://openrouter.ai/api/v1/chat/completions|-|0|0/3 (0%)|



Interpretation: Across solved tasks, qwen/qwen3.8-27b spent initial iterations locating or configuring the container test runner (e.g., pytest/numpy environment setup), then located and patched the target file by steps 11-19 and verified with focused tests before calling final_answer(get_patch()).
# 4. Intermediary Metrics


Exploration efficiency (first step reading/editing a file in the final patch) and submission discipline (iterations between first passing tests and final_answer).

|Tag|Model|Task|First Patch-File Read/Edit Step|Submission Discipline (Steps After Pass)|
| :--- | :--- | :--- | :--- | :--- |
|optimized|qwen/qwen3.8-27b|pydata__xarray-4629|19|18 (pass@5 -> submit@23)|
|optimized|qwen/qwen3.8-27b|sympy__sympy-18189|11|17 (pass@1 -> submit@18)|
|optimized|qwen/qwen3.8-27b|django__django-15851|15|9 (pass@10 -> submit@19)|
|optimized|nvidia/nemotron-3.5-super-vl|pydata__xarray-4629|-|-|



Interpretation: Across solved tasks, qwen/qwen3.8-27b spent initial iterations locating or configuring the container test runner (e.g., pytest/numpy environment setup), then located and patched the target file by steps 11-19 and verified with focused tests before calling final_answer(get_patch()).
# 5. Ablation Study


Before/after comparison on the same model and tasks: 'baseline' disables stop sequences (--disable-stop) and uses a minimal prompt without few-shot examples, while 'optimized' enables stop sequences (['Observation:', '<end_code>']) and includes few-shot exploration and submission examples.

|Model|Task|Before (baseline)|After (optimized)|Delta|
| :--- | :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|pydata__xarray-4629|NOT RUN|PASS, 23 iters, 420.0s|-|
|qwen/qwen3.8-27b|sympy__sympy-18189|NOT RUN|PASS, 18 iters, 352.2s|-|
|qwen/qwen3.8-27b|django__django-15851|PASS, 26 iters, 473.2s|PASS, 19 iters, 269.6s|-7 iters,-203.5s|
|nvidia/nemotron-3.5-super-vl|pydata__xarray-4629|NOT RUN|FAIL, 30 iters, 82.8s|-|



Interpretation: Across solved tasks, qwen/qwen3.8-27b spent initial iterations locating or configuring the container test runner (e.g., pytest/numpy environment setup), then located and patched the target file by steps 11-19 and verified with focused tests before calling final_answer(get_patch()).
# 6. Conclusions

## Selected Model(s) for Final Pipeline

- **qwen/qwen3.8-27b** (https://api.groq.com/openai/v1/chat/completions): 3/3 passed, avg 20.0 iterations.



Rationale: qwen/qwen3.8-27b achieved 100% completion (3/3 PASS) with compact output (~1.1k tokens/task) and consistent single-block tool formatting despite 46 rate-limit retries. In the ablation study on django__django-15851, enabling stop sequences and few-shot examples reduced iterations from 26 to 19 (-7 iters, -203.5s).
## Models Disregarded

- **nvidia/nemotron-3.5-super-vl** (https://openrouter.ai/api/v1/chat/completions): 0/3 passed — emitted multiple code blocks per turn and looped on container Python environment errors until the 30-iteration limit (149k input tokens).
- **gemini-4-hydrogen** (https://generativelanguage.googleapis.com/v1beta/openai/chat/completions): 0/3 passed — hit Google AI Studio 20 RPD free-tier quota (RESOURCE_EXHAUSTED) and triggered MALFORMED_FUNCTION_CALL on the OpenAI endpoint.
- **gemini-3.6-flash** (https://generativelanguage.googleapis.com/v1beta/openai/chat/completions): 0/3 passed — exhausted Google AI Studio 20 RPD free-tier quota (RESOURCE_EXHAUSTED) mid-task.
- **baidu/ernie-5.5-flash-preview** (https://openrouter.ai/api/v1/chat/completions): 0/3 passed — 0/3 completed runs on OpenRouter free tier (availability 0%).
