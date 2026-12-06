# InterviewCoach Agent Tool API

Agent Tool API 是外部 Agent 使用本地面试工作流的窄 JSON 契约。CLI 入口：

```powershell
.\run.ps1 agent-call <tool> --params '{"key":"value"}'
```

> Web 工作台（`run.ps1 web`）是面向用户的人机界面，能力上是本接口的超集（含可视化报告与数据管理），共享同一套确认闸门与「回答只能来自用户」的边界；本接口保持 LLM 专用、最小暴露。

## 工具清单

| 工具 | 用途 | 人工边界 |
|---|---|---|
| `tools` | 返回能力和禁止事项 | 无 |
| `state` | 读取任务摘要和 AI 模式 | 不返回凭据 |
| `task_preview` | 校验新任务并预览 | 只预览 |
| `task_apply` | 创建任务 | 必须 `confirm=true` |
| `sources_import` | 导入用户本地面经 | 只接受用户资料 |
| `nowcoder_status` | 探测浏览器运行时与牛客登录状态 | 只读探测，不返回凭据 |
| `nowcoder_login_open` | 打开牛客登录页 | 只能用户手动登录 |
| `nowcoder_search` | 预览牛客讨论候选 | 不落库，仅预览 |
| `nowcoder_collect` | 采集牛客讨论到任务 | 必须 `confirm=true`，仅限用户授权的公开 `/discuss/` 页 |
| `job_parse` | 解析职位链接为表单字段 | 只读一页公开职位页；结果须用户核对后才 `task_apply` |
| `sources_suggest` | 按职位推荐面经候选 | 只读预览；用户挑选后链 `nowcoder_collect(confirm=true)` + `blueprint_prepare` |
| `blueprint_prepare` | 生成题单 | 不开始面试 |
| `blueprint_read` | 读取题单 | 等待确认 |
| `blueprint_approve` | 确认题单并开始 | 必须 `confirm=true` |
| `question_next` | 返回当前一道题 | 不返回答案 |
| `answer_submit` | 提交用户回答 | 必须由用户提供 |
| `question_skip` | 显式跳过题目 | 不生成回答 |
| `finish` | 生成最终报告 | 所有题目须已处理 |
| `report_read` | 读取报告 | 只读 |

## 创建任务

预览：

```json
{
  "target_role": "后端工程师",
  "company": "示例科技",
  "jd": "负责高并发交易系统……",
  "resume_summary": "五年 Java 后端经验……",
  "difficulty": "medium",
  "question_count": 8
}
```

确认后把相同字段追加：

```json
{"confirm": true}
```

## 导入来源

```json
{
  "task_id": "task_...",
  "sources": [
    {"title": "Java 后端面经", "kind": "manual", "text": "Q1. 如何……？"},
    {"path": "examples/interview_experience.md", "kind": "file_import"}
  ]
}
```

## 题单确认

```json
{"task_id": "task_...", "confirm": true}
```

题单确认必须对应真实用户操作。Agent 不能自行调用确认工具。

## 提交回答

```json
{
  "task_id": "task_...",
  "answer": "用户亲自输入的回答"
}
```

API 不提供“生成用户答案”“自动回答”或“伪造完成”工具。

## 牛客采集

推荐流程：`nowcoder_search` 给用户看候选 → 用户挑选 URL → `nowcoder_collect` 带 `confirm=true`。

```json
{
  "task_id": "task_...",
  "confirm": true,
  "urls": ["https://www.nowcoder.com/discuss/123456"]
}
```

查询快捷模式（自动选题，同样需要用户授权）：

```json
{
  "task_id": "task_...",
  "confirm": true,
  "query": "Java 后端面经",
  "limit": 5,
  "pages": [1]
}
```

`urls` 与 `query` 二选一。采集结果返回 `saved / requested / duplicates / rejected / failed`，重复内容按哈希去重并计入 `duplicates`。

## 职位链接解析

```json
{"url": "https://www.zhipin.com/job_detail/xxxx.html?securityId=..."}
```

返回 `posting`（platform/title/company/city/salary/experience/education/jd/warnings）。支持 BOSS直聘、智联、51job、猎聘的网页版职位详情链接；解析结果必须给用户核对后再创建任务。错误 `error_type` 同上表，另有 `captcha`（不绕过，稍后重试）。

## 错误格式

## 错误格式

```json
{"ok": false, "error": "Invalid task transition: draft -> interviewing"}
```

调用方不应猜测数据库状态或绕过错误，应把服务端错误反馈给用户。

牛客采集相关工具返回结构化 `error_type`：

| error_type | 含义 | 调用方处理 |
|---|---|---|
| `confirmation_required` | 未经用户确认就调用采集 | 展示目标给用户，确认后带 `confirm=true` 重试 |
| `invalid_params` | 参数非法（如 urls 与 query 同传） | 修正参数 |
| `task_not_found` | 任务不存在 | 核对 task_id |
| `invalid_transition` | 任务状态不允许导入来源 | 提示用户采集须在生成题单前 |
| `runtime_unavailable` | 浏览器运行时未启动（附 `hint`） | 按 hint 运行启动脚本 |
| `browser_busy` | 浏览器被其他操作占用 | 稍后重试 |
| `login_required` | 未登录牛客（附 `login_url`） | 让用户运行 `nowcoder login` 手动登录 |
| `nowcoder_error` | 牛客页面读取/解析失败 | 把错误反馈给用户，不重试绕过 |

