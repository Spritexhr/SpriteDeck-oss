# 安全策略 (Security Policy) — 轻灵题库 SpriteDeck

## 支持版本

目前仅对以下版本提供安全修复支持：

| 版本 | 支持状态 |
| :--- | :--- |
| `main` 分支最新提交 / 最新 Release | ✅ 支持 |
| 历史旧提交 | ❌ 不再维护 |

## 漏洞私密上报流程

如果你发现了潜在的安全漏洞（如鉴权绕过、越权访问、注入、敏感信息泄露、OAuth/MCP 配置缺陷等）：

1. **请勿**在公开 Issue 中直接披露可复现的利用细节、PoC 或受影响实例地址；
2. 请优先通过本仓库的 **GitHub Security Advisories（私密漏洞报告）** 渠道提交；若当前平台未开启，请联系仓库维护者进行私密沟通；
3. 报告中建议包含：
   - 漏洞影响范围与触发前提（单用户/多用户、是否依赖 MCP/OAuth）；
   - 复现步骤或最小验证用例；
   - 可能造成的安全影响与修复建议（如有）。

我们会在确认问题后尽快评估影响并发布修复补丁。

## 自托管安全加固清单

1. **生成高强度 `DJANGO_SECRET_KEY`**
   - 生产部署（`DJANGO_DEBUG=false`）时必须设置随机密钥（至少 32 字节），切勿沿用示例占位值：
     ```bash
     python3 -c "import secrets; print(secrets.token_urlsafe(50))"
     ```
2. **关闭生产调试模式并收紧访问域**
   - 务必设置 `DJANGO_DEBUG=false`；
   - 精确配置 `DJANGO_ALLOWED_HOSTS` 与 `DJANGO_CSRF_TRUSTED_ORIGINS`，不要在公网环境使用 `*`。
3. **保护敏感运行目录，严禁入库**
   - 确保 `.env`、`data/`、`media/`、`logs/` 始终被 `.gitignore` 排除，切勿提交到任何公开仓库或构建镜像层。
4. **设置强密码**
   - 首次打开 `/login` Web 向导或通过 `INIT_ADMIN_PASSWORD` 初始化唯一所有者账号时，请使用高强度唯一密码。
5. **通过 HTTPS 反向代理暴露服务**
   - 如需从本机以外访问 Web 或 MCP，请前置 Nginx / Caddy / OpenResty 并启用 TLS，同时正确设置 `X-Forwarded-Proto`。

## MCP 与 OAuth 2.1 安全建议

- **仅使用请求头传递 Token**：支持请求头的客户端（如 Cursor、Claude Code）一律通过 `Authorization: Bearer ${env:MCP_AUTH_TOKEN}` 传参，切勿把 Token 写入 URL、工具参数或代码仓库；
- **正确配置公网基地址**：反代公网 MCP 时务必设置 `MCP_PUBLIC_BASE_URL=https://mcp.example.com` 与 `MCP_HTTPS_HOSTS=mcp.example.com`，避免 OAuth 发现文档泄露内网 HTTP 地址；
- **严格限制 OAuth 回调白名单**：仅在 `MCP_OAUTH_ALLOWED_REDIRECTS` 或 `logs/mcp_oauth_redirects.txt` 中加入受信任的精确回调地址或路径前缀，不要使用过宽通配符；
- **凭证泄露应急轮换**：一旦怀疑 `.env`、`MCP_STATIC_ADMIN_TOKEN`、`MCP_OAUTH_CLIENT_SECRET` 或 `logs/mcp_auth_state.json` 泄露，请立即轮换密钥、删除旧状态文件并重启 `mcp` 与 `backend` 服务。
