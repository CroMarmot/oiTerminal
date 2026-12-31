# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 0.3.x | Yes |
| < 0.3 | No |

## Reporting a Vulnerability

请不要通过公开 Issue 报告安全问题。

请通过 GitHub 仓库的 **Security → Report a vulnerability** 私下提交报告，并尽量包含：

- 受影响的版本
- 复现步骤或最小示例
- 可能的影响范围
- 建议的修复方向（如有）

提交前请删除日志和配置中的敏感信息，包括但不限于：

- 账号和密码
- cookie、session、`cf_clearance`
- `OI_CLOUDFLARE_BYPASS_URL` 等私有服务地址
- 本机绝对路径和 `.oiTerminal` 下的私有数据

收到报告后会尽快确认并回复处理进展。
