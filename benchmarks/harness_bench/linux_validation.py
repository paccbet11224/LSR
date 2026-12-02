"""OCI/official-grader plumbing validation with an explicitly synthetic provider."""

import argparse
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .common import digest, read_json, write_json
from .grading import parse_result
from .runner import settings_for


class SyntheticProvider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        count = sum(m["role"] == "assistant" for m in request.get("messages", []))
        message = {
            "role": "assistant",
            "content": "Synthetic infrastructure probe; no task solution produced.",
        }
        if count < 2:
            name, arguments = (
                ("benchmark_list", {})
                if count == 0
                else (
                    "artifact_write",
                    {"name": "synthetic-probe", "content": "No benchmark solution."},
                )
            )
            message = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": f"probe-{count}",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(arguments)},
                    }
                ],
            }
        response = {
            "id": "synthetic-provider",
            "model": "synthetic-infrastructure-only",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": "tool_calls" if count < 2 else "stop",
                }
            ],
            "usage": {"prompt_tokens": 100, "completion_tokens": 30, "total_tokens": 130},
        }
        body = json.dumps(response).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("evaluation/task_manifest.json"))
    parser.add_argument("--tasks", type=int, default=2)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    server = ThreadingHTTPServer(("127.0.0.1", 0), SyntheticProvider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    tasks = read_json(args.manifest)["development_tasks"][: args.tasks]
    config = {
        "per_task_tokens": 50000,
        "per_task_timeout": 120,
        "settings": {
            "runtime": {"context_tokens": 16000, "output_tokens": 512},
            "budget": {"max_steps": 10, "max_llm_calls": 10},
        },
    }
    settings = settings_for(config, "lsr_v2", output / "runtime", "synthetic-infrastructure-only")
    argv = [
        "--base-url",
        f"http://127.0.0.1:{server.server_port}/v1",
        "--model",
        settings.llm.model,
        "--model-service-id",
        "sha256:" + digest({"kind": "synthetic_test_provider", "schema": 1}),
        "--harness",
        "lsr",
        "--harness-image",
        args.image,
        "--workers",
        "1",
        "--tasks",
        ",".join(t["task_id"] for t in tasks),
        "--run-root",
        str(output / "official"),
        "--timeout",
        "120",
        "--context-window",
        "16000",
        "--max-tokens",
        "512",
        "--max-agent-turns",
        "10",
        "--temperature",
        "0",
        "--thinking",
        "off",
        "--experimental-task-environments",
    ]
    write_json(
        output / "bridge.json",
        {
            "checkout": str(args.checkout.resolve()),
            "settings": settings.model_dump(mode="json"),
            "image": args.image,
            "max_total_tokens": 50000,
            "max_total_cost": None,
            "maximum_rate": None,
            "upstream_args": argv,
        },
    )
    try:
        with (output / "controller.log").open("w", encoding="utf-8") as stream:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "benchmarks.harness_bench.upstream",
                    str(output / "bridge.json"),
                ],
                stdout=stream,
                stderr=subprocess.STDOUT,
                check=False,
            )
    finally:
        server.shutdown()
        server.server_close()
    evidence = []
    for task in tasks:
        path = output / "official/tasks" / task["task_id"] / "result.json"
        if not path.exists():
            evidence.append(
                {"task_id": task["task_id"], "passed": False, "error": "No official result"}
            )
            continue
        parsed = parse_result(path)
        raw = parsed["raw"]
        native = list(path.parent.glob("trace/round-*/lsr-result.json"))
        passed = bool(
            parsed["official_score"] is not None
            and raw.get("status") == "completed"
            and native
            and raw.get("provider_trace", {}).get("status") == "complete"
            and not raw.get("trace_error")
        )
        evidence.append(
            {
                "task_id": task["task_id"],
                "passed": passed,
                "official_grader_score_on_untouched_workspace": parsed["official_score"],
                "provider_trace_status": raw.get("provider_trace", {}).get("status"),
                "native_trace_exported": bool(native),
                "official_status": raw.get("status"),
                "error": raw.get("error"),
            }
        )
    report = {
        "evidence_kind": "synthetic_OCI_grader_validation",
        "not_model_capability_evidence": True,
        "controller_exit": completed.returncode,
        "tasks": evidence,
        "passed": all(r["passed"] for r in evidence),
        "paid_calls": 0,
    }
    write_json(output / "validation.json", report)
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
