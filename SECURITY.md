# Security Policy

## Supported versions

当前仅维护 `main` 分支的最新版本。

## Reporting a vulnerability

请不要通过公开 GitHub issue 报告安全问题，尤其是以下内容：

- API Key、访问令牌、Cookie 或登录凭据泄漏
- 路径穿越、任意文件读取或本地接口越权
- 绕过用户确认、伪造回答或绕过任务状态机
- 浏览器运行时或网站采集边界绕过
- SQLite 数据泄漏或删除不彻底
- 前端 XSS、CSRF 或同源防护绕过

请通过 GitHub 仓库的 **Security → Report a vulnerability** 私密报告功能提交，并附上：

- 受影响的版本或提交
- 复现步骤
- 预期行为和实际行为
- 影响范围
- 你知道的安全临时处理方式

不要附带真实 API Key、Cookie 或他人的个人数据。报告前请先使用合成数据复现。

## Response

维护者会尽快确认收到报告，并在修复发布前尽量限制细节传播。修复完成后，会在合适的时间公开说明。
