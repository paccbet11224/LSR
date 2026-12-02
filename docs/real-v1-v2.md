# 真实模型 V1/V2 配对测试

请求模型：`deepseek-v4-flash`，接口主机 `api.lynwe.com`。所有结果来自真实 HTTP 请求，没有使用 Mock 生成模型决策。
V1 指当前代码的 `lsr_v1` 兼容 profile，V2 指 `lsr_v2` 优化 profile；两者共用正确性和安全修正，不能把本次结果说成历史 0.1.2 二进制的直接比较。
正式运行使用冻结源码 `D:\LSR\.lsr\real-eval-snapshot-v4`，避免同时进行的工作区修改影响样本；协议版本 4，Skill 指纹 `bed0076372f5b741ae054ef41feed2a089367f22d7b3bc1efd64a290fac5b21a`。
分阶段保留结果：V4 为完整场景覆盖，发现批量引用契约问题后另以 V5 重测并行；最新修复后的并行结果见后节，不把修复前样本冒称为最新代码的成绩。

最新 V5 并行复测（每版 n=2）：V1 中位 115.76s，V2 99.44s，V2/V1=0.86。这是本组观察值，不能保证普遍提速。

## 公平性与任务范围

- 正式阶段 20 个样本；每场景每 profile 计划 2 次，按 AB/BA 交替顺序。同一对使用相同数据种子、任务文本、基础指令、业务工具、模型及资源预算；10 对的任务/数据 Hash 与配置一致性已检查。
- V2 的 batch/dependency/自动 Parallelism Skill/优先调度等是显式处理变量，编排工具可用性因此有差别。V1 保留自身已有的 Session 并行、工具并行和 wait，未强制串行削弱基线。
- 每样本新 Agent、新 Memory Namespace、新数据库与工作区。并发 Run=3、LLM=3、I/O Tool=6；每请求输出上限 4096 Tokens、请求超时 60 秒，每任务截止 180 秒；详细预算见各样本 config.json。
- 业务输入是可复现的合成销售审计记录，模型推理与编排是真实的；没有给工具加入人工延迟。恢复任务在首次只读工具开始后真实关闭并重开 Runtime。
- 质量由独立整数/规则 oracle 按字段评分，并核验输入读取、指定子 Session 数和依赖顺序。格式错误、答案错误、任务协议违例和执行失败分别保留；这不能代表所有开放式写作或真实业务任务的质量。
- 并发峰值来自 HTTP 请求实际在途区间，不用 Session 数代替模型并发。等待整个资金委派范围后才计任务结束。
- HTTP 在途区间重叠只能证明客户端实际并发提交与等待，无法证明第三方服务内部权重推理也同时执行。
- 正式计时包含失败或格式违例样本；失败得更快不代表更高效率。每组仅两次，P95 不具有尾延迟估计价值。V1 本来就允许并行，这个对比不等于并行对串行的加速比。

## 完整场景阶段结果（V4，批量引用修复前）

下表为每组中位耗时；事实质量是固定字段检查平均分，不把 JSON 语法当作一个事实字段。完整成功仍使用原始协议：纯 JSON 或无前言的单独 JSON 代码块可解析，额外前言则格式失败。对只有一个 JSON 对象但含前言的答案，离线提取并评分事实，另记格式违规，不能把格式问题说成所有事实错误；原始评分不覆盖。小样本不做统计显著性、普遍提速或质量不下降保证。

| 场景 | V1 秒 | V2 秒 | V2/V1 | V1 完整成功 | V2 完整成功 | V1 事实质量 | V2 事实质量 |
|---|---:|---:|---:|---:|---:|---:|---:|
| direct | 3.43 | 3.66 | 1.07 | 50% (2) | 50% (2) | 100.0% | 100.0% |
| autonomous_audit | 74.84 | 65.23 | 0.87 | 50% (2) | 100% (2) | 100.0% | 100.0% |
| parallel_sessions | 112.34 | 162.64 | 1.45 | 50% (2) | 50% (2) | 100.0% | 100.0% |
| dependency_chain | 87.57 | 78.43 | 0.90 | 0% (2) | 0% (2) | 100.0% | 100.0% |
| recovery | 27.62 | 28.40 | 1.03 | 50% (2) | 0% (2) | 100.0% | 100.0% |

完整成功包含答案正确、按要求委派/依赖和整个任务范围成功；单纯答案正确不掩盖子任务失败。

## 稳定性与并行证据

| Profile | 运行成功 | 完整成功 | HTTP 调用 | 已报告 Tokens | HTTP 非 200/无响应 | 模型在途峰值 |
|---|---:|---:|---:|---:|---:|---:|
| lsr_v1 | 10/10 | 4/10 | 94 | 649595 | 0 | 3 |
| lsr_v2 | 10/10 | 4/10 | 81 | 723354 | 0 | 3 |

默认输出模式下，Runtime 关闭后重开并完成读取、未重复完成同一读取的恢复机制检查为 4/4；恢复任务的完整成功还额外要求回答格式正确，因此上表两者不可混用。没有测试 OS 断电或服务端内部故障。

### 并行/依赖样本明细

| 样本 | 秒 | HTTP | 子 Session | 在途峰值 | 完整成功 |
|---|---:|---:|---:|---:|---|
| parallel_sessions-r0-lsr_v1 | 107.27 | 20 | 3 | 3 | False |
| parallel_sessions-r0-lsr_v2 | 171.86 | 15 | 3 | 3 | True |
| dependency_chain-r0-lsr_v1 | 72.70 | 13 | 1 | 2 | False |
| dependency_chain-r0-lsr_v2 | 64.95 | 11 | 1 | 2 | False |
| recovery-r0-lsr_v1 | 26.69 | 4 | 0 | 1 | True |
| recovery-r0-lsr_v2 | 27.08 | 5 | 0 | 1 | False |
| parallel_sessions-r1-lsr_v2 | 153.42 | 14 | 3 | 3 | False |
| parallel_sessions-r1-lsr_v1 | 117.41 | 17 | 3 | 3 | True |
| dependency_chain-r1-lsr_v2 | 91.91 | 16 | 2 | 2 | False |
| dependency_chain-r1-lsr_v1 | 102.44 | 18 | 2 | 2 | False |
| recovery-r1-lsr_v2 | 29.72 | 5 | 0 | 1 | False |
| recovery-r1-lsr_v1 | 28.56 | 4 | 0 | 1 | False |

### 并行样本的开销位置

下表区分父模型交互与本地协调时间。HTTP 耗时之和可因并发大于墙钟；协调 RPC 时间之和也不是额外可直接相加的关键路径。缓存与服务负载未受实验控制，不能把跨阶段差异都归因于一项修复。

| 样本 | 父 HTTP | 父输入 Tokens | 父输出 Tokens | 全部 HTTP 秒之和 | 协调 RPC 秒之和 |
|---|---:|---:|---:|---:|---:|
| parallel_sessions-r0-lsr_v1 | 5 | 40224 | 2187 | 215.279 | 0.173 |
| parallel_sessions-r0-lsr_v2 | 7 | 92069 | 5400 | 265.045 | 0.186 |
| parallel_sessions-r1-lsr_v2 | 5 | 53048 | 5460 | 232.266 | 0.298 |
| parallel_sessions-r1-lsr_v1 | 7 | 69388 | 2359 | 200.293 | 0.342 |

### 所有失败与不完整项

- `direct-r0-lsr_v2`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `autonomous_audit-r0-lsr_v1`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `parallel_sessions-r0-lsr_v1`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `dependency_chain-r0-lsr_v1`：原始检查未通过 ['json']；协议不符 ['two_child_sessions', 'downstream_started_after_upstream']；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `dependency_chain-r0-lsr_v2`：原始检查未通过 ['json']；协议不符 ['two_child_sessions', 'downstream_started_after_upstream']；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `recovery-r0-lsr_v2`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `direct-r1-lsr_v1`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `parallel_sessions-r1-lsr_v2`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `dependency_chain-r1-lsr_v2`：原始检查未通过 []；协议不符 ['downstream_started_after_upstream']；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `dependency_chain-r1-lsr_v1`：原始检查未通过 ['json']；协议不符 ['downstream_started_after_upstream']；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `recovery-r1-lsr_v2`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。
- `recovery-r1-lsr_v1`：原始检查未通过 ['json']；协议不符 []；Run 错误 []；额外错误类型 None。原始答案/状态见 result.json。
  事实重评分：100.0%；纯 JSON 格式：False；事实全对：True。

### 工具调用错误（包括已恢复的错误）

- `parallel_sessions-r0-lsr_v2`：`[{"tool": "session_spawn_batch", "status": "COMPLETED", "error": {"code": "invalid_arguments", "message": "Batch items require unique non-empty client_ref values"}}]`。
- `dependency_chain-r0-lsr_v1`：`[{"tool": "eval_calculate", "status": "COMPLETED", "error": {"code": "invalid_arguments", "message": "Use a bounded integer expression with + - * // % and parentheses"}}]`。
- `parallel_sessions-r1-lsr_v2`：`[{"tool": "session_spawn_batch", "status": "COMPLETED", "error": {"code": "invalid_arguments", "message": "Batch items require unique non-empty client_ref values"}}]`。
- `dependency_chain-r1-lsr_v1`：`[{"tool": "eval_calculate", "status": "COMPLETED", "error": {"code": "invalid_arguments", "message": "Use a bounded integer expression with + - * // % and parentheses"}}]`。

## 用量与试跑保留

正式阶段实际 HTTP 请求 175，状态分布 `{200: 175}`，Provider 已报告总 Tokens 1372949，其中记录缓存 Tokens 823296。请求模型别名与服务返回模型标识分别保留，返回标识为 `['deepseek-v4-flash']`；无法独立验证服务商内部权重或路由。未获取可信单价，不估算金额。
正式阶段调用上限 200、Token 预留/结算上限 1800000。未知用量按预留保守统计，已计总量 1372949。

最初试跑也保留，不混入不同协议的正式结果：
- `parallel_sessions-r0-lsr_v1`：180.11s，25 次 HTTP，成功 False；错误 `[{"code": "timeout", "message": "Run deadline exceeded"}, {"code": "timeout", "message": "Run deadline exceeded"}, {"code": "timeout", "message": "Run deadline exceeded"}]`。
- `parallel_sessions-r0-lsr_v2`：155.06s，15 次 HTTP，成功 False；错误 `[{"code": "budget_exhausted", "message": "Real evaluation cohort call/token cap reached", "exception_type": "BudgetExceeded"}, {"code": "budget_exhausted", "message": "Real evaluation cohort call/token cap reached", "exception_type": "BudgetExceeded"}, {"code": "budget_exhausted", "message": "Real evaluation cohort call/token cap reached", "exception_type": "BudgetExceeded"}, {"code": "budget_exhausted", "message": "Real evaluation cohort call/token cap reached", "exception_type": "BudgetExceeded"}]`。

诊断阶段 `reports/real-v1-v2/matched-v2/report.json`：协议 2，计划每场景每 profile 2 次，保留 7 个样本、79 次已持久化请求，上限 160 次/1400000 Tokens。不同修订、未配对或人工中断项不混入正式比较。matched-v2 因 spawn/send 语义误用人工中止，未结束样本的请求用量可能未全部写入报告；corrected-v3 达到 160 次共享上限，尾部未完成：
- `direct-r0-lsr_v1`：7.91s，成功 True，错误 `[]`。
- `direct-r0-lsr_v2`：7.09s，成功 True，错误 `[]`。
- `autonomous_audit-r0-lsr_v1`：55.31s，成功 True，错误 `[]`。
- `autonomous_audit-r0-lsr_v2`：94.66s，成功 True，错误 `[]`。
- `parallel_sessions-r0-lsr_v1`：115.91s，成功 False，错误 `[{"code": "budget_exhausted", "message": "Estimated request exceeds remaining token allocation", "exception_type": "BudgetExceeded"}, {"code": "budget_exhausted", "message": "Estimated request exceeds remaining token allocation", "exception_type": "BudgetExceeded"}]`。
- `parallel_sessions-r0-lsr_v2`：138.52s，成功 True，错误 `[]`。
- `dependency_chain-r0-lsr_v1`：90.22s，成功 False，错误 `[]`。

诊断阶段 `reports/real-v1-v2/corrected-v3/report.json`：协议 3，计划每场景每 profile 2 次，保留 17 个样本、160 次已持久化请求，上限 160 次/1400000 Tokens。不同修订、未配对或人工中断项不混入正式比较。matched-v2 因 spawn/send 语义误用人工中止，未结束样本的请求用量可能未全部写入报告；corrected-v3 达到 160 次共享上限，尾部未完成：
- `direct-r0-lsr_v1`：6.64s，成功 True，错误 `[]`。
- `direct-r0-lsr_v2`：6.77s，成功 True，错误 `[]`。
- `autonomous_audit-r0-lsr_v1`：55.17s，成功 False，错误 `[]`。
- `autonomous_audit-r0-lsr_v2`：152.84s，成功 True，错误 `[]`。
- `parallel_sessions-r0-lsr_v1`：104.23s，成功 True，错误 `[]`。
- `parallel_sessions-r0-lsr_v2`：157.25s，成功 True，错误 `[]`。
- `dependency_chain-r0-lsr_v1`：60.88s，成功 False，错误 `[]`。
- `dependency_chain-r0-lsr_v2`：66.84s，成功 False，错误 `[]`。
- `recovery-r0-lsr_v1`：32.30s，成功 True，错误 `[]`。
- `recovery-r0-lsr_v2`：31.59s，成功 False，错误 `[]`。
- `direct-r1-lsr_v2`：4.38s，成功 True，错误 `[]`。
- `direct-r1-lsr_v1`：3.94s，成功 True，错误 `[]`。
- `autonomous_audit-r1-lsr_v2`：73.17s，成功 True，错误 `[]`。
- `autonomous_audit-r1-lsr_v1`：86.20s，成功 True，错误 `[]`。
- `parallel_sessions-r1-lsr_v2`：120.67s，成功 True，错误 `[]`。
- `parallel_sessions-r1-lsr_v1`：140.45s，成功 False，错误 `[]`。
- `dependency_chain-r1-lsr_v2`：79.28s，成功 False，错误 `[{"code": "budget_exhausted", "message": "Real evaluation cohort call/token cap reached", "exception_type": "BudgetExceeded"}]`。

试跑的输出上限为 1536，任务数据更长，曾出现重复委派与超时；其第二组还受到共享 40 次请求上限截断，所以试跑不能作为 V2 提速/不提速证据。正式阶段双方同时改用 4096 输出上限、更简洁委派说明和同样缩小的数据集，并提高整体实验调用上限；并未只调整其中一个 profile。

## 修复与复测

- 试跑出现多次恰好达到 1536 输出上限的响应，触发完整性复核。代码检查与确定性测试确认，原实现会接受 finish_reason=length/content_filter 的工具批次；现已在持久化时拒绝整批执行、保留实际 Usage，并记录 llm.response.incomplete。旧试跑未保存 finish_reason，因此不把截断说成重复委派的已证实唯一原因。
- RPC 的 requested_tools 参数现在说明它要求 permission capability，而非 Provider 函数名；避免模型猜测权限格式。
- 澄清 spawn/spawn_batch 默认自动开始首个 Run，send 会创建新 Run、不会给当前 Run 补输入。修复前真实模型把 send 当作启动/补充消息，造成重复工作与预算耗尽。此修改统一应用于 V1/V2；没有在 Harness 中按任务语义自动去重或硬编码编排。
- 补充兼容 Provider 缓存计数与服务返回模型标识；既保留标准 prompt_tokens_details，也支持兼容的缓存命中计数。
- 去掉未显式声明时对子 Session 自动复制整段父目标的行为，改存 parent_objective_ref；显式 global_objective 与公共 constraints 仍继承。减少无意义上下文，避免孩子重新执行父任务。对应两个回归用例通过。
- 在保留 TXT 的原始 Parallelism Skill 正文后，追加轻量成本指导：可由确定性工具处理的小输入优先单 Session，显式要求隔离子任务时遵守要求，父任务整合结果而非完整重算；不引入强制 Planner、Reviewer、固定图或任务分类器。
- 正式实验使用双方相同的调整后配置，所有失败仍记录，未挑选最好的一次重跑充当平均值。
- 编排自主性保留：如果模型忽略明确的子 Session/依赖要求，则记为任务协议失败；不在 Harness 中检测任务语义后强制重写执行图。本次真实模型结果不能代替确定性依赖调度回归测试。
- 在 V4 冻结快照之外增加显式可选 llm.response_format=json_object，默认关闭，用来给只收 JSON 的应用申请 Provider 格式约束；它不验证字段正确性或自动编排。速度表未启用此选项，单独验证数据不混入。启动接口检查的提示和标记验证也同时适配 JSON。
- 真实并行样本两次暴露 spawn_batch 的 Schema/执行端契约不一致：client_ref 声明可选，执行端却要求所有项必填，模型因此退回逐项创建。现为省略项生成确定、唯一的返回引用，避开显式标签和依赖标识；显式重复标签仍拒绝，原子事务/预算/权限/幂等与依赖校验保持。新增混合匿名/显式标签与依赖重放回归。
- 核心回归 243 项通过（此前 208 项＋本轮 35 项）；记录 reports/real-v1-v2/final-regression.xml。源码 lint/format/compile 检查及 TXT Skill 原文核对另行执行；不把文档索引行数算成测试数。

## 复现与原始证据

实验源码快照和 SHA-256 清单另保存在 reports/real-v1-v2/snapshots/{corrected-v3,final-v4,postfix-v5}.zip；各快照仅包含源码、默认项目元数据与评测夹具，不包含本机模型凭据。V5 修复批量匿名引用并支持显式 JSON 选项；其并行复测关闭 JSON 选项，JSON 验证单独启用。未执行的 json-option 初版快照也保留，但不是成绩来源。

```powershell
.venv\Scripts\python.exe -m benchmarks.real_compare --output reports/real-v1-v2/new-run --repetitions 2 --max-calls 200 --max-tokens 1800000
.venv\Scripts\python.exe scripts/report_real_comparison.py --input reports/real-v1-v2/final-v4/report.json --pilot reports/real-v1-v2/pilot/report.json --output docs/real-v1-v2.md
.venv\Scripts\python.exe -m pytest -q
```

默认复用 `.lsr/launcher/config.toml` 的模型与 Windows 当前账户加密凭据，密钥只在进程环境中短暂使用，不写入报告。输出目录必须为新目录，避免覆盖已有失败证据。真实调用会计入所配置服务的用量。

正式数据：`reports/real-v1-v2/final-v4/report.json`；试跑：`reports/real-v1-v2/pilot/report.json`；每个 samples 子目录含 task.txt、inputs.json、config.json、result.json、trace.jsonl 和 SQLite。源代码指纹 `f5c9fc7da8d0e8823b7259537f4b42a1b26f6234521b3e1e1277d53666994993`，夹具指纹 `c1f00e6830e7d00aad4ce067d8b74bca790d92d85ac73c8a1628a4c1ca389cc4`。

这些是小规模真实模型＋可评分夹具的结果，不是开放任务大样本 Benchmark；第三方服务负载、缓存、网络与模型随机性仍会影响耗时。

## 批量引用修复后的重点并行复测（V5）

数据 `reports/real-v1-v2/postfix-v5/report.json`，源码 `D:\LSR\.lsr\real-eval-snapshot-v5`。每 profile 两次，同一数据/指令/预算，AB/BA 换序；2 对 Hash 与配置一致性通过。所有新样本均保留，不用最好的一次替换 V4。JSON 格式选项关闭。

| 样本 | 秒 | HTTP | 子 Session | 在途峰值 | 事实质量 | 完整成功 | 工具错误数 |
|---|---:|---:|---:|---:|---:|---|---:|
| parallel_sessions-r0-lsr_v1 | 110.16 | 14 | 3 | 3 | 100.0% | True | 0 |
| parallel_sessions-r0-lsr_v2 | 94.67 | 17 | 3 | 3 | 100.0% | True | 0 |
| parallel_sessions-r1-lsr_v2 | 104.20 | 14 | 3 | 3 | 100.0% | True | 0 |
| parallel_sessions-r1-lsr_v1 | 121.36 | 13 | 3 | 3 | 100.0% | True | 0 |

| Profile | n | 中位秒数 | 中位 HTTP 次数 | 完整成功率 |
|---|---:|---:|---:|---:|
| lsr_v1 | 2 | 115.76 | 13.5 | 100% |
| lsr_v2 | 2 | 99.44 | 15.5 | 100% |

这组检验具体接口修复与并行行为，样本仍很少。两版均可并行；速度差还受模型输出、缓存和服务负载影响。即使去掉 RPC 错误，也不保证模型不重复分析或遵守输出格式。

实际批量调用证据（空列表代表模型未选择 batch，并非接口失败）：

- `parallel_sessions-r0-lsr_v1`：`[]`。
- `parallel_sessions-r0-lsr_v2`：`[{"items": 3, "omitted_refs": 3, "ok": true}]`。
- `parallel_sessions-r1-lsr_v2`：`[{"items": 3, "omitted_refs": 3, "ok": true}]`。
- `parallel_sessions-r1-lsr_v1`：`[]`。

## 显式 JSON 输出兼容性复测（单独阶段）

数据 `reports/real-v1-v2/json-diagnostic-v5/report.json`：共 4 个样本、4 次 HTTP。双方仅在此阶段同时显式设置 response_format=json_object；单独验证语法和工具恢复兼容性，不据此比较默认模式的速度。

| 样本 | 运行成功 | 完整成功 | 纯 JSON | 事实全对 | 必需输入已读 | 恢复已执行 |
|---|---|---|---|---|---|---|
| direct-r0-lsr_v1 | True | True | True | True | True | False |
| direct-r0-lsr_v2 | True | True | True | True | True | False |
| recovery-r0-lsr_v1 | True | False | True | False | False | False |
| recovery-r0-lsr_v2 | True | False | True | False | False | False |

格式参数是否真正被服务遵守以这些原始响应为准；不能把仅 HTTP 200 当作严格格式支持。对其他 Provider 仍需独立验证，不静默回退。
本次 JSON 诊断的两个恢复任务均未读取必需输入、未触发恢复，答案事实未通过；启动预检也在原生工具调用阶段失败。因此没有把 JSON 模式作为解决当前工具任务格式稳定性的有效方案，默认继续关闭。不把正文里的 JSON 工具描述伪装成 native tool_calls，也不为了获得通过结果而强制改写模型编排。

```powershell
.venv\Scripts\python.exe -m benchmarks.real_compare --json-output --scenarios direct recovery --repetitions 1 --max-calls 30 --max-tokens 250000 --output reports/real-v1-v2/new-json-check
```

JSON 模式启动三步协议检查：成功 False，2 次请求，阶段 `tool_call`，耗时 5.72s；诊断：基础对话可用，但模型没有正确返回结构化 tool_calls；LSR 真实模式暂不启动。 数据 `reports/real-v1-v2/json-preflight.json`。
