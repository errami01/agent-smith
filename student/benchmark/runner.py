from dotenv import load_dotenv

import argparse
import json
import os
import subprocess
from student.benchmark.analyze import main as analyze_main


def _ensure_task_file(task_path: str) -> None:
    if os.path.exists(task_path):
        return
    os.makedirs(os.path.dirname(task_path), exist_ok=True)
    instance_id = os.path.splitext(os.path.basename(task_path))[0]
    val_env = os.environ.copy()
    val_env.pop("VIRTUAL_ENV", None)
    val_env["PYTHONPATH"] = "."
    subprocess.run(
        [
            "uv", "run", "moulinette_eval", "dump", "swebench",
            "--task-id", instance_id,
            "--output", os.path.abspath(task_path),
        ],
        cwd="moulinette",
        env=val_env,
        check=True,
    )


def _run_single(
    tag: str,
    model: dict,
    task: dict,
    task_path: str,
    image_tag: str,
    config: dict,
    validations: dict,
) -> None:
    """Runs one (tag, model, task) evaluation and records validation status."""
    safe_id = model["id"].replace("/", "-")
    run_name = f"{tag}__{safe_id}__{task['instance_id']}"
    out_file = f"benchmark_results/{run_name}.json"
    if os.path.exists(out_file):
        print(f"SKIP {run_name}")
        return

    extra_args = config.get("ablations", {}).get(tag, {}).get("extra_args", [])
    api_key = os.getenv(model["api_key_env"], "")
    try:
        subprocess.run([
            "docker", "run", "--rm", "--platform", "linux/amd64",
            "-e", "PYTHONUNBUFFERED=1",
            "-e", f"{model['api_key_env']}={api_key}",
            "-v", f"{os.path.abspath(task_path)}:/task.json:ro",
            "-v", f"{os.path.abspath('benchmark_results')}:/out",
            image_tag,
            "uv", "run", "--no-sync", "python", "-m", "student.agent_swebench",
            "--task-file", "/task.json",
            "--output", f"/out/{run_name}.json",
            "--model-name", model["model_name"],
            "--provider-url", model["provider_url"],
            *extra_args,
        ], timeout=930)
    except subprocess.TimeoutExpired:
        pass

    if os.path.exists(out_file):
        val_env = os.environ.copy()
        val_env.pop("VIRTUAL_ENV", None)
        val_env["PYTHONPATH"] = "."
        status = subprocess.run(
            ["uv", "run", "moulinette_eval", "validate", "swebench",
             os.path.abspath(task_path), os.path.abspath(out_file)],
            cwd="moulinette",
            env=val_env,
        )
        validations[run_name] = (status.returncode == 0)
        with open("benchmark_results/validations.json", "w") as f:
            json.dump(validations, f, indent=2)
        print(f"{run_name}: {validations}")
    else:
        validations[run_name] = False
        with open("benchmark_results/validations.json", "w") as f:
            json.dump(validations, f, indent=2)
        print(f"{run_name}: CRASHED/TIMEOUT")


def main(tag: str = "optimized") -> None:
    load_dotenv()
    with open("student/benchmark/configs.json", "r") as file:
        config = json.load(file)
    os.makedirs("benchmark_results", exist_ok=True)
    if os.path.exists("benchmark_results/validations.json"):
        with open("benchmark_results/validations.json") as file:
            validations = json.load(file)
    else:
        validations = {}

    for task_path in config["tasks"]:
        _ensure_task_file(task_path)
        with open(task_path) as f:
            task = json.load(f)
        image_tag = f"smith-{task['instance_id'].lower()}"
        subprocess.run(
            [
                "docker",
                "pull",
                "--platform",
                "linux/amd64",
                task["docker_image"],
            ],
            check=True,
        )
        subprocess.run(
            [
                "docker",
                "build",
                "--platform",
                "linux/amd64",
                "--build-arg",
                f"BASE_IMAGE={task['docker_image']}",
                "-t",
                image_tag,
                ".",
            ],
            check=True,
        )

        for model in config["model"]:
            _run_single(
                tag, model, task, task_path, image_tag, config, validations
            )

        # Automatically run baseline on primary model for ablation comparison
        if tag == "optimized" and config["model"]:
            _run_single(
                "baseline",
                config["model"][0],
                task,
                task_path,
                image_tag,
                config,
                validations,
            )

    analyze_main(tag=tag)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run Agent Smith SWE-bench benchmark"
    )
    parser.add_argument(
        "--tag",
        default="optimized",
        help="Experiment tag (e.g., baseline, optimized)",
    )
    args = parser.parse_args()
    main(tag=args.tag)
