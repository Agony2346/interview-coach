# 新设备安装与运行指南

这份文档面向第一次在新电脑上运行 InterviewCoach 的用户。按步骤操作即可完成源码下载、前端构建、本地启动和首次验收。

## 1. 你需要准备什么

### 必需

- **Git**：下载仓库源码。
- **Python 3.10 或更高版本**：运行核心工作流、CLI 和 Web API。
- **Node.js 22 或更高版本**：构建 React 前端。

### 可选

- **Google Chrome**：使用职位链接解析、牛客面经搜索与采集时需要。
- **OpenAI-compatible API**：想要真实 AI 出题和评分时配置；不配置也可以使用离线启发式模式。
- **GitHub CLI（`gh`）**：可选，用于更方便地克隆或管理仓库。

先检查版本：

```powershell
git --version
python --version
node --version
npm --version
```

macOS / Linux 上若使用 `python3`，检查：

```bash
git --version
python3 --version
node --version
npm --version
```

节点版本要求为 22+。若 `node --version` 显示低于 `v22`，请先升级 Node.js。

## 2. 下载代码

### 方式 A：Git clone（推荐）

```powershell
git clone https://github.com/Agony2346/interview-coach.git
cd interview-coach
```

如果使用 SSH：

```powershell
git clone git@github.com:Agony2346/interview-coach.git
cd interview-coach
```

### 方式 B：下载 ZIP

1. 打开 <https://github.com/Agony2346/interview-coach>
2. 点击 **Code → Download ZIP**
3. 解压到一个没有中文路径的目录，例如：
   ```text
   D:\Projects\interview-coach
   ```
4. 在终端中进入该目录。

注意：ZIP 方式没有 Git 历史，不能直接接收后续 `git pull` 更新。

## 3. 首次构建 Web 前端

前端源码在 `src/interview_coach/web/frontend`，依赖和构建产物不会提交到 GitHub，因此新设备必须执行一次构建。

Windows PowerShell：

```powershell
cd .\src\interview_coach\web\frontend
npm ci
npm run build
cd ..\..\..\..
```

macOS / Linux：

```bash
cd src/interview_coach/web/frontend
npm ci
npm run build
cd ../../../..
```

看到类似输出说明构建成功：

```text
✓ built in ...
```

构建完成后会生成：

```text
src/interview_coach/web/frontend/dist/
```

这个目录已经被 `.gitignore` 排除，不要提交到仓库。

> 如果项目根目录下已经有 `node_modules` 和 `dist`，通常只需重新跑一次 `npm run build`，不需要再次 `npm ci`。

## 4. 首次启动 Web 工作台

### Windows PowerShell

在项目根目录执行：

```powershell
.\run.ps1 web
```

如果 PowerShell 提示禁止运行脚本，可临时使用：

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1 web
```

### macOS / Linux

```bash
python3 interview_coach.py web
```

启动成功后会看到：

```text
[InterviewCoach] Web workbench: http://127.0.0.1:8800  (Ctrl+C to stop)
```

浏览器通常会自动打开。没有自动打开时，手动访问：

```text
http://127.0.0.1:8800/
```

### 不自动打开浏览器

```powershell
.\run.ps1 web --no-open
```

macOS / Linux：

```bash
python3 interview_coach.py web --no-open
```

### 换端口

如果 8800 被占用：

```powershell
.\run.ps1 web --port 8801
```

然后访问 `http://127.0.0.1:8801/`。

## 5. 首次验收：运行离线演示

无需 API Key，先用离线模式确认整条工作流正常。

Windows：

```powershell
.\run.ps1 demo
```

macOS / Linux：

```bash
python3 interview_coach.py demo
```

命令会创建任务、导入示例面经、生成并确认题单、写入回答、完成评分并导出报告。成功时会输出任务 ID 和报告路径，例如：

```text
data/reports/task_20261218xxxxxxxx_xxxxxxxx.md
```

如果 demo 成功，说明 Python 状态机、SQLite 和离线 AI 降级已经正常工作。

## 6. 启动后在界面里走一遍

1. 打开 `http://127.0.0.1:8800/`。
2. 查看“工作总览”和“面经与能力”页面。
3. 点击“新建训练任务”：
   - 填写目标职位；
   - 填写 JD；
   - 选择难度和题目数量；
   - 核对预览后确认创建。
4. 在任务详情页导入一段面经文本，或使用“智能搜集面经”。
5. 确认生成的题单后开始面试。
6. 手动输入回答并提交评分。
7. 所有题目回答或跳过后生成报告。
8. 进入“设置与数据”页确认当前 AI 模式。

## 7. 配置真实 AI（可选）

默认模式为 `offline`。不配置时，系统使用确定性离线启发式评分，适合验证流程。

### 方式 A：在 Web 页面配置

1. 打开“设置与数据”。
2. 在“AI 训练引擎”选择 `OpenAI-compatible`。
3. 填写服务地址、模型名和 API Key。
4. 点击“测试连接”。
5. 测试通过后点击“保存 AI 配置”。

配置会写入项目根目录的 `.env`，该文件已被 `.gitignore` 排除。

### 方式 B：手工创建 `.env`

复制示例文件：

Windows：

```powershell
Copy-Item .env.example .env
```

macOS / Linux：

```bash
cp .env.example .env
```

编辑 `.env`：

```dotenv
INTERVIEW_AI_MODE=openai-compatible
INTERVIEW_AI_BASE_URL=https://your-provider.example/v1
INTERVIEW_AI_API_KEY=your-api-key
INTERVIEW_AI_MODEL=your-model
INTERVIEW_AI_TIMEOUT=45
INTERVIEW_AI_RETRIES=2
```

保存后重新启动 Web 服务。环境变量优先级高于 `.env`。

> 永远不要把 `.env`、真实 API Key 或带凭据的请求日志提交到 Git。

## 8. 运行测试

Windows：

```powershell
.\test.ps1
```

macOS / Linux：

```bash
python3 -m unittest discover -s tests -v
```

预期结果：

```text
Ran 123 tests
OK
```

测试数量会随开发增加，关键是最终显示 `OK`。

## 9. 可选：启用职位链接解析与牛客采集

职位链接解析和牛客面经采集使用本地 Chrome + Browser Runtime，默认不会随 Web 服务启动。

### Windows

先确认环境：

- Node.js 22+
- Google Chrome

在项目根目录启动专用浏览器会话：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1
```

它会启动：

- 独立 Chrome profile：`data/browser-profile/`
- Chrome CDP 端口：`9222`
- 本地 Browser Runtime：`3457`

然后可以查看状态：

```powershell
.\run.ps1 nowcoder status
```

手动登录牛客：

```powershell
.\run.ps1 nowcoder login
```

在打开的专用 Chrome 窗口中手动完成登录。不要输入到脚本或配置文件中。

搜索公开讨论页：

```powershell
.\run.ps1 nowcoder search "Java 后端面经" --limit 5
```

确认候选 URL 后采集：

```powershell
.\run.ps1 nowcoder collect <task_id> --confirm --urls <URL1> <URL2>
```

停止浏览器会话：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1 -Stop
```

### macOS / Linux

当前仓库自带的是 Windows 启动脚本。非 Windows 用户可以：

- 手动用 Chrome 的 `--remote-debugging-port=9222` 启动专用 profile；
- 单独启动 `node src/interview_coach/browser/runtime.mjs`；
- 让 Browser Runtime 监听 `3457`；
- 再运行：
  ```bash
  python3 interview_coach.py nowcoder status
  ```

如果不需要牛客和职位解析，可以不启动这一部分，其他功能不受影响。

## 10. 停止服务

Web 服务在前台运行时，按 `Ctrl+C` 即可停止。

如果服务在后台启动：

Windows：

```powershell
Get-NetTCPConnection -LocalPort 8800 -State Listen -ErrorAction SilentlyContinue
```

找到监听进程后停止：

```powershell
Stop-Process -Id <PID>
```

macOS / Linux：

```bash
lsof -i :8800
kill <PID>
```

## 11. 更新到最新代码

### Git clone 用户

先停止服务，然后执行：

```powershell
cd D:\Projects\interview-coach
git pull
```

如果 `package-lock.json` 或依赖发生变化：

```powershell
cd .\src\interview_coach\web\frontend
npm ci
npm run build
cd ..\..\..\..
```

如果你的本地 `.env` 是受版本控制之外的未跟踪文件，`git pull` 通常不会覆盖它。

## 12. 数据在哪里

默认位置：

```text
data/interview_coach.db      # SQLite 数据库
data/reports/                # Markdown / JSON 报告
data/backups/                # 数据库备份
data/exports/                # 导出文件
data/browser-profile/        # 专用浏览器配置
```

这些内容都被 `.gitignore` 排除，只保存在你的设备上。

如果要把旧设备的数据迁移到新设备，推荐流程：

1. 在旧设备运行：
   ```powershell
   .\run.ps1 backup
   ```
2. 将备份文件复制到新设备的 `data/backups/`。
3. 停止新设备上的服务。
4. 用备份文件替换或恢复 `data/interview_coach.db`。
5. 再启动 Web 服务检查任务和报告。

注意：默认备份文件名带时间戳，避免覆盖已有文件。

## 13. 常见问题

### 1. 启动 Web 时提示找不到 `dist/index.html`

原因：前端还未构建，或没有在 `frontend` 目录执行构建。

解决：

```powershell
cd .\src\interview_coach\web\frontend
npm ci
npm run build
cd ..\..\..\..
.\run.ps1 web
```

### 2. 提示 Python 不是内部或外部命令

检查：

```powershell
python --version
python3 --version
py --version
```

安装 Python 后重新打开终端，确保勾选 `Add Python to PATH`。Windows 也可以使用 `py interview_coach.py ...`。

### 3. 提示 Node.js 版本太低

```powershell
node --version
```

需要 `v22.x` 或更高。升级后重新执行：

```powershell
npm ci
npm run build
```

### 4. 8800 端口被占用

```powershell
.\run.ps1 web --port 8801
```

### 5. PowerShell 禁止运行 `run.ps1`

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1 web
```

或改用：

```powershell
python interview_coach.py web
```

### 6. 页面能打开，但 AI 功能总是离线

检查“设置与数据”页的当前状态，确认：

- `INTERVIEW_AI_MODE=openai-compatible`
- `BASE_URL` 没有拼写错误
- 模型名正确
- API Key 有效且账户有额度

再点击“测试连接”。网络失败时，系统会回退到离线模式，已有回答和来源不会丢失。

### 7. 牛客页面提示未登录

先运行：

```powershell
.\scripts\windows\start_nowcoder_browser.ps1
.\run.ps1 nowcoder login
```

在专用 Chrome 窗口中手动登录，再刷新状态。不要使用普通浏览器登录结果替代专用 profile。

### 8. 职位链接解析失败

确认：

- URL 是 BOSS直聘、智联招聘、51job 或猎聘的网页版职位详情页；
- 页面不是移动端分享短链或微信跳转链；
- 遇到登录墙、验证码或限频时，先停止重试并稍后再试；
- 专用浏览器 Runtime 已启动。

### 9. 想完全清空本地数据

停止服务后删除：

```text
data/
```

然后重新启动。删除前建议先运行 `.\run.ps1 backup`。不要删除源码中的 `data/.gitkeep`；重新创建 `data` 目录即可。

## 14. 安装完成检查清单

- [ ] `python --version` / `python3 --version` 显示 3.10+
- [ ] `node --version` 显示 22+
- [ ] `npm run build` 成功
- [ ] `.\run.ps1 web` 或 `python3 interview_coach.py web` 成功
- [ ] 浏览器能打开 `http://127.0.0.1:8800/`
- [ ] `.\run.ps1 demo` 或 `python3 interview_coach.py demo` 成功生成报告
- [ ] 没有把 `.env`、数据库、报告或浏览器配置加入 Git

完成以上项目后，新设备就可以正常使用 InterviewCoach。
