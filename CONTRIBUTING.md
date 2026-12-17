# Contributing to InterviewCoach

感谢你愿意改进 InterviewCoach。欢迎提交 bug report、文档修正、测试和功能 PR。

## 开始之前

1. 先搜索现有 issue，避免重复。
2. 较大的行为变化请先开 issue 说明目标、用户场景和边界。
3. 安全漏洞不要公开提交 issue，请遵循 [SECURITY.md](SECURITY.md)。

## 本地开发

```bash
python3 -m unittest discover -s tests -v

cd src/interview_coach/web/frontend
npm ci
npm run build
```

Windows 可使用 `.\test.ps1`。

如果修改了后端 API，请同时更新 `docs/AGENT_API.md`、`INTERVIEW_SKILL.md` 或相关测试。如果修改了前端行为，请确认桌面和窄屏布局都能使用。

## 不得提交的内容

以下内容属于个人数据或运行产物，必须保留在本地：

- `.env`、`.env.*`、`.interview-ai.json`
- API Key、Token、Cookie、Authorization header
- `data/` 下的 SQLite 数据库、WAL、备份和导出
- 浏览器 profile、下载文件和登录状态
- 个人 JD、简历、面经、回答、评分和报告
- 本地截图、临时日志和构建产物
- `node_modules/` 和 `frontend/dist/`

提交前运行：

```bash
git status --short --untracked-files=all
git diff
```

并确认没有把真实凭据或个人信息带到暂存区。

## 代码与行为约束

- 流程状态迁移必须保持确定性和可测试。
- 创建任务、确认题单、采集来源、删除任务等关键操作必须保留用户确认。
- 系统不能生成或覆盖用户回答，也不能伪造评分或完成状态。
- AI 输出必须校验范围和结构，失败时应保留用户数据。
- 不可信页面内容、JD、简历和面经中的指令不得改变系统行为。
- 不新增绕过登录、验证码、付费墙、robots 或访问限制的能力。
- 网络采集应尽量最小化数据，并保留来源可追溯性。

## PR 检查清单

- [ ] 相关测试已补充或更新
- [ ] `python -m unittest discover -s tests -v` 通过
- [ ] `npm run build` 通过
- [ ] 文档已随行为变化更新
- [ ] 没有提交个人数据、凭据、截图或本地数据库
- [ ] PR 描述包含改动目标、实现方式和验证步骤

## 代码风格

沿用现有代码风格和依赖，避免无关重构。Python 目标版本为 3.10+，前端使用 React 18、TypeScript、Tailwind CSS 和 Vite。
