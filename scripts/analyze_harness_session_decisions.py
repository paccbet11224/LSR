"""Describe observed orchestration and prompt exposure without printing model reasoning."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    reports = []
    for path in sorted(args.root.glob("trials/*/*/*/record.json")):
        row = json.loads(path.read_text())
        tx_paths = list(path.parent.glob("official/tasks/*/provider-trace/transactions.jsonl"))
        if not tx_paths:
            continue
        first = None
        calls = {}
        errors = {}
        finish_reasons = Counter()
        model_proposals = Counter()
        normal_responses = 0
        http_statuses = Counter()
        served_models = Counter()
        system_fingerprints = Counter()
        last_completion_tokens = None
        for line in tx_paths[0].read_text().splitlines():
            transaction = json.loads(line)
            status = transaction.get("response", {}).get("status")
            http_statuses["no_response" if status is None else str(status)] += 1
            response = transaction.get("response", {}).get("body", {}).get("value", {})
            if isinstance(response, dict):
                if isinstance(response.get("model"), str):
                    served_models[response["model"]] += 1
                if isinstance(response.get("system_fingerprint"), str):
                    system_fingerprints[response["system_fingerprint"]] += 1
                choices = response.get("choices")
                if isinstance(choices, list):
                    finish_reasons.update(
                        c.get("finish_reason") for c in choices if isinstance(c, dict)
                    )
                    last_completion_tokens = (response.get("usage") or {}).get("completion_tokens")
                    first_choice = choices[0] if choices and isinstance(choices[0], dict) else {}
                    normal_responses += first_choice.get("finish_reason") in {
                        "stop",
                        "tool_calls",
                        "function_call",
                        "end_turn",
                    }
                    message = first_choice.get("message") or {}
                    for call in message.get("tool_calls") or []:
                        name = (call.get("function") or {}).get("name")
                        if isinstance(name, str):
                            model_proposals[name] += 1
            request = transaction.get("request", {}).get("body", {}).get("value", {})
            if not isinstance(request, dict):
                continue
            if first is None and request.get("messages"):
                first = request
            for message in request.get("messages", []):
                for call in message.get("tool_calls", []):
                    calls[call["id"]] = call["function"]["name"]
                if message.get("role") == "tool":
                    try:
                        result = json.loads(message["content"])
                    except (ValueError, TypeError):
                        continue
                    if result.get("ok") is False:
                        errors[message.get("tool_call_id")] = result.get("error", {}).get("code")
        if first is None:
            continue
        tools = first.get("tools", [])
        names = [t["function"]["name"] for t in tools]
        system = "\n".join(m.get("content", "") for m in first["messages"] if m["role"] == "system")
        report = {
            k: row.get(k)
            for k in (
                "phase",
                "terminal_status",
                "failure_category",
                "error_summary",
                "task_id",
                "task_family",
                "profile",
                "sessions_created",
                "end_to_end_latency",
                "input_tokens",
                "output_tokens",
                "cached_tokens",
                "total_tokens",
                "llm_calls",
                "tool_calls",
                "max_concurrent_llm_calls",
            )
        }
        timing = path.parent / "provider-analysis.json"
        if timing.exists():
            transport = json.loads(timing.read_text())
            seconds = sum(
                end - start for start, end in transport.get("llm_transport_intervals", [])
            )
            report["sum_http_request_seconds"] = seconds
            report["serial_http_fraction_of_runtime"] = (
                seconds / row["end_to_end_latency"]
                if transport.get("peak_concurrent_llm_requests") == 1
                and row.get("end_to_end_latency")
                else None
            )
        native_trace = Path(row["trace_path"]) if row.get("trace_path") else None
        if native_trace is None or not native_trace.exists():
            native_trace = next(
                path.parent.glob("official/tasks/*/trace/round-*/lsr-trace.jsonl"), None
            )
        if native_trace and native_trace.exists():
            events = [
                json.loads(line) for line in native_trace.read_text().splitlines() if line.strip()
            ]
            work = sum(
                e.get("payload", {}).get("duration", 0)
                for e in events
                if e["type"] == "llm.request.completed"
            )
            report["monotonic_completed_provider_operation_seconds"] = work
            native_calls = Counter(
                e.get("payload", {}).get("tool_name")
                for e in events
                if e["type"] == "tool.call.completed"
            )
            report["orchestration_completed_calls_normalized"] = {
                canonical: native_calls[canonical] + native_calls[external]
                for canonical, external in (
                    ("session.spawn", "session_spawn"),
                    ("session.spawn_batch", "session_spawn_batch"),
                    ("session.send", "session_send"),
                    ("session.wait", "session_wait"),
                )
            }
            report["serial_completed_provider_fraction_of_runtime"] = (
                work / row["end_to_end_latency"]
                if row.get("max_concurrent_llm_calls") == 1 and row.get("end_to_end_latency")
                else None
            )
        report.update(
            served_model_labels=dict(served_models),
            observed_system_fingerprints=dict(system_fingerprints),
            normal_finish_responses_count=normal_responses,
            model_tool_proposals_from_responses=dict(model_proposals),
            model_spawn_proposals_from_responses=sum(
                model_proposals[name]
                for name in (
                    "session_spawn",
                    "session_spawn_batch",
                    "session.spawn",
                    "session.spawn_batch",
                )
            ),
            provider_http_status_counts=dict(http_statuses),
            provider_finish_reasons=dict(finish_reasons),
            last_completion_tokens=last_completion_tokens,
            tool_schemas_count=len(tools),
            tool_schema_utf8_bytes=len(json.dumps(tools, ensure_ascii=False).encode()),
            initial_system_utf8_bytes=len(system.encode()),
            initial_messages_utf8_bytes=len(
                json.dumps(first["messages"], ensure_ascii=False).encode()
            ),
            spawn_exposed="session_spawn" in names,
            batch_spawn_exposed="session_spawn_batch" in names,
            orchestration_schema_bytes={
                t["function"]["name"]: len(json.dumps(t, ensure_ascii=False).encode())
                for t in tools
                if t["function"]["name"] in {"session_spawn", "session_spawn_batch", "session_send"}
            },
            tool_choice=first.get("tool_choice", "provider default/auto"),
            prompt_exposure={
                phrase: phrase in system
                for phrase in (
                    "Use native session RPC only when useful",
                    "Do not create sessions unnecessarily",
                    "Use multiple sessions for independent reasoning-heavy",
                    "Independence alone does not",
                    "max_concurrent_runs",
                    "max_concurrent_llm_calls",
                )
            },
            observed_tool_calls=dict(Counter(calls.values())),
            session_spawn_attempts=sum(
                name
                in {"session_spawn", "session_spawn_batch", "session.spawn", "session.spawn_batch"}
                for name in calls.values()
            ),
            unique_tool_error_codes=dict(Counter(errors.values())),
            evidence_scope="Request schemas, system-instruction exposure and observed actions only; no model private reasoning inferred",
        )
        reports.append(report)
    all_models, all_fingerprints = Counter(), Counter()
    for report in reports:
        all_models.update(report["served_model_labels"])
        all_fingerprints.update(report["observed_system_fingerprints"])
    observations = {
        "source": "Provider-reported labels in original official response records, including truncated generations",
        "served_model_labels": dict(all_models),
        "system_fingerprints": dict(all_fingerprints),
        "interpretation": "Observed software/service fingerprint; not independent attestation of model weights, hardware, server arguments or an immutable backend",
    }
    result = {
        "provider_observations": observations,
        "analysis_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "trials": reports,
        "causal_limit": "Observational diagnostics cannot prove the model's private reason for not delegating. Formal comparison configuration is unchanged.",
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        (args.root / "provider_service_observations.json").write_text(
            json.dumps(observations, indent=2) + "\n"
        )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
