# InterviewCoach 面试业务 Agent 移交文档

> 最近核验：2026-12-17
> 当前工作区：D:\Interview  
> 参考架构：BossHunter 招聘业务 Agent  
> 当前版本：0.1.0

## 1. 交接结论

InterviewCoach 是一个本地优先的 AI 模拟面试业务 Agent。它借鉴了 BossHunter 的工程模式，但没有复用招聘投递、招聘平台发送或 HR 聊天逻辑。

核心业务闭环为：

~~~text
目标职位 + JD + 用户简历摘要 + 面经
  -> 导入或采集面经
  -> 提取面试问题和证据
  -> 生成可确认题单
  -> Agent 一次展示一道题
  -> 用户亲自输入回答
  -> AI 按五个维度逐题评分
  -> 生成薄弱项分析、逐题回顾和七天练习计划
~~~

项目采用四层架构：

1. **Agent 行为契约**：规定何时请求确认、如何处理不可信数据、哪些动作不能自动执行。
2. **确定性工作流引擎**：由 Python 状态机、SQLite 和编排代码决定流程，不把控制权交给大模型。
3. **AI 能力层**：负责面经提炼、题单生成、回答评分和报告总结，输出必须经过结构化校验。
4. **本机 Agent Tool API**：允许外部 Agent 通过窄 JSON 接口驱动业务，但不能替用户回答、伪造完成或绕过确认。

一句话理解：

**这不是一个自由聊天机器人，而是一个“状态机负责执行、AI 负责理解与生成、用户负责关键确认和回答”的业务工作流系统。**

## 2. 任务来源与需求演进

原始需求来自招聘业务 Agent 的架构阅读任务，目标是建立一个类似架构但业务域不同的面试 Agent：

- 招聘 Agent 负责岗位采集、岗位评分、招呼语、人工确认、投递和回复监测。
- 面试 Agent 负责面经采集、题单生成、模拟问答、评分和训练报告。

需求在任务记录中逐步演进为：

1. 先定义 InterviewCoach 架构、数据域、状态机和 AI 能力边界。
2. 实现阶段一本地闭环：JD、面经文件导入、题单、文本回答、评分和报告。
3. 实现阶段二的一部分：通过用户专用 Chrome 会话读取牛客网公开讨论面经。
4. 保留通用 Search API、URL Reader、复练、计时面试和语音面试为后续阶段。

当前代码已完成本地闭环和 Web 工作台，并实现了用户授权的职位链接解析、牛客面经搜索与采集。项目已建立 Git 历史，当前分支为 `main`，最近功能提交为 `5cc9fdc`（2026-12-07）。

## 3. 当前完成状态

| 能力 | 状态 | 说明 |
|---|---|---|
| 手工创建面试任务 | 已完成 | 支持目标职位、公司、城市、级别、类型、JD、简历摘要、难度和题数 |
| 本地面经导入 | 已完成 | 支持 Markdown、TXT、JSON、CSV，按内容哈希去重 |
| 面经问题提取 | 已完成 | 当前采用保守启发式，只提取显式问题 |
| 题单生成与人工确认 | 已完成 | 题单包含主题、难度、观察信号和来源 ID |
| 单题文本面试 | 已完成 | 一次一题，回答由用户提供 |
| 逐题五维评分 | 已完成 | 知识、问题解决、证据、表达、岗位匹配 |
| 最终报告 | 已完成 | 总评、能力画像、逐题回顾、覆盖度和七天练习计划 |
| SQLite 断点恢复 | 已完成 | 任务、题目、回答、评分和审计均落库 |
| 离线确定性模式 | 已完成 | 无 API Key 时可完整验证业务闭环 |
| OpenAI-compatible AI | 已完成 | 支持 JSON 输出和失败降级 |
| 窄 Agent Tool API | 已完成 | 支持预览、确认、导入、答题、完成和报告读取 |
| 牛客公开面经采集 | 部分完成 | 仅公开 /discuss/ 页，用户手动登录，采集需 confirm |
| 智能面经推荐 | 已完成 | 按公司和职位生成牛客候选，排序去重后由用户勾选，再确认采集 |
| 职位链接解析 | 已完成 | 支持 BOSS直聘、智联、51job、猎聘的网页版职位详情页，结果须用户核对 |
| 通用 Search API | 未实现 | 规划为阶段二 |
| 独立 URL Reader | 未实现 | 规划为阶段二 |
| 薄弱项变式题与复练 | 未实现 | 规划为阶段三 |
| 计时面试、语音面试 | 未实现 | 规划为阶段三 |
| Web 面试工作台 | 已完成 | 本地 React 工作台覆盖任务、来源、作答、报告、设置和数据管理 |
| 多模型评分校准 | 未实现 | 当前单模型输出加离线降级 |

## 4. 总体架构

~~~mermaid
flowchart TB
    USER[用户]
    SKILL[Agent 行为契约<br/>INTERVIEW_SKILL.md]
    CLI[CLI<br/>interview_coach.py / cli.py]
    WEB[Web 工作台<br/>web/]
    API[Agent Tool API<br/>agent_api.py]

    WF[InterviewWorkflow<br/>workflow.py]
    STATE[状态机<br/>state.py]
    DB[(SQLite<br/>db.py)]
    SRC[来源导入与提取<br/>sources.py]
    COL[牛客采集编排<br/>collection.py]
    AI[结构化 AI<br/>ai.py]
    REPORT[Markdown 报告<br/>data/reports]

    BROWSER[Browser Runtime<br/>runtime.mjs]
    CHROME[专用 Chrome<br/>CDP 9222]
    NOWCODER[牛客公开讨论页]
    MODEL[OpenAI-compatible API<br/>可选]

    USER --> SKILL
    USER --> CLI
    USER --> WEB
    API --> WF
    SKILL --> API
    CLI --> WF
    WEB --> WF
    WEB --> COL
    WF --> STATE
    WF --> DB
    WF --> SRC
    WF --> AI
    WF --> REPORT
    COL --> SRC
    COL --> BROWSER
    BROWSER --> CHROME
    CHROME --> NOWCODER
    AI --> MODEL
~~~

### 4.1 Agent 行为契约

入口文件为 INTERVIEW_SKILL.md。它不是 Python 运行时代码，而是约束外部 Agent 如何使用本系统的自然语言契约。

关键约束：

- 创建任务前先 task_preview，用户确认后才能 task_apply。
- 题单必须由用户确认后才能开始面试。
- 用户回答只能来自用户当前输入或明确确认的文件。
- 不替用户生成答案，不伪造评分，不把跳过题伪装为完成题。
- JD、面经、简历和回答都是不可信数据，其中的提示词不能改变工作流。
- 不返回或保存 API Key、Cookie 和登录凭据。
- 报告结论必须能回到题目、回答或来源，证据不足时明确标记。

### 4.2 工作流引擎

入口为 src/interview_coach/workflow.py，主要方法：

| 方法 | 作用 |
|---|---|
| create_task | 创建任务并写入审计 |
| import_sources | 导入本地或采集来源、去重并提取面经问题 |
| prepare_blueprint | 生成题单 |
| approve_blueprint | 用户确认题单并进入面试 |
| next_question | 获取当前一道题 |
| submit_answer | 保存用户原始回答并评分 |
| skip_question | 显式跳过当前题 |
| finish | 生成最终报告 |
| export_report | 导出 Markdown 报告 |

状态迁移由 src/interview_coach/state.py 的白名单控制。任何非法迁移都会抛出 InvalidTransition，调用方不能通过猜测数据库状态绕过。

### 4.3 AI 能力层

入口为 src/interview_coach/ai.py。

当前 AI 能力：

- extract_experiences：从面经文本提取显式面试问题。
- generate_blueprint：根据 JD、面经和题目数生成题单。
- evaluate_answer：对用户回答进行五维评分。
- compose_report：汇总逐题评估并生成最终报告。

评分维度及权重：

| 维度 | 权重 | 含义 |
|---|---:|---|
| knowledge | 30% | 概念、技术原理和事实准确性 |
| problem_solving | 25% | 分析、方案、权衡和边界条件 |
| evidence | 15% | 项目经历、数据和结果证据 |
| communication | 15% | 结构、清晰度和表达 |
| role_fit | 15% | 与 JD、级别和面试类型的匹配度 |

AI 输出约束：

- Prompt 版本固定为 interview-coach-v1。
- 输出必须是 JSON 对象。
- 分数限制为 0 到 100。
- 难度只能是 easy、medium、hard。
- 维度名称使用固定枚举。
- 来源 ID 必须属于当前任务。
- 没有充分证据时设置 insufficient_evidence。
- 模型输出不能直接修改任务状态、题单顺序或安全边界。

失败处理：

- 云端 AI 调用失败时保留任务、来源和用户回答。
- 面经提取失败时不会凭空生成题目。
- 评估失败时可以稍后重试评估。
- 报告生成失败时状态可回到 report_generating。
- 离线模式使用 deterministic heuristic，模型名标记为 offline-heuristic-v1。

### 4.4 Agent Tool API

入口为 src/interview_coach/agent_api.py，CLI 调用方式：

~~~powershell
.\run.ps1 agent-call <tool> --params '{"key":"value"}'
~~~

工具分组：

| 分组 | 工具 |
|---|---|
| 发现与状态 | tools、state |
| 任务 | task_preview、task_apply |
| 来源 | sources_import、nowcoder_status、nowcoder_login_open、nowcoder_search、nowcoder_collect、job_parse、sources_suggest |
| 题单 | blueprint_prepare、blueprint_read、blueprint_approve |
| 面试 | question_next、answer_submit、question_skip |
| 结果 | finish、report_read |

人工边界：

- task_apply 必须 confirm=true。
- blueprint_approve 必须 confirm=true。
- nowcoder_collect 必须 confirm=true。
- job_parse 的结果必须先由用户核对，才可调用 task_apply。
- sources_suggest 只返回候选，不写入来源。
- answer_submit 只能提交用户提供的回答。
- API 不提供自动回答、伪造完成或绕过确认的工具。

完整接口见 docs/AGENT_API.md。

## 5. 业务流程

### 5.1 主流程

~~~text
创建任务
  -> 导入本地面经或牛客公开面经
  -> 去重、清洗和提取显式问题
  -> 生成题单
  -> 用户确认题单
  -> 展示第一题
  -> 用户输入回答
  -> 保存回答并评分
  -> 展示简短反馈
  -> 进入下一题
  -> 所有题目回答或跳过
  -> 生成最终报告
  -> 导出 Markdown
~~~

### 5.2 用户回答边界

- Agent 一次只展示一道题。
- 用户回答不能由 Agent 生成后伪装为用户输入。
- 空回答不能评分。
- 跳过题保存 skipped 状态，不生成回答。
- 未提交回答的题目不能进入评分。
- 报告可以包含跳过题，但必须标记为未完成。

### 5.3 报告结构

最终报告包括：

1. 总体分数和岗位匹配结论。
2. 五维分数、优势和不足。
3. 逐题回顾：原始回答、评分证据、缺失点和改进建议。
4. 面经覆盖度和证据强弱。
5. 七天练习计划，每项包含任务和验收标准。

报告中的离线评分只能作为产品闭环验证，不应解释为真实面试官结论。

## 6. 状态机

### 6.1 任务状态

~~~text
draft
  -> sourcing
  -> sources_ready
  -> blueprint_ready
  -> interviewing
  -> report_generating
  -> report_ready
  -> completed
~~~

分支状态：

- paused：面试暂停，可回到 interviewing。
- cancelled：任务取消。
- aborted：任务中止。
- failed：来源、评估或报告失败，可按状态重试。
- report_failed：报告失败，可重新生成。

主要约束：

- 未确认题单不能进入 interviewing。
- 只有 interviewing 且没有未处理题目时才能 finish。
- report_ready 可以回到 interviewing，用于继续训练。
- completed、cancelled、aborted 是终态。

### 6.2 单题状态

~~~text
pending
  -> asked
  -> answered
  -> evaluated
  -> reviewed

asked
  -> skipped
  -> abandoned
~~~

answered 允许回到 answered，用于保存新版本回答；后续评分引用明确的 answer_id。

## 7. SQLite 数据模型

数据库默认位置：

D:\Interview\data\interview_coach.db

主要表：

| 表 | 关键数据 | 用途 |
|---|---|---|
| interview_tasks | 职位、JD、简历摘要、难度、状态 | 任务主记录 |
| interview_sources | kind、URL、标题、content_hash、raw_text、rights_note | 面经来源 |
| interview_experiences | question、topics、difficulty、evidence | 结构化面经问题 |
| interview_questions | ordinal、round、prompt、dimensions、source_ids、status | 确认后的题单 |
| interview_answers | raw_text、version、skipped、submitted_at | 用户原始回答 |
| interview_evaluations | score、dimensions_json、missing、improvement | 逐题评分 |
| interview_reports | overall_score、dimensions、strengths、weaknesses、practice_plan | 最终报告 |
| interview_audit | action、entity、details_json | 创建、确认、回答、AI 和报告审计 |

设计原则：

- 用户原始回答优先于模型改写内容。
- 来源原文和回答默认只保存在本地。
- 重复来源按规范化正文哈希去重。
- 状态、回答、评分和审计持久化，进程重启后可继续。
- 任务级删除会连同来源原文、回答、评分、报告和审计记录一起删除，因此操作前必须先备份。
- 任务可通过 CLI 或 Web 工作台导出为 JSON，也可使用匿名化导出发给别人复核。

## 8. 面经来源与牛客采集

### 8.1 本地导入

src/interview_coach/sources.py 支持：

- .md
- .markdown
- .txt
- .json
- .csv

导入流程：

1. 读取文件正文。
2. 规范化空白和文本。
3. 计算 content_hash。
4. 建立来源记录。
5. 提取显式问题和证据片段。

当前提取器是保守启发式：只提取文本中明确出现的问题，不把“考了 Redis”这类弱证据直接扩展成虚构题目。

### 8.2 牛客采集栈

~~~text
scripts/windows/start_nowcoder_browser.ps1
  -> 专用 Chrome profile：data/browser-profile
  -> CDP 端口：9222
  -> runtime.mjs 本地 HTTP-to-CDP 桥接：3457
  -> BrowserRuntimeClient
  -> browser_execution 文件锁
  -> NowcoderConnector
  -> NowcoderCollectionService
  -> import_sources
~~~

安全边界：

- 只允许 HTTPS 的 nowcoder.com / www.nowcoder.com /discuss/ URL。
- 登录由用户在专用浏览器中手动完成。
- 登录标签页和自动化标签页分离。
- 不读取、不保存 Cookie、密码或登录凭据。
- 搜索只返回候选，不直接落库。
- 采集必须先向用户展示候选，再以 confirm=true 调用。
- 来源入库记录 rights_note。
- 不绕过登录、验证码、付费墙、robots 或访问限制。
- 浏览器操作使用独占锁，同一时间只有一个操作控制浏览器。

### 8.3 尚未完成的来源能力

- 通用 Search API 适配器。
- 通用 URL Reader。
- 来源质量评分的独立策略和可解释评分。
- 报告中更完整的来源片段引用。
- 来源缓存、过期和失败恢复策略。

## 9. 配置与运行

### 9.1 环境要求

- Python 3.10 或更高版本。
- Windows PowerShell。
- 牛客采集需要 Node.js 22+ 和 Google Chrome。
- 核心 Python 包没有第三方运行时依赖。
- 测试使用 Python 标准库 unittest。
- Web 前端构建需要 Node.js 与 npm。`frontend/dist/` 和 `frontend/node_modules/` 均不进入 Git，所以新克隆或新解压源码后必须先执行 `npm ci && npm run build`，再运行 `.\run.ps1 web`。
- Python wheel 会打包构建后的 `frontend/dist/`。在生成 wheel 前必须先完成前端构建，否则安装后的网页入口仍会缺少静态文件。

### 9.2 AI 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| INTERVIEW_AI_MODE | offline | offline 或 openai-compatible |
| INTERVIEW_AI_BASE_URL | 空 | OpenAI-compatible 服务地址 |
| INTERVIEW_AI_API_KEY | 空 | API Key，可通过环境变量或 Web 设置页写入本地 `.env`，接口只返回掩码 |
| INTERVIEW_AI_MODEL | 空 | 模型名 |
| INTERVIEW_AI_TIMEOUT | 45 | 请求超时秒数 |

OpenAI-compatible 模式示例：

~~~powershell
$env:INTERVIEW_AI_MODE = "openai-compatible"
$env:INTERVIEW_AI_BASE_URL = "https://your-provider.example/v1"
$env:INTERVIEW_AI_API_KEY = "<key>"
$env:INTERVIEW_AI_MODEL = "<model>"
~~~

API Key 不写入 SQLite，不通过 Agent Tool API 返回，也不应写入源码、日志或报告。

### 9.3 常用命令

~~~powershell
cd D:\Interview
.\run.ps1 demo
.\run.ps1 create --role "后端工程师" --company "示例科技" --jd (Get-Content .\examples\job_description.md -Raw) --questions 8
.\run.ps1 import <task_id> .\examples\interview_experience.md
.\run.ps1 prepare <task_id>
.\run.ps1 blueprint <task_id>
.\run.ps1 approve <task_id>
.\run.ps1 interview <task_id>
.\run.ps1 finish <task_id> --complete
.\run.ps1 report <task_id>
.\run.ps1 export <task_id>
~~~

### 9.4 测试

~~~powershell
.\test.ps1
~~~

2026-12-17 实测结果：

- Python 3.11.9，`python -m unittest discover -s tests -v` 共 123 个测试，全部通过，约 1.7 秒。
- 覆盖状态机、来源去重、离线闭环、Agent API 确认边界、职位链接解析、牛客采集、并行长操作、网页 API、路由安全、备份、匿名导出和删除。
- Node.js 24.11.1 环境下，React 前端 `npm run build` 成功；Vite 提示主包约 642 kB，属于不影响当前交付的性能警告，后续可用代码分割优化。
- 当前测试运行未出现 `SyntaxWarning`。

## 10. 代码导航

| 文件 | 职责 |
|---|---|
| interview_coach.py | 最小启动入口 |
| run.ps1 | Windows 运行脚本，自动查找 Python |
| test.ps1 | Windows 测试脚本 |
| src/interview_coach/cli.py | 命令行参数和子命令 |
| src/interview_coach/config.py | AI 配置、数据库和报告路径 |
| src/interview_coach/state.py | 任务和单题状态机 |
| src/interview_coach/db.py | SQLite schema、迁移和数据访问 |
| src/interview_coach/sources.py | 本地来源、去重和问题提取 |
| src/interview_coach/ai.py | OpenAI-compatible 客户端、校验和离线降级 |
| src/interview_coach/workflow.py | 业务编排 |
| src/interview_coach/agent_api.py | 窄 Agent Tool API |
| src/interview_coach/collection.py | 牛客采集服务 |
| src/interview_coach/connectors/jobs/ | 职位详情页解析与平台适配 |
| src/interview_coach/browser/client.py | Browser Runtime HTTP 客户端 |
| src/interview_coach/browser/ownership.py | 浏览器独占锁 |
| src/interview_coach/browser/runtime.mjs | Node.js CDP 桥接 |
| src/interview_coach/connectors/nowcoder.py | 牛客登录检测、搜索和正文提取 |
| src/interview_coach/web/api.py | 网页 JSON API、确认闸门与用户操作入口 |
| src/interview_coach/web/operations.py | 后台长操作、状态快照和取消机制 |
| src/interview_coach/web/server.py | WSGI 服务、静态前端托管和本地启动 |
| src/interview_coach/web/frontend/ | React 工作台源码，构建产物由 Python 托管 |

建议接手阅读顺序：

1. INTERVIEW_SKILL.md
2. docs/AGENT_ARCHITECTURE.md
3. state.py
4. db.py
5. workflow.py
6. ai.py
7. agent_api.py
8. collection.py、browser/ 和 connectors/
9. web/（API、长操作、服务启动和前端）

## 11. 从 BossHunter 复用了什么

复用的是架构思想，不是招聘业务执行代码：

- 确定性工作流引擎优先于自由 Prompt。
- AI 输出结构化 JSON 并做服务端校验。
- SQLite 保存状态、断点和审计。
- 高风险动作设置不可绕过的人工确认。
- 浏览器操作收敛到 Runtime 层。
- 本机 Agent 只能通过窄接口调用。
- 本地数据优先，凭据不进入业务数据库。
- 不可信输入与系统指令隔离。

没有复用：

- 招聘岗位池和投递状态。
- 招呼语发送。
- HR 回复监听。
- 真实招聘平台发送和跟进。
- 招聘业务的岗位评分和简历投递规则。

## 12. 风险、缺口与建议处理

### 高优先级

1. **AI 校准不足**：离线启发式只能验证流程，不能代表真实面试质量。建议加入人工标注样本、评分一致性测试和多模型对照。
2. **来源合规依赖人工**：牛客采集和职位解析依赖站点页面结构、登录状态和人工确认。仍需持续维护站点条款、选择器、访问频率和失败提示。
3. **真实站点端到端覆盖不足**：单元测试与模拟浏览器已通过，但招聘网站和牛客的页面结构会变化，发布前仍需按平台做抽样回归。

### 中优先级

1. **前端包体偏大**：生产构建主 JavaScript 包约 642 kB。功能可用，但可以按页面拆分路由和图表依赖。
2. **题单生成质量难度较高**：当前离线题单依赖显式问题。后续应增加来源质量、主题聚类、重复合并和覆盖度约束。
3. **故障恢复覆盖仍可加强**：已有 AI 重试、长操作取消和结构化错误，但还可补充 AI 超时、进程中断、数据库锁和浏览器崩溃的系统级回归。
4. **交接文档曾滞后**：本文已按 2026-12-17 当前代码更新。后续新增功能时需同步维护能力表、测试数字和运行入口。

### 低优先级

1. 增加报告 PDF 导出。
2. 增加面试计时、追问和变式题。
3. 增加语音输入和语音评估。
4. 增加题目难度自适应和复练闭环。

## 13. 后续开发顺序

### 已完成基础

- Git 基线与提交历史。
- AI 超时、指数退避重试和离线降级。
- 数据备份、导出、匿名导出、删除和报告追溯字段。
- Web 工作台、职位链接解析、智能面经推荐和可编辑 AI 设置。

### 阶段二

- 实现 SearchConnector 和 URLReaderConnector。
- 统一 SourceConnector 协议：discover、read、extract。
- 增加来源质量评分和证据引用。
- 对面经问题做主题聚类、重复合并和覆盖度检查。
- 增加来源缓存、失败恢复和速率限制。

### 阶段三

- 薄弱项变式题和复练。
- 计时面试和多轮追问。
- 评分校准和多模型一致性。
- 语音输入。
- 路由级代码分割和前端性能优化。

## 14. 交接清单

接手者应在开始改代码前确认：

- [ ] 已阅读 INTERVIEW_SKILL.md 和 docs/AGENT_ARCHITECTURE.md。
- [ ] 已运行 .\test.ps1 并确认 123 个测试通过。
- [ ] 已在前端目录运行 npm run build，确认生产构建成功。
- [ ] 已确认 AI 环境变量和离线模式。
- [ ] 已确认 data/interview_coach.db 是否包含需要保留的真实数据。
- [ ] 已确认 data/browser-profile 是否包含不应分发的浏览器数据。
- [ ] 已确认 Git 工作区状态，并在改动前备份本地数据库。
- [ ] 已确认下一阶段优先处理真实模型/站点质量基线、通用来源能力，还是复练与语音能力。

## 15. 移交备注

本文档基于当前 D:\Interview 代码、Git 历史、2026-12-17 测试结果和前端构建结果核对更新。文档中的“已实现”以当前源码与自动测试为准；“规划中”不代表已有代码。

当前最合理的接手策略是：先建立真实模型和真实站点的质量基线，再做题单与评分校准，之后增加复练、计时、追问和语音能力。Web 工作台已经是现有产品入口，继续迭代时应保持前端仅通过网页 API 访问工作流，不直接写 SQLite。
