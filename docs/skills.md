# Skills

内置目录：`src/lsr/skills/builtin/{session-orchestration,context-management,verification}/SKILL.md`。
目录发现、名称、描述、正文验证、版本与 SHA-256 内容哈希均已实现。默认只有元数据进入
Context；skills.load 持久化当前 Session 的启用列表。Main 有精简编排提示，不默认装入所有正文。

自定义目录由 TOML 的 skills.directory 指定，在其一级子目录中放置 SKILL.md：

```markdown
---
name: project-review
description: Review the current project using evidence and focused tests.
version: 1
resources: checklist.md, examples.md
---
Read only relevant context. Verify changes with focused deterministic checks.
```

Frontmatter 采用明确的简单 `key: value` 格式，是 YAML 的单行子集；不支持多行 YAML、嵌套
对象或隐式执行配置。resources 是可选逗号分隔的相对路径列表，不能逃出 Skill 目录。
它们只是资源引用，不会自动注入正文。相同名称冲突直接报错，自定义 Skill 不静默覆盖内置规则。

编排 Skill 包含意图理解、任务连续性、有限委派、并发成本、动态协调、成果整合与验证指导。
Context Skill 强调相关信息、摘要、数据来源和指令边界；Verification Skill 指导选择测试、
Schema、数据一致性或来源检查，并明确非强制每次调用的模型审查阶段。
任何 Skill 都不能授予权限、扩大预算或改变状态机。

