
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
|optimized|qwen/qwen3.8-27b|django__django-15851|FAIL (CRASH/QUOTA)|-|-|-|-|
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

# 3. Provider Reliability

|Model|Provider|Avg Response Time (ms)|Total Retries|Availability (Completed / Attempted)|
| :--- | :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|https://api.groq.com/openai/v1/chat/completions|16968.2|32|2/3 (67%)|
|nvidia/nemotron-3.5-super-vl|https://openrouter.ai/api/v1/chat/completions|2318.1|0|1/3 (33%)|
|gemini-4-hydrogen|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|-|0|0/3 (0%)|
|gemini-3.6-flash|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|-|0|0/3 (0%)|
|baidu/ernie-5.5-flash-preview|https://openrouter.ai/api/v1/chat/completions|-|0|0/3 (0%)|

# 4. Intermediary Metrics


Exploration efficiency (first step reading/editing a file in the final patch) and submission discipline (iterations between first passing tests and final_answer).

|Tag|Model|Task|First Patch-File Read/Edit Step|Submission Discipline (Steps After Pass)|
| :--- | :--- | :--- | :--- | :--- |
|optimized|qwen/qwen3.8-27b|pydata__xarray-4629|19|18 (pass@5 -> submit@23)|
|optimized|qwen/qwen3.8-27b|sympy__sympy-18189|11|17 (pass@1 -> submit@18)|
|optimized|nvidia/nemotron-3.5-super-vl|pydata__xarray-4629|-|-|

# 5. Ablation Study


Before/after comparison on the same model and tasks: 'baseline' disables stop sequences (--disable-stop) and uses a minimal prompt without few-shot examples, while 'optimized' enables stop sequences (['Observation:', '<end_code>']) and includes few-shot exploration and submission examples.

|Model|Task|Before (baseline)|After (optimized)|Delta|
| :--- | :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|pydata__xarray-4629|NOT RUN|PASS, 23 iters, 420.0s|-|
|qwen/qwen3.8-27b|sympy__sympy-18189|NOT RUN|PASS, 18 iters, 352.2s|-|
|nvidia/nemotron-3.5-super-vl|pydata__xarray-4629|NOT RUN|FAIL, 30 iters, 82.8s|-|

# 6. Conclusions

## Selected Model(s) for Final Pipeline

- **qwen/qwen3.8-27b** (https://api.groq.com/openai/v1/chat/completions): 2/3 passed, avg 20.5 iterations.

## Models Disregarded

- **nvidia/nemotron-3.5-super-vl** (https://openrouter.ai/api/v1/chat/completions): 0/3 passed.
- **gemini-4-hydrogen** (https://generativelanguage.googleapis.com/v1beta/openai/chat/completions): 0/3 passed.
- **gemini-3.6-flash** (https://generativelanguage.googleapis.com/v1beta/openai/chat/completions): 0/3 passed.
- **baidu/ernie-5.5-flash-preview** (https://openrouter.ai/api/v1/chat/completions): 0/3 passed.
