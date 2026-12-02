"""Export a source-line traceability ledger for the independently reviewed specification."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

# Evidence is assigned at the specification's domain boundary, then refined for RPCs.
EVIDENCE = {
    0: ("README.md; pyproject.toml; docs/validation.md", "reports/pytest.txt; reports/ruff.txt"),
    1: ("docs/architecture.md; docs/design-decisions.md", "tests/test_runtime.py"),
    2: (
        "docs/design-decisions.md; src/lsr/app.py",
        "tests/test_concurrency.py; tests/test_tools_security_context.py",
    ),
    3: ("src/lsr/app.py; docs/architecture.md", "tests/test_runtime.py"),
    4: ("src/lsr/app.py; src/lsr/models.py", "tests/test_concurrency.py"),
    5: (
        "src/lsr/models.py; src/lsr/channels/base.py; src/lsr/context.py",
        "tests/test_recovery_provider.py; tests/test_spec_audit_scenarios.py",
    ),
    6: (
        "src/lsr/models.py; src/lsr/rpc/__init__.py",
        "tests/test_runtime.py; tests/test_spec_audit_extra.py",
    ),
    7: (
        "src/lsr/coordinator.py; src/lsr/storage/__init__.py",
        "tests/test_runtime.py; tests/test_regressions.py",
    ),
    8: (
        "src/lsr/rpc/__init__.py; src/lsr/coordinator.py; docs/rpc-schema.json",
        "tests/test_runtime.py; tests/test_concurrency.py; tests/test_spec_audit.py; tests/test_spec_audit_extra.py",
    ),
    9: (
        "src/lsr/rpc/__init__.py; src/lsr/rpc/contracts.py",
        "tests/test_tools_security_context.py; tests/test_spec_audit_extra.py",
    ),
    10: (
        "src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py",
        "tests/test_tools_security_context.py; tests/test_delivery.py; tests/test_spec_audit_scenarios.py",
    ),
    11: ("src/lsr/skills/__init__.py; docs/skills.md", "tests/test_tools_security_context.py"),
    12: (
        "src/lsr/app.py; src/lsr/tools/registry.py",
        "tests/test_runtime.py; tests/test_spec_audit.py; tests/test_recovery_provider.py",
    ),
    13: (
        "src/lsr/context.py; src/lsr/rpc/__init__.py",
        "tests/test_regressions.py; tests/test_spec_audit.py; tests/test_spec_audit_scenarios.py",
    ),
    14: (
        "src/lsr/coordinator.py; src/lsr/app.py",
        "tests/test_concurrency.py; tests/test_spec_audit_extra.py",
    ),
    15: (
        "src/lsr/budget.py; src/lsr/models.py",
        "tests/test_runtime.py; tests/test_spec_audit.py; tests/test_spec_audit_scenarios.py",
    ),
    16: (
        "src/lsr/providers/openai_compatible.py; src/lsr/providers/mock.py",
        "tests/test_recovery_provider.py; tests/test_spec_audit_scenarios.py",
    ),
    17: (
        "src/lsr/tools/registry.py; src/lsr/tools/workspace.py",
        "tests/test_tools_security_context.py; tests/test_spec_audit.py",
    ),
    18: (
        "src/lsr/storage/__init__.py; src/lsr/storage/migrations/002_recovery_indexes.sql",
        "tests/test_spec_audit_extra.py",
    ),
    19: (
        "src/lsr/app.py; src/lsr/coordinator.py",
        "tests/test_recovery_provider.py; tests/test_regressions.py; tests/test_spec_audit_extra.py",
    ),
    20: (
        "src/lsr/events.py; src/lsr/storage/__init__.py",
        "tests/test_delivery.py; tests/test_spec_audit_extra.py",
    ),
    21: (
        "src/lsr/channels/cli.py; src/lsr/channels/base.py",
        "tests/test_delivery.py; tests/test_spec_audit_extra.py; reports/cli-smoke.txt",
    ),
    22: (
        "src/lsr/rpc/__init__.py; src/lsr/tools/workspace.py; docs/security.md",
        "tests/test_tools_security_context.py; tests/test_spec_audit_scenarios.py",
    ),
    23: (
        "src/lsr/config.py; config.example.toml; .env.example",
        "tests/test_delivery.py; tests/test_spec_audit.py",
    ),
    24: ("pyproject.toml; docs/design-decisions.md", "reports/packaging.txt"),
    25: (
        "pyproject.toml; src/lsr/async_utils.py",
        "reports/ruff.txt; tests/test_spec_audit_extra.py",
    ),
    26: ("tests", "reports/pytest.txt"),
    27: (
        "benchmarks/runner.py; benchmarks/scenarios.py; benchmarks/README.md",
        "reports/mock-benchmark.json; tests/test_spec_audit_scenarios.py",
    ),
    28: (
        "src/lsr/events.py; src/lsr/storage/__init__.py",
        "tests/test_tools_security_context.py; tests/test_delivery.py",
    ),
    29: (
        "src/lsr/app.py; src/lsr/channels/cli.py",
        "tests/test_spec_audit_extra.py; reports/wheel-demo.txt",
    ),
    30: (
        "README.md; docs/architecture.md; docs/rpc-specification.md; docs/design-decisions.md",
        "docs/validation.md",
    ),
    31: (
        "docs/acceptance.md; docs/spec-audit.md",
        "reports/pytest.txt; reports/mock-benchmark.json",
    ),
    32: ("src/lsr; docs/design-decisions.md", "docs/validation.md"),
    33: (
        "docs/architecture.md; src/lsr/app.py",
        "tests/test_runtime.py; tests/test_concurrency.py",
    ),
    34: (
        "docs/design-decisions.md; src/lsr/app.py",
        "tests/test_tools_security_context.py; tests/test_recovery_provider.py",
    ),
    35: (
        "README.md; docs/validation.md; docs/spec-audit.md",
        "reports/pytest.txt; reports/mock-benchmark.json; reports/packaging.txt",
    ),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("PROJECT_SPEC.md"))
    options = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    raw = options.source.read_bytes()
    if raw != (root / "PROJECT_SPEC.md").read_bytes():
        raise SystemExit(
            "Original specification differs from PROJECT_SPEC.md; re-audit the changed text"
        )
    records = []
    heading = "0"
    section_title = "执行要求"
    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        title = re.match(r"^#{1,3}\s+(\d+(?:\.\d+)*)(?:\.\s*|\s+)(.*)", line)
        if title:
            heading, section_title = title[1], title[2]
            continue
        content = line.strip()
        if not content or content.startswith("#") or not re.search(r"[\w\u4e00-\u9fff]", content):
            continue
        major = int(heading.split(".")[0])
        evidence, verification = EVIDENCE[major]
        category = "实现或数据契约"
        verdict = "已按章节核对，证据见实现与验证引用"
        if major in {0, 1, 2, 3, 4, 32, 33, 34, 35}:
            category = "设计或执行约束"
        if major == 26:
            category = "自动化测试要求"
        if major == 24:
            category = "建议目录；允许职责合并"
        if heading == "17.3":
            category, verdict = "可选 Terminal", "未实现且默认不存在；条件要求不适用"
        transport = content.removeprefix("- ").strip().rstrip("。")
        if heading == "8" and transport in {
            "JSON-RPC",
            "HTTP",
            "IPC",
            "Distributed Worker Invocation",
        }:
            category, verdict = "未来 Transport 扩展", "非 MVP，未实现；当前使用进程内异步 RPC"
        if heading == "5.7" and transport in {
            "WebSocket",
            "HTTP API",
            "Telegram",
            "Discord",
            "Desktop Application",
        }:
            category, verdict = "外部 Channel 示例", "非 MVP，仅提供 Channel 接口；实际实现为 CLI"
        if (
            "Real Provider Benchmark" in content
            or "真实 OpenAI-compatible" in content
            or heading == "16.1"
        ):
            verdict = "代码及 HTTP Mock 契约已核对；外部付费服务未实测"
        if "未来" in content or "后续实验假设" in content:
            category = "扩展或实验目标"
        if heading in {"11.1", "11.2", "11.3"}:
            names = {
                "11.1": "session-orchestration",
                "11.2": "context-management",
                "11.3": "verification",
            }
            evidence += "; src/lsr/skills/builtin/" + names[heading] + "/SKILL.md"
        for reference in (evidence + ";" + verification).split(";"):
            assert (root / reference.strip()).exists(), reference
        records.append(
            {
                "id": f"SPEC-L{number:04d}",
                "source_line": number,
                "section": heading,
                "section_title": section_title,
                "text": content,
                "category": category,
                "verdict": verdict,
                "implementation": evidence,
                "verification": verification,
            }
        )
    digest = hashlib.sha256(raw).hexdigest()
    result = {
        "specification_sha256": digest,
        "source_lines": len(raw.decode("utf-8-sig").splitlines()),
        "indexed_text_lines": len(records),
        "entries": records,
    }
    (root / "docs/spec-audit-checklist.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# 规范逐行检查索引",
        "",
        f"原文 SHA-256：`{digest}`。",
        "",
        f"索引 {len(records)} 条非空文本行，保留原行号；空白、分隔线与纯绘图字符不单独列项。",
        "本索引供逐条追溯，不把示例、建议、可选功能或未来目标改写成 MVP 义务。",
        "同一章节的字段、约束共享实现与测试引用；逐行索引不是独立运行测试的数量。",
        "实际缺陷、修复、运行结果及外部验证限制见 spec-audit.md 和 validation.md。",
        "",
    ]
    for section in sorted({int(r["section"].split(".")[0]) for r in records}):
        lines.extend(
            [
                f"## 第 {section} 节",
                "",
                "| 原行号 / 条目 | 原文 | 核对结果 | 实现 / 验证 |",
                "|---|---|---|---|",
            ]
        )
        for item in records:
            if int(item["section"].split(".")[0]) == section:
                escaped = item["text"].replace("|", "\\|").replace("`", "'")
                lines.append(
                    f"| L{item['source_line']} / {item['section']} | {escaped} | {item['verdict']} | {item['implementation']} / {item['verification']} |"
                )
        lines.append("")
    (root / "docs/spec-audit-checklist.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Indexed {len(records)} text lines across {len(Counter(int(r['section'].split('.')[0]) for r in records))} chapters; SHA-256 {digest}"
    )


if __name__ == "__main__":
    main()
