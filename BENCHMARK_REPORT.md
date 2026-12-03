
Benchmark Report
================

# 1. Setup

## Models and Providers Compared


Five text/coding models across three inference providers (Groq, Google Gemini, and OpenRouter) were selected to compare diverse model families and sizes (Qwen 3.8 27B, OpenAI GPT-OSS 20B, Gemini 3.5 Flash-Lite, Gemini 3.6 Flash, and NVIDIA Nemotron 3 Ultra 550B) accessible on free/developer tiers, while evaluating provider reliability, rate-limit behavior, and latency.

|Model ID|Model Name|Provider|API Key|
| :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|qwen/qwen3.8-27b|https://api.groq.com/openai/v1/chat/completions|GROQ_API_KEY|
|gemini-3.5-flash-lite|gemini-3.5-flash-lite|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|GEMINI_API_KEY|
|nvidia/nemotron-3-ultra-550b-a55b:free|nvidia/nemotron-3-ultra-550b-a55b:free|https://openrouter.ai/api/v1/chat/completions|OPENROUTER_API_KEY|
|gemini-3.6-flash|gemini-3.6-flash|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|GEMINI_API_KEY|
|openai/gpt-oss-20b|openai/gpt-oss-20b|https://api.groq.com/openai/v1/chat/completions|GROQ_API_KEY|

## Tasks Used and Selection Rationale


Three SWE-bench tasks from distinct Python domains were selected to avoid single-repository bias and test different agent capabilities: scientific data structures (pydata__xarray-4629), web framework database migrations (django__django-11066), and HTTP client session handling (psf__requests-1921). Each task requires locating the relevant code in a multi-file codebase, applying a minimal surgical patch, and verifying the fix with the project's test suite.

|Instance ID|Repository|Difficulty|Why Selected|
| :--- | :--- | :--- | :--- |
|pydata__xarray-4629|pydata/xarray|-|Scientific data structures (dict shallow-copy bug)|
|django__django-11066|django/django|-|Web framework ORM/migrations (missing using=db)|
|psf__requests-1921|psf/requests|-|HTTP client library (session header removal bug)|

# 2. Results Table

|Tag|Model|Task|Pass/Fail|Iterations|Total Input Tokens|Total Output Tokens|Wall-Clock Time (s)|
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
|optimized|qwen/qwen3.8-27b|pydata__xarray-4629|PASS|6|20599|156|125.20|
|optimized|qwen/qwen3.8-27b|django__django-11066|FAIL|0|0|0|0.00|
|optimized|qwen/qwen3.8-27b|psf__requests-1921|FAIL|0|0|0|0.00|
|optimized|gemini-3.5-flash-lite|pydata__xarray-4629|FAIL|0|0|0|0.00|
|optimized|gemini-3.5-flash-lite|django__django-11066|PASS|13|63992|451|160.03|
|optimized|gemini-3.5-flash-lite|psf__requests-1921|FAIL|15|185165|13438|246.71|
|optimized|nvidia/nemotron-3-ultra-550b-a55b:free|pydata__xarray-4629|FAIL|0|0|0|0.00|
|optimized|nvidia/nemotron-3-ultra-550b-a55b:free|django__django-11066|FAIL|0|0|0|0.00|
|optimized|nvidia/nemotron-3-ultra-550b-a55b:free|psf__requests-1921|FAIL|0|0|0|0.00|
|optimized|gemini-3.6-flash|pydata__xarray-4629|FAIL|0|0|0|0.00|
|optimized|gemini-3.6-flash|django__django-11066|FAIL|0|0|0|0.00|
|optimized|gemini-3.6-flash|psf__requests-1921|FAIL|0|0|0|0.00|
|optimized|openai/gpt-oss-20b|pydata__xarray-4629|FAIL|0|0|0|0.00|
|optimized|openai/gpt-oss-20b|django__django-11066|FAIL|0|0|0|0.00|
|optimized|openai/gpt-oss-20b|psf__requests-1921|FAIL|0|0|0|0.00|

# 3. Provider Reliability

|Model|Provider|Avg Response Time (ms)|Total Retries|Availability (Completed / Attempted)|
| :--- | :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|https://api.groq.com/openai/v1/chat/completions|17624.8|3|1/3 (33%)|
|gemini-3.5-flash-lite|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|10864.3|4|2/3 (67%)|
|nvidia/nemotron-3-ultra-550b-a55b:free|https://openrouter.ai/api/v1/chat/completions|-|0|0/3 (0%)|
|gemini-3.6-flash|https://generativelanguage.googleapis.com/v1beta/openai/chat/completions|-|0|0/3 (0%)|
|openai/gpt-oss-20b|https://api.groq.com/openai/v1/chat/completions|-|0|0/3 (0%)|

# 4. Intermediary Metrics


Exploration efficiency (first step reading/editing a file in the final patch) and submission discipline (iterations between first passing tests and final_answer).

|Tag|Model|Task|First Patch-File Read/Edit Step|Submission Discipline (Steps After Pass)|
| :--- | :--- | :--- | :--- | :--- |
|optimized|qwen/qwen3.8-27b|pydata__xarray-4629|2|2 (pass@4 -> submit@6)|
|optimized|qwen/qwen3.8-27b|django__django-11066|-|-|
|optimized|qwen/qwen3.8-27b|psf__requests-1921|-|-|
|optimized|gemini-3.5-flash-lite|pydata__xarray-4629|-|-|
|optimized|gemini-3.5-flash-lite|django__django-11066|4|7 (pass@6 -> submit@13)|
|optimized|gemini-3.5-flash-lite|psf__requests-1921|2|10 (pass@5 -> submit@15)|
|optimized|nvidia/nemotron-3-ultra-550b-a55b:free|pydata__xarray-4629|-|-|
|optimized|nvidia/nemotron-3-ultra-550b-a55b:free|django__django-11066|-|-|
|optimized|nvidia/nemotron-3-ultra-550b-a55b:free|psf__requests-1921|-|-|
|optimized|gemini-3.6-flash|pydata__xarray-4629|-|-|
|optimized|gemini-3.6-flash|django__django-11066|-|-|
|optimized|gemini-3.6-flash|psf__requests-1921|-|-|
|optimized|openai/gpt-oss-20b|pydata__xarray-4629|-|-|
|optimized|openai/gpt-oss-20b|django__django-11066|-|-|
|optimized|openai/gpt-oss-20b|psf__requests-1921|-|-|

# 5. Ablation Study


Before/after comparison on the same model and tasks: 'baseline' uses a minimal system prompt without few-shot examples or code-navigation guidance, while 'optimized' adds explicit print(...) tool-call examples, code-navigation tool instructions (definition/reference lookup), and strict submission discipline.

|Model|Task|Before (baseline)|After (optimized)|Delta|
| :--- | :--- | :--- | :--- | :--- |
|qwen/qwen3.8-27b|pydata__xarray-4629|FAIL, 0 iters, 0.0s|PASS, 6 iters, 125.2s|+6 iters, +125.2s|
|qwen/qwen3.8-27b|django__django-11066|FAIL, 0 iters, 0.0s|FAIL, 0 iters, 0.0s|+0 iters, +0.0s|
|qwen/qwen3.8-27b|psf__requests-1921|NOT RUN|FAIL, 0 iters, 0.0s|-|
|gemini-3.5-flash-lite|pydata__xarray-4629|NOT RUN|FAIL, 0 iters, 0.0s|-|
|gemini-3.5-flash-lite|django__django-11066|NOT RUN|PASS, 13 iters, 160.0s|-|
|gemini-3.5-flash-lite|psf__requests-1921|NOT RUN|FAIL, 15 iters, 246.7s|-|
|nvidia/nemotron-3-ultra-550b-a55b:free|pydata__xarray-4629|NOT RUN|FAIL, 0 iters, 0.0s|-|
|nvidia/nemotron-3-ultra-550b-a55b:free|django__django-11066|NOT RUN|FAIL, 0 iters, 0.0s|-|
|nvidia/nemotron-3-ultra-550b-a55b:free|psf__requests-1921|NOT RUN|FAIL, 0 iters, 0.0s|-|
|gemini-3.6-flash|pydata__xarray-4629|NOT RUN|FAIL, 0 iters, 0.0s|-|
|gemini-3.6-flash|django__django-11066|NOT RUN|FAIL, 0 iters, 0.0s|-|
|gemini-3.6-flash|psf__requests-1921|NOT RUN|FAIL, 0 iters, 0.0s|-|
|openai/gpt-oss-20b|pydata__xarray-4629|NOT RUN|FAIL, 0 iters, 0.0s|-|
|openai/gpt-oss-20b|django__django-11066|NOT RUN|FAIL, 0 iters, 0.0s|-|
|openai/gpt-oss-20b|psf__requests-1921|NOT RUN|FAIL, 0 iters, 0.0s|-|

# 6. Conclusions

## Selected Model(s) for Final Pipeline

- **qwen/qwen3.8-27b** (https://api.groq.com/openai/v1/chat/completions): 1/3 passed, avg 2.0 iterations.
- **gemini-3.5-flash-lite** (https://generativelanguage.googleapis.com/v1beta/openai/chat/completions): 1/3 passed, avg 9.3 iterations.

## Models Disregarded

- **nvidia/nemotron-3-ultra-550b-a55b:free** (https://openrouter.ai/api/v1/chat/completions): 0/3 passed.
- **gemini-3.6-flash** (https://generativelanguage.googleapis.com/v1beta/openai/chat/completions): 0/3 passed.
- **openai/gpt-oss-20b** (https://api.groq.com/openai/v1/chat/completions): 0/3 passed.
