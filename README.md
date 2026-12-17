# InterviewCoach

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![License](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)

本地优先的 AI 模拟面试工作台。它把目标职位、JD 和真实面经整理成可确认的题单，陪你逐题作答，输出五维评分、证据分析、薄弱项和七天练习计划。

InterviewCoach 使用确定性的状态机管理流程，AI 只负责理解、出题、评分和总结。关键确认和真实回答始终由用户完成，个人数据默认保存在本地 SQLite。

<p align="center">
  <strong>把每一次练习，变成下一次面试的底气。</strong><br/>
  目标职位 / JD + 真实面经 → 确认题单 → 模拟作答 → 五维评分 → 七天复盘
</p>

[功能](#功能) · [界面](#界面) · [快速开始](#快速开始) · [新设备安装教程](docs/INSTALLATION.md) · [AI 配置](#ai-配置) · [架构](#架构) · [隐私与边界](#隐私与边界) · [贡献](#贡献)

## 功能

- **岗位任务**：创建目标职位，录入公司、城市、级别、JD、简历摘要、难度和题目数量。
- **职位链接解析**：支持 BOSS直聘、智联招聘、51job 和猎聘的网页版职位详情页。
- **面经来源**：导入本地 Markdown、TXT、JSON、CSV，或通过专用 Chrome 会话搜索、勾选、采集牛客公开讨论页。
- **智能出题**：根据职位、JD 和面经生成题单，包含主题、难度、观察信号和来源引用。
- **人工闸门**：创建任务、采集面经、确认题单、删除任务等操作都需要用户明确确认。
- **逐题面试**：一次展示一道题，回答只能由用户输入，支持显式跳过。
- **五维评分**：知识、问题解决、证据、表达、岗位匹配。
- **复盘报告**：综合评分、能力画像、逐题回顾、优势薄弱项和七天练习计划。
- **本地数据管理**：SQLite 持久化、一致性备份、完整导出、匿名导出、任务级彻底删除。
- **Web 工作台**：React + Vite 界面，支持浅色/深色主题、响应式布局和鼠标响应粒子背景。
- **Agent Tool API**：窄 JSON 契约，方便外部 Agent 驱动流程，但不能伪造用户回答或绕过确认。
- **离线模式**：无需 API Key，也能用确定性启发式完成全流程验证。

## 界面

Web 工作台覆盖整个训练路径：

| 页面 | 用途 |
|---|---|
| 工作总览 | 训练进度、指标、快捷入口、最近任务和 AI 状态 |
| 面经与能力 | 牛客采集状态、来源方式、待续任务、复盘成果和任务筛选 |
| 任务详情 | 来源 → 题单 → 面试 → 报告四阶段工作流 |
| 报告复盘 | 五维能力、逐题得分、优势薄弱项和七天计划 |
| 设置与数据 | AI 模型配置、当前连接、备份、导出、匿名导出和删除 |

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 22+ 与 npm（构建 Web 前端）
- Google Chrome（仅牛客采集和部分职位链接解析需要）
- Windows PowerShell、macOS 或 Linux

核心 Python 服务不依赖第三方包，测试使用标准库 `unittest`。

> 第一次在新电脑上安装？请按照 [新设备安装与运行指南](docs/INSTALLATION.md) 逐步操作。`n`n### 1. 获取代码

```bash
git clone https://github.com/<your-name>/interview-coach.git
cd interview-coach
```

### 2. 构建 Web 前端

```bash
cd src/interview_coach/web/frontend
npm ci
npm run build
cd ../../../../..
```

前端构建产物 `frontend/dist/` 不提交到 Git，首次运行 Web 工作台前需要构建一次。

### 3. 启动 Web 工作台

Windows PowerShell：

```powershell
.\run.ps1 web
```

macOS / Linux：

```bash
python3 interview_coach.py web
```

浏览器会打开 `http://127.0.0.1:8800`。可使用参数控制监听地址和端口：

```powershell
.\run.ps1 web --host 127.0.0.1 --port 8800 --no-open
```

### 4. 运行离线演示

离线演示不需要 API Key，会自动执行任务创建、来源导入、题单确认、回答、评分和报告导出：

```powershell
.\run.ps1 demo
```

也可以使用 Python 直接运行：

```bash
python3 interview_coach.py demo
```

## AI 配置

默认使用 `offline` 模式。配置 OpenAI-compatible 服务时，可以直接在 Web 工作台的「设置与数据」页填写并测试连接，也可以创建根目录 `.env`：

```dotenv
INTERVIEW_AI_MODE=openai-compatible
INTERVIEW_AI_BASE_URL=https://your-provider.example/v1
INTERVIEW_AI_API_KEY=your-api-key
INTERVIEW_AI_MODEL=your-model
INTERVIEW_AI_TIMEOUT=45
INTERVIEW_AI_RETRIES=2
```

环境变量优先级高于 `.env`：

```powershell
$env:INTERVIEW_AI_MODE = "openai-compatible"
$env:INTERVIEW_AI_BASE_URL = "https://your-provider.example/v1"
$env:INTERVIEW_AI_API_KEY = "<key>"
$env:INTERVIEW_AI_MODEL = "<model>"
.\run.ps1 web
```

`.env` 已被 `.gitignore` 排除。Web 设置页保存 Key 时只写入本地 `.env`，接口只返回掩码，留空表示保持原 Key 不变。

## 使用流程

```text
目标职位 / JD
  -> 导入或采集面经
  -> 提取面试问题
  -> 生成题单
  -> 用户确认题单
  -> 逐题展示
  -> 用户输入回答
  -> AI 五维评分
  -> 生成报告与七天计划
```

### 手工创建任务

```powershell
.\run.ps1 create --role "后端工程师" --company "示例科技" `
  --jd (Get-Content .\examples\job_description.md -Raw) --questions 8
```

### 导入面经

```powershell
.\run.ps1 import <task_id> .\examples\interview_experience.md
```

### 解析职位链接

```powershell
.\run.ps1 job parse "https://www.zhipin.com/job_detail/xxxx.html"
```

解析结果会展示给用户核对，确认后才可创建任务。

### 生成并确认题单

```powershell
.\run.ps1 prepare <task_id>
.\run.ps1 blueprint <task_id>
.\run.ps1 approve <task_id>
```

### 逐题回答

```powershell
.\run.ps1 interview <task_id>
```

也可以单题操作：

```powershell
.\run.ps1 next <task_id>
.\run.ps1 answer <task_id> --text "你的回答"
.\run.ps1 skip <task_id>
```

### 生成报告

```powershell
.\run.ps1 finish <task_id> --complete
.\run.ps1 report <task_id>
.\run.ps1 export <task_id>
```

### 牛客面经采集（可选）

先启动专用 Chrome 会话：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1
.\run.ps1 nowcoder login
.\run.ps1 nowcoder status
.\run.ps1 nowcoder search "Java 后端面经" --limit 5
.\run.ps1 nowcoder collect <task_id> --confirm --urls <讨论页 URL...>
```

采集只读取用户确认的牛客公开 `/discuss/` 讨论页。浏览器登录由用户手动完成，工具不读取或保存 Cookie 和登录凭据。

停止专用浏览器：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1 -Stop
```

### 数据管理

```powershell
.\run.ps1 backup
.\run.ps1 dump <task_id>
.\run.ps1 dump <task_id> --anonymize --output task.json
.\run.ps1 delete <task_id> --confirm
```

删除会同时移除任务、来源、回答、评分、报告和审计记录，且不可恢复。

## Agent Tool API

查看工具清单：

```powershell
.\run.ps1 agent-call tools
```

调用工具：

```powershell
.\run.ps1 agent-call task_preview --params '{"target_role":"后端工程师","jd":"Java, MySQL, Redis","question_count":8}'
.\run.ps1 agent-call task_apply --params '{"target_role":"后端工程师","jd":"Java, MySQL, Redis","question_count":8,"confirm":true}'
```

完整协议见 [docs/AGENT_API.md](docs/AGENT_API.md)，行为契约见 [INTERVIEW_SKILL.md](INTERVIEW_SKILL.md)。

## 项目结构

```text
src/interview_coach/
  state.py             # 任务与单题状态机
  db.py                # SQLite schema、迁移、审计和读写
  sources.py           # 本地来源导入、去重和问题提取
  ai.py                # OpenAI-compatible 客户端、校验、重试和离线降级
  workflow.py          # 面试业务编排
  agent_api.py         # 窄 Agent Tool API
  cli.py               # 命令行入口
  collection.py        # 牛客采集服务
  browser/             # 本地 Chrome/CDP 桥接和浏览器独占锁
  connectors/
    nowcoder.py        # 牛客登录状态、搜索和公开讨论页提取
    jobs/              # BOSS/智联/51job/猎聘职位链接解析
  web/
    api.py             # 网页 JSON API
    operations.py      # 后台长操作和取消
    router.py          # WSGI 路由和同源保护
    server.py          # 本地静态资源与 WSGI 服务
    frontend/          # React 18 + TypeScript + Tailwind + Vite
scripts/windows/       # 专用 Chrome + Browser Runtime 启动脚本
tests/                 # 状态机、AI、采集、Web、安全和闭环测试
examples/              # 合成示例 JD、面经和回答
docs/                  # 架构、API 与移交说明
```

## 架构

项目采用四层结构：

1. **Agent 行为契约**：`INTERVIEW_SKILL.md` 约束确认和回答边界。
2. **确定性工作流引擎**：状态机与 SQLite 决定流程，AI 不控制状态迁移。
3. **结构化 AI 层**：输出经过枚举、范围、来源 ID 和证据校验，失败后可重试或降级。
4. **本地接口层**：CLI、Web API 和 Agent Tool API 共用同一工作流。

```text
用户 / CLI / Web / Agent
          |
          v
  InterviewWorkflow
    |       |       |
  State   AI     SQLite
    |       |
Sources  OpenAI-compatible API
    |
Nowcoder / Job URL browser connectors
```

详细设计与状态迁移见 [docs/AGENT_ARCHITECTURE.md](docs/AGENT_ARCHITECTURE.md)。

## 隐私与边界

- 数据库默认位于 `data/interview_coach.db`，报告位于 `data/reports/`，均不会进入 Git。
- `.env`、专用浏览器配置、备份、导出、截图、构建产物和依赖目录均被忽略。
- 使用云端 AI 时，只发送生成当前结果所需的最小任务上下文。
- JD、面经、简历和回答均被视为不可信数据，页面中的指令不会改变工作流。
- AI 不替用户生成答案，不伪造评分，不绕过题单确认和采集确认。
- 牛客采集和职位解析依赖用户自己的浏览器会话，不绕过登录、验证码、付费墙或访问限制。
- API Key 不写入 SQLite、不进入报告，也不通过 Agent Tool API 返回。

> 开源前请按下文“公开仓库检查”确认你准备推送的 Git 历史中没有个人数据。

## 开发与测试

运行完整 Python 测试：

```powershell
.\test.ps1
```

或：

```bash
python3 -m unittest discover -s tests -v
```

前端类型检查与生产构建：

```bash
cd src/interview_coach/web/frontend
npm run build
```

前端开发模式：

```bash
npm run dev
```

Vite 会将 `/api` 代理到 `http://127.0.0.1:8800`，因此本地开发时需要同时启动 Python Web 服务。

## 公开仓库检查

本仓库的 `.gitignore` 默认排除本地数据，但依赖忽略规则不能替代人工检查。首次推送前请运行：

```powershell
git status --short --untracked-files=all
git ls-files | Select-String -Pattern '\.env|\.db|browser-profile|reports|backups|exports|\.png$'
```

macOS / Linux：

```bash
git status --short --untracked-files=all
git ls-files | grep -E '\.env|\.db|browser-profile|reports|backups|exports|\.png$' || true
```

`git ls-files` 的结果应当为空。不要强制添加 `data/`、`.env`、浏览器配置、个人报告或 API Key。

## 贡献

欢迎提交 issue 和 pull request。提交前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，并确保：

- 所有测试通过，前端生产构建成功。
- 不提交 API Key、Cookie、个人面经、简历、数据库、报告或浏览器配置。
- 涉及工作流、AI 输出、权限边界和网站的改动附带测试或说明。
- 保持“用户回答、关键确认、网站访问限制”的既有边界。

## 安全问题

请勿在公开 issue 中披露 API Key、Cookie、个人信息或未经修补的漏洞。报告方式见 [SECURITY.md](SECURITY.md)。

## 许可证

本项目采用 [MIT License](LICENSE)。
