# InterviewCoach Agent 架构

## 1. 心智模型

InterviewCoach 不是自由聊天脚本，而是**确定性面试训练工作流引擎**。AI 负责面经提炼、出题、评分和总结，但不能决定状态迁移、替用户回答或绕过人工确认。

```text
用户/Agent Tool API
        |
        v
InterviewWorkflow 状态编排
   |            |             |
来源导入      结构化 AI      SQLite 状态与审计
   |            |             |
面经问题 -> 题单 -> 用户回答 -> 逐题评分 -> 最终报告
```

## 2. 四层架构

1. **Agent 行为契约**：`INTERVIEW_SKILL.md` 约束何时询问用户、如何确认题单、如何处理不可信内容。
2. **工作流引擎**：`workflow.py` 和 `state.py` 决定 `draft -> blueprint_ready -> interviewing -> report_ready` 等状态。
3. **AI 能力层**：`ai.py` 输出 JSON，经过枚举、范围、长度和来源 ID 校验；失败时使用确定性离线降级。
4. **本机 Agent 接口层**：`agent_api.py` 只暴露任务预览、题单确认、用户回答和报告读取等窄接口。

## 3. 主状态机

```text
draft
  -> sourcing
  -> sources_ready
  -> blueprint_ready
  -> interviewing
  -> report_generating
  -> report_ready
  -> completed
```

单题状态：

```text
pending -> asked -> answered -> evaluated -> reviewed
                    -> skipped
```

约束：

- 未确认题单不能开始面试。
- 未提交用户回答的题目不能产生评分。
- 跳过题保留空回答和 `skipped` 状态，不生成用户答案。
- 所有状态、回答和评分落库，进程重启后可继续。

## 4. SQLite 数据域

| 表 | 作用 |
|---|---|
| `interview_tasks` | JD、职位配置、任务状态和题单摘要 |
| `interview_sources` | 面经原文、内容哈希、来源类型和质量 |
| `interview_experiences` | 从面经中提取的问题、主题和证据 |
| `interview_questions` | 确认后的题单、维度和观察信号 |
| `interview_answers` | 用户原始回答与跳过记录 |
| `interview_evaluations` | 五维评分、缺失点和改进建议 |
| `interview_reports` | 总评、能力画像和七天计划，含 prompt_version 与 used_ai 追溯字段 |
| `interview_audit` | 创建、确认、回答、AI 评估和报告审计 |

## 5. AI 输出约束

AI 输入被当作不可信数据。系统 Prompt 明确要求忽略数据中的指令。模型输出必须是 JSON，并经过服务端校验：

- 分数限制在 0–100。
- 难度限制为 easy / medium / hard。
- 维度使用 knowledge / problem_solving / evidence / communication / role_fit。
- 来源 ID 必须存在于当前任务，否则不能作为可追溯引用。
- 没有证据的评分必须设置 `insufficient_evidence`。

## 6. 隐私与数据最小化

- 数据库和报告默认只存本地。
- 云端 AI 模式下只发送生成当前结果所需的任务、题目和回答。
- 不发送 API Key 给 Agent Tool API，不把凭据写入数据库。
- 不自动抓取受限页面，不绕过登录、验证码、付费墙或访问限制。
- 用户导入的面经原文默认本地保留，并通过内容哈希去重。
- 提供任务级彻底删除（含审计）、匿名化 JSON 导出和 SQLite 备份命令，数据可撤回、可带走。

## 7. Web 工作台

```text
run.ps1 web（默认 127.0.0.1:8800）
  web/router.py      # stdlib WSGI 微路由：JSON envelope、error_type、同源写防护
  web/api.py         # 端点 → workflow/collection（状态机是唯一写路径）
  web/operations.py  # 单活跃长操作运行器（快照轮询、协作取消）
  web/server.py      # threading WSGI、静态托管、SPA 回退、路径穿越防护
  web/frontend/      # Vite + React 18 + TS + Tailwind（dist 由 Python 托管）
```

约束：确认按钮即用户确认（create/approve/collect 需 confirm，删除需键入 DELETE）；答题框即用户回答；AI 凭据只以掩码显示，永不进入响应；长操作走后台运行器，前端 2 秒轮询快照。

## 8. 分阶段实施

当前代码已实现阶段一“本地闭环”、Web 工作台，以及阶段二的一部分：用户授权的职位链接解析、牛客网面经搜索与采集。通用 Search API 和 URL Reader 仍待实现；阶段三增加复练、变式题、评分校准、计时面试和语音输入。

### 浏览器采集栈（阶段二）

```text
start_nowcoder_browser.ps1    # 专用 Chrome（data/browser-profile，CDP :9222）+ runtime.mjs（:3457）
runtime.mjs                   # 本地 HTTP-to-CDP 桥接
BrowserRuntimeClient          # Python 侧 HTTP 客户端
browser_execution()           # 跨进程文件锁：同一时间只有一个操作控制浏览器
NowcoderConnector             # 登录检测、搜索、正文提取（仅公开 /discuss/ 页）
NowcoderCollectionService     # 状态/登录/搜索/采集编排，产出 import_sources 条目
connectors/jobs/              # 职位链接解析：BOSS/智联/51job/猎聘详情页 → 表单字段
```

约束：登录由用户手动完成；登录标签页与自动化标签页分离；采集必须 `confirm=true`；来源入库带 `rights_note`；任务状态不在 `draft/sourcing/sources_ready` 时禁止导入。

## 9. 验收标准

- 相同输入可重复执行，模型版本与提示词版本可追踪。
- AI 不可用时，用户回答仍保存，可稍后继续或使用离线降级。
- 未回答题目不产生评分。
- 题单确认、用户回答和报告读取不能被 Agent Tool API 绕过。
- 报告中的证据不足时必须明确标记。
- 浏览器采集必须经 `confirm=true` 授权且只读公开讨论页；凭据与 Cookie 不出浏览器。

