# Headless task integration

```python
from pathlib import Path
from lsr import AgentRuntime, Settings


async def evaluate():
    settings = Settings(profile="lsr_v2")
    # Set settings.storage to a fresh benchmark directory when needed.
    async with AgentRuntime(settings) as runtime:
        task = await runtime.task_api.submit("Analyze supplied input", inputs=[Path("input.txt")])
        outcome = await runtime.task_api.wait(task.id, timeout=300)
        children = await runtime.task_api.inspect(task.id)
        await runtime.task_api.export(task.id, Path("result.json"), Path("trace.jsonl"))
```

每次 submit 创建新 Agent identity、Memory Namespace 和 Session 工作目录。输入为宿主明确授权
的普通 UTF-8 文件，拒绝链接、重名及超限文件；默认不开放终端。无需额外认知路由模型。
`inspect` 通过持久化预算边查询整个任务范围，包括给复用 Session 发送的新 Run。
`cancel` 按此范围取消；既有 `coordinator.cancel(cascade=True)` 按 Session 后代取消。

`wait` 等待整个任务范围，底层 `runtime.wait` 则只观察指定 Run 的终态。
只有所有委派 Run 都成功，任务才 `succeeded=true`；失败或取消返回 FAILED；等待超时或
SUSPENDED 返回 INCOMPLETE。父 Run 的回答可以先持久化，不能据此宣布整任务完成。
当前保守地把所有委派工作当作必需工作，不提供脱离任务范围的后台委派。

`artifacts` 返回范围内成果，`export` 保存 JSON 结果、JSONL 事件，以及以 Artifact ID 命名的
独立文本文件（`<output-stem>-artifacts/`），保留 Hash/来源元数据。
Usage 汇总每个 Run 自身消耗一次，不再加预算预留，避免重复计算后代。

```powershell
python -m lsr run --profile lsr_v2 --mock --task-file examples/v2-task.txt --workspace .lsr/headless --output reports/task-result.json --trace reports/task-trace.jsonl
```

`--config config.toml` 选择真实 Provider；`--mock` 强制 Mock；`--input input.txt` 可以重复。
`--timeout` 默认 300 秒；超时或挂起时 CLI 取消此范围并导出实际状态，退出码 1；成功退出码 0。
标准输出仅一行 JSON 摘要，完整结果在 `--output`，不解析交互输出。路径由调用者指定，建议 D:。
原有 `python -m lsr --mock --demo parallel` 与 Start.cmd 配置向导继续使用。

0.2.1：附件先有界读取和校验，再原子创建 Agent/Session；拒绝不会消耗身份或 Session 配额。成果以原始 UTF-8 字节导出，Windows 不转换换行。CLI 仅在明确给出 --profile 时覆盖配置，拒绝负/非有限超时和结果/轨迹同路径。
