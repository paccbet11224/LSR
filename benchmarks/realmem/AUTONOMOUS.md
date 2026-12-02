# RealMem 原生 V2 自主工作评测

入口是 `python -m benchmarks.realmem.suite`。此前 `method.py` 的固定两阶段方法
保持为独立受控原型；本实验没有付费 Router 或固定项目分配步骤。

## 冻结的主比较

固定上游 commit `67afd0891d603adcc4458ff0449df306ef296b7a`，校验 Git blob SHA。
全部 10 人物、2055 段原始对话、1415 个原始查询。保留问题、参考答案和时间顺序。
每段所有查询读取之前已完成对话；之后才向模型提供当前对话全文。只向模型提供
speaker/content 和无语义顺序来源编号，禁止参考记忆、项目标签、人物描述进入生成输入。

两个条件共享模型、采样参数、Skill、64000 token 上下文、4096 token 输出上限、
相同外部记忆/Artifact/原文检索工具及每事件资源限制。每事件最多 40 次推理、600 秒，
限制死循环；总请求及总 Token 根据用户明确授权不设上限。

- `single_session`：一个持续的推理上下文，关闭创建子 Session 和向其他 Session 发起 Run。
  同样可使用外部记忆、原文词法检索、Artifact、上下文压缩和并行工具调用。
- `multi_session_v2`：同一个根上下文，模型可调用原生 Session 工具，自主新建、复用、
  委派和并行，最多 3 个同时推理。宿主不根据项目/问题内容选择 worker，不强制委派。

`skills/realmem-work/SKILL.md` 经原生 SkillLoader 加载，作为所有 Session 共有的
任务指导。根还加载 `session-orchestration`；V2 原有并行指导保持不变，两组均提供。
新增的 `source.search/read` 是无模型调用的只读业务工具：FTS5 BM25 词法检索和分页
读取合法原文。两组接口与可见内容相同。没有自动提炼事实、项目分类或隐藏检索提示。

查询在已提交 SQLite 状态的副本中执行，允许重新激活已有工作 Session。查询自己的
记忆/Session/回答变化全部丢弃，避免污染下一题及后续观察。副本与正式根共用相同身份，
单 session 条件始终仅有一个可推理的 Session。备份、启动、工具、推理、校验、审计导出
和关闭耗时均计入对应事件。已完成事件的重入不重复推理；部分事件恢复标记为 resumed，
不能拿剩余运行时间计算提速。未完成观察会阻断该条件的后续输入，漏答保留在分母中。

## 计时、负载与完整质量

同人物同事件的两种条件相邻执行，AB/BA 顺序按人物和事件交替。`--lanes` 控制独立
人物评测并发；每个人物自身依然严格按因果顺序，两组不同时运行同一人物事件。
`lanes=1` 测无其他本实验流量干扰的延迟；`lanes>1` 测相同共享 API 负载下的配对延迟，
不能把它宣称成独占服务的加速。总时间是各事件端到端时间之和，另报查询与维护时间；
它不是并发人物整批执行的墙钟时间。评分在全部生成结束后开始，不与生成争抢服务。
10 人物并发的基础设施探测遇到 HTTP 429，已中止并保留账本，不能当正式结果。
正式轮使用 3 个独立人物队列，并在所有 Runtime 之上共享 3 个 HTTP 推理名额；
429 触发共享冷却，所有排队/冷却均计时且另外记录。此传输限制不改变模型如何拆任务。

保留原始 HTTP 请求/成功响应（压缩、不含授权头）、实际 Usage、每事件所有 Run、工具、
原始消息和 trace。区分委派工具尝试、真正子 Run、向旧 Session 发起新 Run，以及实际
HTTP 重叠。父请求耗时包含父本身的工作，不能全称为框架开销。SQLite/协调开销单列。

评分使用上游 `QA_eval_prompt` 原文及相同拼接方式，0–3 分，按 query_id/原始位置取得
真值，评分输入隐藏实验条件。不评分额外项目任务，不改变参考答案。本次沿用同一
deepseek-v4-flash 作为 judge，所以属于同模型 LLM 评分；不等于官方指定模型成绩，
也不能代替独立评审。自适应原文检索不是官方 Top-K 设置，不报告 Recall@K/NDCG。

所有 1415 个查询均在分母：未提交答案计 0；评分失败保留为未知，禁止据此宣称质量
达标。完整答案直接送入评分器，不截断为摘要。JSON/来源引用错误和子任务失败另外报告。
以人物为独立簇 bootstrap 10000 次，报告 QA 差值和时间比的 95% 区间。预设可接受质量
差值界为归一化均分 -0.02（原始 0–3 分的 -0.06），并同时给原始差值供重新判断。
少于 5 人物仅报告描述性数字；不做非劣推断。只有完整、无恢复截断的成对工作量才给
提速结论。一次完整通过仍不构成多次运行或跨模型普遍性证据。

开发冒烟使用 Oliver_Smith 前 3 段（1 个查询），仅验证接口/协议，不据其 QA 结果调参。
正式完整集会包含该前缀，报告需注明这处开发曝光；保留 9 个未用于冒烟的人物作为
额外敏感性分析。正式启动后不根据中途得分改 Skill、代码或样本。

## 运行与恢复

```powershell
.\.venv\Scripts\python.exe -X utf8 -m benchmarks.realmem.suite inventory --data .cache/realmem/67afd0891d603adcc4458ff0449df306ef296b7a
.\.venv\Scripts\python.exe -X utf8 -m benchmarks.realmem.suite run --data .cache/realmem/67afd0891d603adcc4458ff0449df306ef296b7a --config .lsr/launcher/config.toml --output reports/realmem-autonomous-full-stable-20261202 --real --unlimited --lanes 3
```

相同参数加 `--resume` 恢复；`--phase generate/grade/all` 可分阶段。数据、代码、Skill、
模型配置和 lane 数绑定到实验目录，变化时拒绝自动恢复。当前生成失败的事件不会被
悄悄重跑并覆盖；原始失败保留。所有费用以 `accounting/requests.jsonl` 的实际 HTTP 尝试
为依据；缺失 Usage 的尝试保留估算预留，账本不把它当免费。新输出都留在 D:。
