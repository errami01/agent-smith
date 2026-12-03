import argparse
from mdutils.mdutils import MdUtils
import json
import os
import re
import sys


def main(tag: str = "optimized") -> None:
    mdFile = MdUtils(file_name="BENCHMARK_REPORT", title="Benchmark Report")

    # =========================================================
    # 1. Setup
    # =========================================================
    mdFile.new_header(level=1, title="1. Setup")

    mdFile.new_header(level=2, title="Models and Providers Compared")
    mdFile.new_paragraph(
        "Five text/coding models across three inference providers (Groq, Google Gemini, and OpenRouter) were selected "
        "to compare diverse model families and sizes (Qwen 3.8 27B, OpenAI GPT-OSS 20B, Gemini 3.5 Flash-Lite, "
        "Gemini 3.6 Flash, and NVIDIA Nemotron 3 Ultra 550B) accessible on free/developer tiers, while evaluating "
        "provider reliability, rate-limit behavior, and latency."
    )
    mdFile.new_line()
    try:
        with open("student/benchmark/configs.json", "r") as f:
            models = json.load(f)
    except FileNotFoundError:
        print("[BENCHMARK ERROR]: student/benchmark/configs.json not found!")
        sys.exit(1)
    
    model_table = ["Model ID", "Model Name", "Provider", "API Key"]
    model_rows = [
        [m['id'], m['model_name'], m['provider_url'], m['api_key_env']] for m in models['model']]
    for row in model_rows:
        model_table.extend(row)
    mdFile.new_table(
        columns=4,
        rows=len(model_rows) + 1,
        text=model_table,
        text_align="left",
    )

    mdFile.new_header(level=2, title="Tasks Used and Selection Rationale")
    mdFile.new_paragraph(
        "Three SWE-bench tasks from distinct Python domains were selected to avoid single-repository bias "
        "and test different agent capabilities: scientific data structures (pydata__xarray-4629), "
        "web framework database migrations (django__django-11066), and HTTP client session handling "
        "(psf__requests-1921). Each task requires locating the relevant code in a multi-file codebase, "
        "applying a minimal surgical patch, and verifying the fix with the project's test suite."
    )
    mdFile.new_line()

    reasons = {
        "pydata__xarray-4629": "Scientific data structures (dict shallow-copy bug)",
        "django__django-11066": "Web framework ORM/migrations (missing using=db)",
        "psf__requests-1921": "HTTP client library (session header removal bug)",
    }
    tasks = []
    for task_path in models["tasks"]:
        try:
            with open(task_path, "r") as f:
                tasks.append(json.load(f))
        except FileNotFoundError:
            instance_id = os.path.splitext(os.path.basename(task_path))[0]
            tasks.append({"instance_id": instance_id, "repo": "-", "difficulty": "-"})

    task_table = ["Instance ID", "Repository", "Difficulty", "Why Selected"]
    task_rows = [
        [
            t['instance_id'],
            t['repo'],
            t.get("difficulty", "-"),
            reasons.get(t["instance_id"], "SWE-bench task")
        ] for t in tasks
    ]
    for row in task_rows:
        task_table.extend(row)
    mdFile.new_table(
        columns=4,
        rows=len(task_rows) + 1,
        text=task_table,
        text_align="left",
    )

    # =========================================================
    # 2. Results Table
    # =========================================================
    mdFile.new_header(level=1, title="2. Results Table")
    try:
        with open("benchmark_results/validations.json", "r") as f:
            validations = json.load(f)
    except FileNotFoundError:
        print("[BENCHMARK ERROR]: benchmark_results/validations.json not found!")
        sys.exit(1)

    results_rows = []
    for m in models['model']:
        safe_id = m['id'].replace("/", "-")
        for t in tasks:
            run_name = f"{tag}__{safe_id}__{t['instance_id']}"
            path = f"benchmark_results/{run_name}.json"
            try:
                with open(path, "r") as f:
                    res = json.load(f)
                status = "PASS" if validations.get(run_name) else "FAIL"
                results_rows.append([
                    tag,
                    m["id"],
                    t["instance_id"],
                    status,
                    str(res.get("iterations", "-")),
                    str(res.get("total_input_tokens", "-")),
                    str(res.get("total_output_tokens", "-")),
                    f"{res['total_time_seconds']:.2f}",
                ])
            except FileNotFoundError:
                results_rows.append([
                    tag, m["id"], t["instance_id"], "NOT RUN", "-", "-", "-", "-"
                ])

    results_table = [
        "Tag",
        "Model",
        "Task",
        "Pass/Fail",
        "Iterations",
        "Total Input Tokens",
        "Total Output Tokens",
        "Wall-Clock Time (s)",
    ]
    for row in results_rows:
        results_table.extend(row)
    mdFile.new_table(
        columns=8,
        rows=len(results_rows) + 1,
        text=results_table,
        text_align="left",
    )

    # =========================================================
    # 3. Provider Reliability
    # =========================================================
    mdFile.new_header(level=1, title="3. Provider Reliability")

    reliability_rows = []
    for m in models["model"]:
        safe_id = m["id"].replace("/", "-")
        times = []
        total_retries = 0
        attempted = 0
        completed = 0

        for t in tasks:
            run_name = f"{tag}__{safe_id}__{t['instance_id']}"
            path = f"benchmark_results/{run_name}.json"
            if run_name in validations:
                attempted += 1
            try:
                with open(path, "r") as f:
                    res = json.load(f)
                if run_name not in validations:
                    attempted += 1
                if not res.get("error"):
                    completed += 1
                for step in res.get("steps", []):
                    if "request_time_ms" in step:
                        times.append(step["request_time_ms"])
                    total_retries += step.get("retries", 0)
            except FileNotFoundError:
                pass
        avg_ms = f"{sum(times) / len(times):.1f}" if times else "-"
        avail = f"{completed}/{attempted} ({completed / attempted * 100:.0f}%)" if attempted else "0/0 (N/A)"
        reliability_rows.append([
            m["id"],
            m["provider_url"],
            avg_ms,
            str(total_retries) if attempted else "-",
            avail,
        ])

    reliability_table = [
        "Model",
        "Provider",
        "Avg Response Time (ms)",
        "Total Retries",
        "Availability (Completed / Attempted)",
    ]
    for row in reliability_rows:
        reliability_table.extend(row)
    mdFile.new_table(
        columns=5,
        rows=len(reliability_rows) + 1,
        text=reliability_table,
        text_align="left",
    )

    # =========================================================
    # 4. Intermediary Metrics
    # =========================================================
    mdFile.new_header(level=1, title="4. Intermediary Metrics")
    mdFile.new_paragraph(
        "Exploration efficiency (first step reading/editing a file in the final patch) "
        "and submission discipline (iterations between first passing tests and final_answer)."
    )
    mdFile.new_line()

    inter_table = [
        "Tag",
        "Model",
        "Task",
        "First Patch-File Read/Edit Step",
        "Submission Discipline (Steps After Pass)",
    ]
    inter_rows = []
    for m in models["model"]:
        safe_id = m["id"].replace("/", "-")
        for t in tasks:
            run_name = f"{tag}__{safe_id}__{t['instance_id']}"
            path = f"benchmark_results/{run_name}.json"
            try:
                with open(path, "r") as f:
                    res = json.load(f)
            except FileNotFoundError:
                continue

            steps = res.get("steps", [])
            patched_files = list(dict.fromkeys(
                re.findall(r"^\+\+\+ b/(.+)$", res.get("solution", "") or "", flags=re.MULTILINE)
            ))

            first_touch = "-"
            if patched_files:
                for s in steps:
                    code = s.get("sandbox_input", "") or ""
                    if ("read_file" in code or "edit_file" in code) and any(
                        pf in code or os.path.basename(pf) in code for pf in patched_files
                    ):
                        first_touch = str(s.get("step", "-"))
                        break

            first_pass = None
            final_step = None
            for s in steps:
                step_num = s.get("step")
                code = s.get("sandbox_input", "") or ""
                out = s.get("sandbox_output", "") or ""
                if first_pass is None and "run_tests" in code and "SUCCESS (Exit Code 0)" in out:
                    first_pass = step_num
                if "FINAL_ANSWER_TRIGGERED:" in out:
                    final_step = step_num

            if first_pass is not None and final_step is not None:
                gap = max(0, final_step - first_pass)
                discipline = f"{gap} (pass@{first_pass} -> submit@{final_step})"
            else:
                discipline = "-"

            inter_rows.append([tag, m["id"], t["instance_id"], first_touch, discipline])

    if not inter_rows:
        inter_rows.append([tag, "-", "-", "-", "-"])

    for row in inter_rows:
        inter_table.extend(row)
    mdFile.new_table(
        columns=5,
        rows=len(inter_rows) + 1,
        text=inter_table,
        text_align="left",
    )

    # =========================================================
    # 5. Ablation Study
    # =========================================================
    mdFile.new_header(level=1, title="5. Ablation Study")
    mdFile.new_paragraph(
        "Before/after comparison on the same model and tasks: 'baseline' uses a minimal system prompt "
        "without few-shot examples or code-navigation guidance, while 'optimized' adds explicit "
        "print(...) tool-call examples, code-navigation tool instructions (definition/reference lookup), "
        "and strict submission discipline."
    )
    mdFile.new_line()

    ablation_table = [
        "Model",
        "Task",
        "Before (baseline)",
        "After (optimized)",
        "Delta",
    ]
    ablation_rows = []
    for m in models["model"]:
        safe_id = m["id"].replace("/", "-")
        for t in tasks:
            iid = t["instance_id"]
            b_name = f"baseline__{safe_id}__{iid}"
            o_name = f"optimized__{safe_id}__{iid}"
            b_path = f"benchmark_results/{b_name}.json"
            o_path = f"benchmark_results/{o_name}.json"

            if not os.path.exists(b_path) and not os.path.exists(o_path):
                continue

            b_res = json.load(open(b_path)) if os.path.exists(b_path) else None
            o_res = json.load(open(o_path)) if os.path.exists(o_path) else None

            def _fmt_run(name: str, r: dict | None) -> str:
                if r is None:
                    return "NOT RUN"
                ok = "PASS" if validations.get(name) else "FAIL"
                return f"{ok}, {r.get('iterations', '-')} iters, {r.get('total_time_seconds', 0):.1f}s"

            delta = "-"
            if b_res is not None and o_res is not None:
                it_diff = (o_res.get("iterations", 0) or 0) - (b_res.get("iterations", 0) or 0)
                t_diff = (o_res.get("total_time_seconds", 0) or 0) - (b_res.get("total_time_seconds", 0) or 0)
                delta = f"{it_diff:+d} iters, {t_diff:+.1f}s"

            ablation_rows.append([
                m["id"],
                iid,
                _fmt_run(b_name, b_res),
                _fmt_run(o_name, o_res),
                delta,
            ])

    if not ablation_rows:
        ablation_rows.append(["-", "-", "NOT RUN", "NOT RUN", "-"])

    for row in ablation_rows:
        ablation_table.extend(row)
    mdFile.new_table(
        columns=5,
        rows=len(ablation_rows) + 1,
        text=ablation_table,
        text_align="left",
    )

    # =========================================================
    # 6. Conclusions
    # =========================================================
    mdFile.new_header(level=1, title="6. Conclusions")

    selected_list = []
    disregarded_list = []
    not_run_list = []
    for m in models["model"]:
        safe_id = m["id"].replace("/", "-")
        attempted = 0
        passed = 0
        iters = []
        for t in tasks:
            run_name = f"{tag}__{safe_id}__{t['instance_id']}"
            path = f"benchmark_results/{run_name}.json"
            if os.path.exists(path) or run_name in validations:
                attempted += 1
            if validations.get(run_name):
                passed += 1
            if os.path.exists(path):
                with open(path, "r") as f:
                    iters.append(json.load(f).get("iterations", 0))

        if attempted == 0:
            not_run_list.append(f"**{m['id']}**: not yet evaluated.")
        elif passed > 0:
            avg_it = f"{sum(iters) / len(iters):.1f}" if iters else "-"
            selected_list.append(
                f"**{m['id']}** ({m['provider_url']}): {passed}/{attempted} passed, avg {avg_it} iterations."
            )
        else:
            disregarded_list.append(
                f"**{m['id']}** ({m['provider_url']}): 0/{attempted} passed."
            )

    mdFile.new_header(level=2, title="Selected Model(s) for Final Pipeline")
    mdFile.new_list(selected_list or ["No model passed validation yet."])

    mdFile.new_header(level=2, title="Models Disregarded")
    mdFile.new_list(disregarded_list or ["No evaluated models failed all tasks."])

    if not_run_list:
        mdFile.new_header(level=2, title="Models Not Yet Evaluated")
        mdFile.new_list(not_run_list)

    mdFile.create_md_file()
    print("Generated BENCHMARK_REPORT.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate benchmark report")
    parser.add_argument("--tag", default="optimized", help="Primary tag for results/conclusions")
    args = parser.parse_args()
    main(tag=args.tag)
