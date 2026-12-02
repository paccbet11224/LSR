"""Validate declared public task initialization without any model run or grading."""

import argparse
from pathlib import Path

from benchmarks.harness_bench.common import read_json, write_json
from benchmarks.harness_bench.upstream import load


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runner = load(args.checkout)
    tasks = {t.task_id: t for t in runner.load_benchmark_tasks()}
    rows = []
    for selected in read_json(args.manifest)["tasks"]:
        task = tasks[selected["task_id"]]
        if not task.metadata["environment"].get("prepare"):
            continue
        root = args.output / task.task_id
        workspace, runtime = root / "workspace", root / "runtime"
        workspace.mkdir(parents=True, exist_ok=False)
        runtime.mkdir()
        runner.stage_workspace_seed(task, workspace)
        runner.make_agent_writable(workspace)
        runner.make_agent_writable(runtime)
        spec = runner.load_task_environment(task.task_dir, task.metadata)
        resolved = runner.TaskEnvironmentBuilder().resolve(
            spec=spec, harness_image=args.image, grader_image=runner.GRADER_IMAGE
        )
        prepared = runner.run_task_environment_prepare(
            spec=spec, resolved=resolved, workspace=workspace, runtime=runtime
        )
        rows.append(
            {
                "task_id": task.task_id,
                "status": prepared["status"],
                "environment_sha256": spec.sha256,
                "git_history_present": (workspace / "repo/.git").is_dir(),
            }
        )
    report = {
        "public_environment_prepares": rows,
        "paid_calls": 0,
        "agent_runs": 0,
        "grading_invocations": 0,
    }
    write_json(args.output / "validation.json", report)
    print(report)


if __name__ == "__main__":
    main()
