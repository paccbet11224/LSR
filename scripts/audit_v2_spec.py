"""Export a line-addressable ledger of the manually reviewed V2 specification.

This checks evidence references and source identity, not semantic correctness by itself.
Run the referenced integration tests and synthetic scenarios for behavioral evidence.
"""

import hashlib
import json
import re
from pathlib import Path

EVIDENCE = {
    "1": (["docs/architecture.md", "docs/v2-audit.md"], ["tests/test_runtime.py"]),
    "2": (
        ["benchmarks/baselines/v1-manifest.json", "scripts/check_v2_package.py"],
        ["reports/v1-baseline-junit.xml"],
    ),
    "3": (
        ["src/lsr/app.py", "src/lsr/rpc/__init__.py", "docs/design-decisions.md"],
        ["tests/test_runtime.py"],
    ),
    "4": (["pyproject.toml", "src/lsr/app.py", "src/lsr/profiles.py"], ["tests/test_runtime.py"]),
    "5": (
        ["src/lsr/app.py", "src/lsr/coordinator.py", "src/lsr/context.py"],
        ["tests/test_runtime.py", "tests/test_concurrency.py"],
    ),
    "6": (
        ["src/lsr/models.py", "src/lsr/storage/migrations/001_initial.sql"],
        ["tests/test_runtime.py", "tests/test_tools_security_context.py"],
    ),
    "7": (
        ["src/lsr/coordinator.py", "src/lsr/tools/registry.py", "src/lsr/app.py"],
        ["tests/test_concurrency.py", "tests/test_v2.py"],
    ),
    "8.1": (
        ["src/lsr/rpc/__init__.py", "src/lsr/rpc/schemas.py", "src/lsr/budget.py"],
        ["tests/test_v2.py", "tests/test_v2_flags.py"],
    ),
    "8.2": (
        ["src/lsr/coordinator.py", "src/lsr/config.py"],
        ["tests/test_concurrency.py", "tests/test_v2_flags.py", "tests/test_v2_audit.py"],
    ),
    "8.3": (
        ["src/lsr/coordinator.py", "src/lsr/app.py", "src/lsr/dependencies.py"],
        ["tests/test_recovery_provider.py", "tests/test_v2_audit.py", "tests/test_v2.py"],
    ),
    "8.4": (
        ["src/lsr/tools/registry.py", "src/lsr/app.py"],
        ["tests/test_tools_security_context.py", "tests/test_v2_audit.py", "tests/test_v2.py"],
    ),
    "8.5": (
        ["src/lsr/providers/gateway.py", "src/lsr/providers/openai_compatible.py"],
        ["tests/test_v2.py", "tests/test_v2_audit.py", "reports/v2-audit-synthetic.json"],
    ),
    "8.6": (
        ["src/lsr/app.py", "src/lsr/coordinator.py"],
        ["tests/test_runtime.py", "tests/test_v2.py"],
    ),
    "8.7": (["skills/parallelism/SKILL.md", "src/lsr/context.py"], ["tests/test_v2_flags.py"]),
    "9.1": (
        [
            "src/lsr/dependencies.py",
            "src/lsr/rpc/__init__.py",
            "src/lsr/storage/migrations/003_v2.sql",
        ],
        ["tests/test_v2.py"],
    ),
    "9.2": (
        ["src/lsr/coordinator.py", "src/lsr/rpc/__init__.py"],
        ["tests/test_v2_flags.py", "tests/test_v2.py"],
    ),
    "9.3": (
        ["src/lsr/coordinator.py", "src/lsr/dependencies.py"],
        ["tests/test_concurrency.py", "reports/v2-audit-synthetic.json"],
    ),
    "9.4": (
        ["src/lsr/rpc/__init__.py", "src/lsr/budget.py"],
        ["tests/test_v2_flags.py", "tests/test_v2_audit.py"],
    ),
    "9.5": (
        ["src/lsr/rpc/schemas.py", "src/lsr/rpc/__init__.py", "src/lsr/context.py"],
        ["tests/test_v2.py", "tests/test_tools_security_context.py"],
    ),
    "9.6": (
        ["src/lsr/coordinator.py", "src/lsr/models.py"],
        ["tests/test_v2.py", "tests/test_v2_flags.py", "tests/test_v2_audit.py"],
    ),
    "10": (["src/lsr/profiles.py", "pyproject.toml"], ["docs/v2-audit.md"]),
    "11": (
        ["skills/parallelism/SKILL.md", "src/lsr/skills/builtin/parallelism/SKILL.md"],
        ["tests/test_v2_flags.py"],
    ),
    "12": (
        ["src/lsr/context.py", "src/lsr/skills/__init__.py"],
        ["tests/test_tools_security_context.py", "tests/test_spec_audit.py"],
    ),
    "13": (
        ["src/lsr/tools/workspace.py", "src/lsr/tools/registry.py", "src/lsr/headless.py"],
        ["tests/test_tools_security_context.py", "tests/test_v2.py", "tests/test_v2_audit.py"],
    ),
    "14": (
        ["src/lsr/storage/__init__.py", "src/lsr/models.py", "src/lsr/app.py"],
        ["tests/test_recovery_provider.py", "tests/test_v2_audit.py"],
    ),
    "15": (
        ["src/lsr/budget.py", "src/lsr/rpc/__init__.py", "src/lsr/config.py"],
        ["tests/test_tools_security_context.py", "tests/test_v2_audit.py", "tests/test_v2.py"],
    ),
    "16": (
        ["src/lsr/app.py", "src/lsr/coordinator.py"],
        ["tests/test_recovery_provider.py", "tests/test_v2_audit.py", "tests/test_v2.py"],
    ),
    "17": (
        ["src/lsr/events.py", "src/lsr/tracing.py", "src/lsr/storage/__init__.py"],
        ["tests/test_v2.py", "tests/test_v2_audit.py", "reports/v2-audit-synthetic.json"],
    ),
    "18": (
        ["src/lsr/profiles.py", "docs/profiles.md"],
        ["tests/test_v2_flags.py", "tests/test_v2.py"],
    ),
    "19": (
        ["src/lsr/headless.py", "src/lsr/channels/headless.py"],
        ["tests/test_v2.py", "tests/test_v2_audit.py"],
    ),
    "20": (["tests", "pyproject.toml"], ["reports/v2-audit-final.xml"]),
    "21": (["benchmarks/synthetic/__main__.py"], ["reports/v2-audit-synthetic.json"]),
    "22": (["src/lsr", "docs/architecture.md"], ["docs/v2-audit.md"]),
    "23": (["docs/v2-validation.md", "docs/v2-audit.md"], ["reports/v2-audit-final.xml"]),
    "24": (
        ["docs/v2-acceptance.md", "docs/v2-audit.md"],
        ["reports/v2-audit-final.xml", "reports/v2-audit-synthetic.json"],
    ),
    "25": (
        ["README.md", "docs/v2-validation.md", "docs/v2-audit.md"],
        ["reports/v2-audit-final.xml"],
    ),
    "26": (
        ["docs/architecture.md", "docs/design-decisions.md"],
        ["tests/test_runtime.py", "reports/v2-audit-final.xml"],
    ),
}


def main():
    root = Path(__file__).resolve().parents[1]
    source = root / "LSR_V2_SPEC.md"
    raw = source.read_bytes()
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    body = text[
        text.index("### Purpose", text.index("## 11.")) : text.index("\n---\n\n## 12.")
    ].strip()
    builtin = (root / "src/lsr/skills/builtin/parallelism/SKILL.md").read_text(encoding="utf-8")
    assert body in builtin
    assert builtin == (root / "skills/parallelism/SKILL.md").read_text(encoding="utf-8")
    entries, section = [], "1"
    for number, line in enumerate(text.splitlines(), 1):
        heading = re.match(r"^#{2,3}\s+(\d+(?:\.\d+)*)\.?\s+", line)
        if heading:
            section = heading[1]
        stripped = line.strip()
        if (
            not stripped
            or stripped.startswith("#")
            or not re.search(r"[A-Za-z0-9\u4e00-\u9fff]", stripped)
        ):
            continue
        major = section.split(".")[0]
        # Section labels 8/9 introduce their normative subsections.
        key = section if section in EVIDENCE else major
        if key not in EVIDENCE:
            key = "8.1" if major == "8" else "9.1"
        implementation, verification = EVIDENCE[key]
        for path in implementation + verification:
            assert (root / path).exists(), path
        classification = "code_or_field" if line.startswith("    ") else "requirement_or_guidance"
        verdict = "人工逐项审阅；代码/行为证据见引用，引用存在本身不等于行为证明"
        if major == "10":
            classification, verdict = (
                "deferred_optional",
                "原文明确非本次强制项；未启用 P2，条件要求不适用",
            )
        elif major == "22":
            classification, verdict = (
                "suggested_layout",
                "按职责提供等价模块；原文目录为建议，不强行拆分已可用实现",
            )
        elif major in {"1", "2", "23", "25", "26"}:
            classification = "delivery_or_process"
        entries.append(
            {
                "id": f"V2-L{number:04d}",
                "source_line": number,
                "section": section,
                "text": stripped,
                "classification": classification,
                "review": verdict,
                "implementation": implementation,
                "verification": verification,
            }
        )
    payload = {
        "source": source.name,
        "specification_sha256": hashlib.sha256(raw).hexdigest(),
        "source_lines": len(text.splitlines()),
        "indexed_text_lines": len(entries),
        "parallelism_skill_body_matches": True,
        "scope": "Traceability ledger of the manual audit, not an automatic semantic proof or a test count",
        "entries": entries,
    }
    destination = root / "docs/v2-audit-checklist.json"
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# V2 原文逐行核对索引",
        "",
        f"原文 SHA-256：`{payload['specification_sha256']}`。共索引 {len(entries)} 条非空文本行。",
        "",
        "本索引保留原行号，要求、字段、示例、建议与 P2 延后项分别标注。章节内条目共享经审阅的实现和测试组引用；行数不等于独立测试数量，文件存在不构成语义正确性的自动证明。实际复现与修复见 [本轮复核报告](v2-audit.md)。",
        "",
    ]
    for major in range(1, 27):
        lines += [
            f"## 第 {major} 节",
            "",
            "| 原行号 | 原文 | 分类 | 实现 / 验证 |",
            "|---|---|---|---|",
        ]
        for row in entries:
            if row["section"].split(".")[0] == str(major):
                label = row["text"].replace("|", "\\|").replace("`", "'")
                refs = "; ".join(row["implementation"] + row["verification"])
                lines.append(
                    f"| L{row['source_line']} | {label} | {row['classification']} | {refs} |"
                )
        lines.append("")
    (root / "docs/v2-audit-checklist.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {key: value for key, value in payload.items() if key != "entries"}, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
