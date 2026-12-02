# LSR V2 实际验证报告

验证日期：2026-11-25（Asia/Shanghai）。Python 3.12.14，Windows，本地单 Runtime 进程。

第二轮逐项审查与实证修复见 [复核报告](v2-audit.md)；原文逐行证据见 [核对索引](v2-audit-checklist.md)。原 174 项记录保留为历史，本轮新增 34 项，共 208 项。

后续真实模型阶段：新增 35 项协议、输出格式、评分、批量引用及委派上下文回归，已知核心测试共 **243 passed**，
记录 `reports/real-v1-v2/final-regression.xml`。真实模型结果、失败项和复测见
[V1/V2 实测报告](real-v1-v2.md)。下文 208 项和 0.2.1 分发包记录属于此前审查阶段。

## 实现与 V1 对照

原有 0.1.2 源码已在修改前封存至 `benchmarks/baselines/lsr-v1-0.1.2.zip`，SHA-256 文件清单为 `v1-manifest.json`。原基线实际测试 139 项全部通过；未人为删除或弱化其 Session 并发、并行安全读取、wait、预算、权限或恢复能力。

V2 新增：原子 spawn_batch 与内容指纹；持久化 Run 依赖及统一循环检测；Ready 执行段派发；优先级、Aging、关联请求公平性与检查点合作让出；独立 I/O/控制 RPC 许可；规范资源读写冲突协调；共享持久化 RPM/TPM Gateway 和重试预算；缓存 Token 记录；轻量委派 contract；Parallelism Skill；五 Profiles/独立 Flags；Headless 任务范围 API/JSON CLI；成果与 JSONL 导出、因果事件关键路径分析。

保持的架构：一个 Agent Loop，LLM 自主决定任务拆解和编排，SQLite+asyncio 模块化单体；无必经 Router/Planner/Review、无角色框架、无每轮记忆总结。原 CLI、Start.cmd、配置向导、Memory、Artifact、UNKNOWN 恢复继续保留。

## 实际检查结果

- pytest：**208 passed，0 failures，0 errors，0 skipped**。证据 `reports/v2-audit-final.xml`；本轮新增 34 项，V1 原 139 项仍通过。
- Ruff lint 与 format 检查通过；compileall 通过。项目未配置独立静态类型检查器，不声称进行了未配置的 type check。
- A–G：11 个变体 × 3 次 = 33 个实际样本（含 TPM-only），全部机制断言通过；原始数据 `reports/v2-audit-synthetic.json`，每个样本保留独立数据库和 JSONL 路径。
- 无交互 CLI：`reports/v2-audit-task-result.json`，4 个 Run 全成功，3 个 Artifact 已导出到同名 `-artifacts/` 目录。
- 批量依赖演示：`reports/v2-batch-result.json`，4 个 Run 全成功，3 个 Artifact，轨迹 `reports/v2-batch-trace.jsonl`。
- wheel/sdist：`dist/v2/llm_session_runtime-0.2.1-*`，无隔离构建成功；从解包 wheel 执行 CLI 同样 4 Run 成功、3 成果；sdist 已排除临时数据库。分发包检查记录见 `reports/v2-packaging.json`。

## 实测合成数据

以下为 3 次端到端墙钟中位数（秒），含应用初始化、持久化与协调，不只计算模拟等待。A 并行用同步屏障确认 4 个请求进入，E 使用独立安全工具，F 使用同一可变资源。

| 场景 | 变体 | 中位秒数 | Run 峰值 | LLM 峰值 | 父 LLM 轮数 |
|---|---|---:|---:|---:|---:|
| A | sequential | 0.312 | 1 | 1 | 0 |
| A | parallel | 0.172 | 4 | 4 | 0 |
| B | dependencies | 0.265 | 3 | 2 | 3 |
| C | individual | 0.265 | 2 | 1 | 5 |
| C | batch | 0.187 | 4 | 1 | 3 |
| D | nested | 0.234 | 2 | 1 | 0 |
| E | sequential | 0.250 | 1 | 1 | 2 |
| E | parallel | 0.125 | 1 | 1 | 2 |
| F | contended | 0.265 | 1 | 1 | 2 |
| G | limited | 0.204 | 4 | 2 | 0 |
| G | tpm_only | 0.375 | 4 | 1 | 0 |

B 的下游在自身前置成功后开始，未等无关慢 Run；C 批量将父编排轮数从 5 降至 3；D 递归正常完成；E 工具峰值从 1 到 4；F 四次写最终计数为 4，冲突 handler 峰值为 1；G 分别检查共享 RPM/TPM 和无 RPM 配额的 TPM-only，A/E 还实际断言并行中位耗时小于顺序，E 检查结果关联。使用 80ms 合成窗口以控制验证耗时，生产窗口默认 60s。

本表都是 Mock 工程机制验证，不是模型能力 Benchmark。后续真实模型评测独立列于
[实测报告](real-v1-v2.md)，不能用本表推断模型准确率、质量保持或真实任务加速。

## 安全边界与已知限制

- 单进程 asyncio + SQLite；OS lease 拒绝同库多 Runtime，不提供分布式执行保证。
- Session/Workspace 为应用逻辑隔离；没有 OS sandbox，默认无终端，不对恶意宿主或第三方 handler 提供内核安全保证。
- 路径/链接/大小、身份、跨 Agent、权限、预算和配置配额由代码检查。共享目录仅可信宿主可授予，模型不能提升自身权限。
- API Key 不自动写入状态或事件；用户消息、记忆、成果按功能要求持久化，数据库和导出文件仍应按用户数据保护。
- Token 为保守 UTF-8 启发式估算；真实 Usage 用于结算。丢失的网络响应、失败重试用量未知时按预留保守记账。
- Profile 开关不能绕过硬 RPM/TPM；关闭 rate_limit_aware 仅禁用窗口内提前回收 Token 额度。
- 检查点调度不能抢占进行中的 LLM/工具，交互响应受当前调用超时和执行截止时间约束；没有复杂全局最优调度。
- 不重复已确认调用；未知外部非幂等效果为 UNKNOWN，需可信宿主确认；取消不能撤销已发生外部效果。
- 旧 V1 模型工具的持久化 spawn 参数可迁移指纹；缺失原参数的旧宿主幂等记录安全拒绝，需宿主迁移。
- Headless 保守地将全部委派 Run 纳入必需范围；输入附件目前限有界 UTF-8 文件，Artifact 为有界文本/JSON。
- 事件关键路径为实际记录的因果链，受事件完整度与跨重启墙钟偏移限制；不等于理论最优路径。
- P2 自适应模型、分布式 Worker、推测执行等未实现。

## 环境与复现

工作目录 `D:\LSR`；新增源码、依赖缓存、构建临时文件、测试目录、原始轨迹和成果均使用 D:。当前工作区没有可用 Git 元数据，因此使用源码 ZIP 与哈希清单保存 V1；未伪造 Commit。

Windows 沙箱会把 asyncio socketpair 卡在本机 accept，首次测试在启动事件循环时阻塞。经获准的本机执行后 Mock 测试正常完成，不需要真实 API Key 或外网。本报告原阶段未运行付费 Provider；后续真实调用独立记录。

```powershell
Set-Location D:\LSR
$env:UV_CACHE_DIR = 'D:\LSR\.cache\uv'
$env:TEMP = 'D:\LSR\.lsr\v2-build-tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
.venv\Scripts\python.exe -m pytest -q --basetemp=.lsr/reproduce --junitxml=reports/v2-reproduce-junit.xml
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m compileall -q src
.venv\Scripts\python.exe -m benchmarks.synthetic --output reports/v2-audit-synthetic.json --repetitions 3
.venv\Scripts\python.exe -m lsr run --profile lsr_v2 --mock --task-file examples/v2-task.txt --workspace .lsr/headless-reproduce --output reports/task-result.json --trace reports/task-trace.jsonl
.venv\Scripts\python.exe examples/v2_batch.py
.venv\Scripts\python.exe -m lsr.tracing reports/v2-batch-trace.jsonl
.venv\Scripts\python.exe scripts/audit_v2_spec.py
.venv\Scripts\python.exe scripts/export_rpc_schema.py
.venv\Scripts\python.exe -m build --no-isolation --outdir dist/v2
.venv\Scripts\python.exe scripts/check_v2_package.py
```

本次测试为避免全局第三方 pytest 插件，设置 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` 并显式加 `-p pytest_asyncio.plugin`；环境干净时直接执行上面的 pytest 命令即可。未配置类型检查器，无额外类型检查命令。
