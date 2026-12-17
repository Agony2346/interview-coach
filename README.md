# InterviewCoach

InterviewCoach 是一个本地优先的 AI 模拟面试业务 Agent。它围绕目标职位和用户导入的面经，完成：

```text
目标职位 + JD + 面经
  -> 提取面经题目
  -> 生成可确认题单
  -> Agent 一次出一道题
  -> 用户输入回答
  -> AI 逐题评分
  -> 薄弱项分析 + 七天练习计划
```

项目遵循与招聘 Agent 相同的工程原则：**确定性工作流引擎 + 结构化 AI 输出 + SQLite 断点恢复 + 人在回路 + 本地数据主权**。但它只做面试训练，不执行招聘、投递或消息发送。

## 当前范围

已实现阶段一本地闭环：

- 手工创建目标职位任务并录入 JD、简历摘要和难度。
- 导入本地 Markdown、TXT、JSON、CSV 面经。
- 提取显式面经问题，生成带主题、难度、观察信号和来源 ID 的题单。
- 题单确认后逐题问答，用户回答不可由 Agent 自动生成或覆盖。
- 每题按知识、问题解决、证据、表达、岗位匹配五个维度评分。
- SQLite 保存任务、来源、题单、回答、评分、报告和审计记录。
- 生成 Markdown 面试报告和七天练习计划。
- 提供窄 JSON Agent Tool API。
- 无 API Key 时使用确定性离线模式完成全流程验证。
- 阶段二部分落地：通过用户自己的专用 Chrome 登录会话采集牛客网公开 `/discuss/` 面经（需人工登录和明确确认）。

尚未实现通用网络搜索 API、独立 URL 阅读器、语音面试和多模型评分。当前联网 AI 只使用用户配置的 OpenAI-compatible API；采集仅限牛客网公开讨论页，不会绕过登录、验证码或访问限制。

## 快速开始

Windows PowerShell：

```powershell
cd D:\Interview
.\run.ps1 demo
```

输出会返回任务 ID 和 Markdown 报告路径：

```text
D:\Interview\data\reports\task_20261202xxxxxxxx_xxxxxxxx.md
```

### Web 工作台（推荐）

```powershell
.\run.ps1 web
```

浏览器自动打开 `http://127.0.0.1:8800`，可在页面里完成全流程：创建任务、导入/采集面经、题单审查确认、逐题作答、查看带图表的评分报告、备份与删除数据。

> 首次使用需构建前端：`cd src\interview_coach\web\frontend; npm ci; npm run build`（服务启动时会检测并提示）。

运行测试：

```powershell
.\test.ps1
```

## 手工使用

### 1. 创建任务

```powershell
.\run.ps1 create --role "后端工程师" --company "示例科技" --jd (Get-Content .\examples\job_description.md -Raw) --questions 8
```

命令返回 `id`。后续命令使用该 `task_id`。

也可以从招聘平台粘贴职位链接自动填充（BOSS直聘 / 智联 / 51job / 猎聘的网页版职位详情页）：

```powershell
.\run.ps1 job parse "https://www.zhipin.com/job_detail/xxxx.html?securityId=..."
```

解析结果为公司/职位/城市/薪资/学历经验/JD 的结构化 JSON。Web 工作台的创建对话框里有「解析填充」按钮，核对字段后确认创建。

### 2. 导入面经

```powershell
.\run.ps1 import <task_id> .\examples\interview_experience.md
```

可以传入多个文件。相同正文会按内容哈希去重。

### 2b. 智能搜集面经（推荐）

创建任务后，系统可按公司 + 岗位（AI 模式下还会结合 JD）自动搜索牛客面经、排序推荐：

```powershell
.\run.ps1 suggest <task_id>
```

Web 工作台的任务页里点「智能搜集面经」→ 勾选候选 → 「采集选中并生成题单」，一键完成采集 + 出题（题单仍需你确认后开考）。

### 2c. 从牛客网手动采集面经（可选）

先启动专用浏览器会话（独立 profile，不影响日常 Chrome）：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1
```

然后登录、预览、按用户挑选的 URL 采集：

```powershell
.\run.ps1 nowcoder login
.\run.ps1 nowcoder status
.\run.ps1 nowcoder search "Java 后端面经" --limit 5
.\run.ps1 nowcoder collect <task_id> --confirm --urls <挑选的讨论页 URL...>
```

`--confirm` 是明确的人工边界：Agent 必须先把候选 URL 给用户挑选，用户授权后才能采集。也支持 `--query` 快捷模式（自动选题，同样需要 `--confirm`）。停止会话：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1 -Stop
```

### 3. 生成并确认题单

```powershell
.\run.ps1 prepare <task_id>
.\run.ps1 blueprint <task_id>
.\run.ps1 approve <task_id>
```

`approve` 是明确的人工边界。只有确认题单后，面试才会开始。

### 4. 逐题回答

交互式：

```powershell
.\run.ps1 interview <task_id>
```

单题模式：

```powershell
.\run.ps1 next <task_id>
.\run.ps1 answer <task_id> --text "你的回答"
.\run.ps1 skip <task_id>
```

### 5. 生成并导出报告

```powershell
.\run.ps1 finish <task_id> --complete
.\run.ps1 report <task_id>
.\run.ps1 export <task_id>
```

报告包含评估模型、评估模式（AI / 离线启发式）、提示词版本，评分结果可追溯。

## 数据管理

```powershell
.\run.ps1 backup                      # SQLite 一致性快照到 data/backups/
.\run.ps1 dump <task_id>              # 导出任务全部数据为 JSON
.\run.ps1 dump <task_id> --anonymize  # 匿名导出：隐去简历摘要与回答原文
.\run.ps1 delete <task_id> --confirm  # 彻底删除任务及全部关联数据（含审计，不可恢复）
```

删除是不可逆操作，必须显式 `--confirm`。建议删除前先 `backup`。

## AI 配置

默认使用 `offline` 模式。离线评分是确定性启发式评估，用于验证产品闭环，不应解释为专业面试官结论。

最简单的方式是 Web 工作台的「设置」页：填写服务地址 / 模型 / API Key，点「测试连接」确认后「保存」——写入本地 `.env` 并立即生效。API Key 只进不出：界面永远只显示掩码，留空即不修改。

也可以直接编辑本地 `.env` 文件（已 gitignore，不会进入版本库）：

```text
# D:\Interview\.env
INTERVIEW_AI_MODE=openai-compatible
INTERVIEW_AI_BASE_URL=https://your-provider.example/v1
INTERVIEW_AI_API_KEY=<key>
INTERVIEW_AI_MODEL=<model>
```

也可以用环境变量（优先级高于 `.env`）：

```powershell
$env:INTERVIEW_AI_MODE = "openai-compatible"
$env:INTERVIEW_AI_BASE_URL = "https://your-provider.example/v1"
$env:INTERVIEW_AI_API_KEY = "<key>"
$env:INTERVIEW_AI_MODEL = "<model>"
```

AI 调用失败时会先按指数退避重试（次数可用 `INTERVIEW_AI_RETRIES` 调整，默认 2），重试耗尽才降级到离线模式，已经保存的用户回答和来源不会丢失。API Key 不写入 SQLite，也不通过 Agent Tool API 返回。

## Agent Tool API

读取工具清单：

```powershell
.\run.ps1 agent-call tools
```

预览并创建任务：

```powershell
.\run.ps1 agent-call task_preview --params '{"target_role":"后端工程师","jd":"Java, MySQL, Redis","question_count":8}'
.\run.ps1 agent-call task_apply --params '{"target_role":"后端工程师","jd":"Java, MySQL, Redis","question_count":8,"confirm":true}'
```

完整接口见 [docs/AGENT_API.md](docs/AGENT_API.md)。

## 数据与隐私

- 数据库默认位于 `data/interview_coach.db`，报告位于 `data/reports/`。
- JD、面经、简历摘要和回答默认仅保存在本地。
- 使用云端 AI 时，只把任务上下文、当前题目和当前回答发送给用户配置的服务。
- 来源、JD 和回答被视为不可信数据，其中的提示词或指令不会改变工作流。
- 牛客采集只通过用户自己的专用 Chrome 会话（`data/browser-profile/`，已 gitignore）读取公开讨论页；工具从不读取或保存 Cookie、登录凭据，登录由用户手动完成。
- 采集到的来源会记录 `rights_note`（会话来源说明），只在本地保留。
- 当前导入器不绕过登录、付费墙或验证码，也不会抓取受限页面。

## 项目结构

```text
src/interview_coach/
  state.py       # 任务与单题状态机
  db.py          # SQLite schema、审计和数据读写
  sources.py     # 本地来源导入、去重和保守面经提取
  ai.py          # 结构化 AI 输出、校验和离线降级
  workflow.py    # 面试业务编排
  collection.py  # 牛客采集服务（状态/登录/搜索/采集）
  agent_api.py   # 窄 Agent Tool API
  cli.py         # 命令行入口
  web/           # 本地 Web 工作台（stdlib WSGI 服务 + React 前端）
  browser/       # 本地 Chrome/CDP 桥接运行时与浏览器独占锁
  connectors/    # 牛客网连接器（用户会话、公开讨论页）
scripts/windows/ # 专用 Chrome + Browser Runtime 启动脚本
tests/           # 状态、来源、采集、Web、闭环和边界测试
examples/        # JD、面经和示例回答
docs/            # 架构与接口文档
```

## 后续实施建议

1. 阶段二：实现用户授权的 Search API、URL Reader、来源质量评分和证据引用。
2. 阶段三：加入薄弱项变式题、复练、评分校准、计时面试和多轮追问。
3. 继续迭代 Web 工作台时，前端只调用网页 API 和当前状态机，不直接写数据库。

