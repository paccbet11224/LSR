# 本地配置向导与一键启动

在资源管理器中打开 `D:\LSR`，双击 **Start.cmd**。

首次启动会依次要求本地填写 API 根地址、模型 ID、API 密钥。地址和模型可以回车使用来自
用户提供的 `用户指南.md` 的默认值：

| 配置 | 默认值 |
|---|---|
| API 根地址 | https://api.lynwe.com/v1 |
| 模型 ID | deepseek-v4-flash |
| 认证 | Authorization: Bearer API_KEY |
| 输出 Token 参数 | max_tokens |
| 进程内密钥变量 | SPARK_HK_API_KEY |

邀请码用于平台注册，不是调用密钥。请在服务面板的「API 密钥」页面复制实际调用密钥。
本向导不注册账号、不修改余额或分组，也不会修改 Codex 的全局 config.toml。指南中给 Codex
使用的 Responses 配置与本项目分开；LSR 使用指南 curl/Python 示例的 Chat Completions 接口。

## 首次使用

1. 双击 Start.cmd，确认界面显示的地址与模型。
2. 在本机输入密钥。输入不回显，不需要把密钥发到聊天或放在命令行参数里。
3. 自动执行真实协议验证。每轮最多 3 个请求，不自动重试、不运行 Benchmark，可能产生费用。
4. 验证通过后保存配置与加密凭据，立即进入真实 CLI，可输入自然语言或 `/help`。
5. 输入 `/exit` 结束。下次双击自动读取已保存配置，重新验证后再进入真实模式。

进入 CLI 后默认开启 [实时任务树](live-tasks.md)，自动显示模型创建的子 Session、职责和
并行状态。已经打开的旧进程需要输入 `/exit`，再双击 Start.cmd，才能使用更新后的界面。

修改配置：双击 **Configure.cmd**。已有密钥可回车保留；新密钥只在验证成功后保存。

PowerShell 中也可执行：

```powershell
cd D:\LSR
.\Start.cmd
.\Configure.cmd
.\Start.cmd -VerifyOnly
.\Start.cmd -Help
```

直接使用已有 Python 环境：

```powershell
.\.venv\Scripts\python.exe -m lsr.launcher --project D:\LSR
.\.venv\Scripts\python.exe -m lsr.launcher --project D:\LSR --configure
.\.venv\Scripts\python.exe -m lsr.launcher --project D:\LSR --verify-only
```

缺少 .venv 时，启动脚本会尝试使用已安装的 uv 创建 Python 3.12 环境并安装依赖。
依赖缓存和下载目录位于项目的 `.cache/`。当前交付环境已经安装，无须重新安装。
脚本只为当前启动进程设置执行策略与环境变量，不改系统全局设置。

## 自动验证的内容

- 基础对话：认证、模型和文本回答标记正常。
- 结构化工具调用：模型返回合法 tool_calls、函数名称及随机 nonce 参数。
- 工具结果回传：带匹配 tool_call_id 的结果可被接受，并获得最终验证标记。

验证工具只返回随机 nonce，不执行文件操作或真实 Session 工具。
单次输出限制为 512 Tokens，每轮最多 3 次请求，整体超时为 120 秒；隐藏推理等实际计费以
服务端为准。失败后可选择重试、修改配置或退出，运行时不会在验证失败后启动。
验证证明这三个协议路径可用，不保证每个业务任务、全部工具 Schema 或模型规划都正确。

## 配置、密钥和会话保存在哪里

- `.lsr/launcher/config.toml`：非敏感配置与密钥文件引用，不包含明文密钥。
- `.lsr/launcher/api-key-*.dpapi`：当前 Windows 用户账户加密的密钥。
- `.lsr/launcher/validation.json`：最后一次验证结果、阶段、耗时和 Usage，不含密钥及原始响应。
- `.lsr/real/`：真实模式的数据库、工作目录和成果，与原 `.lsr/state.sqlite3` 的 Mock 历史分开。

这些本地文件位于 D:，已由 `.gitignore` 中的 `.lsr/` 排除。加密文件先写入，配置指针最后原子
提交，保存失败不会把旧地址与新密钥错误配对。配置向导使用本地文件中的地址/模型，不受其他
终端设置的 LSR_BASE_URL/LSR_MODEL 意外覆盖；密钥仅在启动进程内临时设置，并在退出时恢复。

Windows 加密使用当前用户 DPAPI，没有启用机器范围解密。更换 Windows 用户或无法解密时需要
重新输入；同一账户中的其他程序仍属于同一安全边界。实现依据见
[CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) 和
[CryptUnprotectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptunprotectdata)。
其他操作系统不保存密钥，需要每次输入；不会退回明文文件保存。

如果需要调整高级参数，可编辑本地 config.toml，例如将 output_token_parameter 改为服务商
支持的 max_completion_tokens。再次启动仍会重新验证。指南的 350000 Tokens 是服务声明的上限；
本项目继续使用自身较小的默认 Context/Budget，并未自动将每次请求扩为该上限。

## 根据指南处理错误

| 错误 | 处理 |
|---|---|
| 401 | 重新复制密钥，检查是否已被删除 |
| 403 / INSUFFICIENT_BALANCE | 登录服务面板查看余额，联系管理员充值或使用兑换码 |
| 403 分组/模型授权 | 检查密钥所属分组及模型权限，联系管理员开通 |
| 404 | 检查根地址和精确模型 ID，不需要手工添加 /chat/completions |
| 429 | 稍后重试或检查并发额度 |
| 基础对话通过，工具验证失败 | 服务/模型尚未证明支持 LSR 所需的工具协议，先排查兼容性 |

已有明文方式仍然可以手工设置环境变量后运行 `python -m lsr --config ...`；要自动加载本向导
保存的加密密钥，请使用 Start.cmd 或 `python -m lsr.launcher`。

