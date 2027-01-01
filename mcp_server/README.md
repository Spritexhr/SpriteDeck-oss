# 🚀 轻灵题库 SpriteDeck 独立 MCP 核心服务模块 (Model Context Protocol)

本目录为 **轻灵题库 SpriteDeck**（项目包 `knowledge_db`）独立的 **MCP (Model Context Protocol)** 核心服务模块。专为大语言模型（Agent）设计，提供**极低 Token 消耗、严格身份鉴权与 Django 细粒度权限隔离、高结构化控制、零冷启动延迟与多端并发共享**的 Django 智能体控制中枢。

---

## 📌 架构设计与安全技术特性

1. **严格身份认证与权限隔离 (Django RBAC & Security First)**：
   - **连接头鉴权**：Cursor 在 `mcp.json` 的 `headers` 里放 `Authorization`。不要把 token 或密码放进工具参数或 URL；
   - **不能带请求头的客户端**：才使用 `django_auth_login`。登录成功后凭证只留在会话里，返回结果不含 token。Gemini 每次调用都是新连接，不能靠这次登录，要走下方 OAuth；
   - **未认证强拦截**：HTTP 上没有有效凭证时返回 `401`，并在 `WWW-Authenticate` 里给出 OAuth 发现地址。工具层仍返回 `AUTHENTICATION_REQUIRED`，杜绝匿名公网提权；
   - **权限模型（二元模型 + 行级归属隔离）**：管理员 (`is_superuser=True`) 拥有全站权限；普通用户开箱即可访问 `USER_BUSINESS_MODELS` 业务与卡带模型（无需配置 Django Group），并由查询/变更工具强制执行 `owner=user` / `user=user` 行级隔离。
2. **高内聚低耦合模块化架构 (Decoupled Layered Architecture)**：
   - 服务端已完成深度解耦重构，杜绝单文件巨型耦合：
     ```text
     mcp_server/
     ├── __init__.py                # 核心 API 导出 (run_server, create_mcp_server)
     ├── run.py                     # CLI 命令行启动入口
     ├── auth.py                    # 认证与 RBAC 权限管理 (MCPSession, MCPAuthManager)
     ├── config.py                  # 核心模型注册表 (CORE_MODELS) 与系统常量
     ├── utils/                     # 辅助工具层 (紧凑序列化、响应格式化、LaTeX 质检)
     ├── tools/                     # 15 大 MCP 工具按领域拆解分包 (auth, schema, query, orm, mutation, business, quality, mindmap)
     ├── transport/                 # 网络协议与 ASGI 传输层 (正式入口 Streamable HTTP /mcp，兼容 /sse)
     ├── server.py                  # 核心装配层 (~80 行高内聚装配启动)
     └── README.md                  # 架构与接入文档
     ```
3. **常驻端口与多端共享 (Streamable HTTP)**：
   - 随 Docker 容器部署 / 开发脚本 [`dev.sh`](../dev.sh) 统一启动与守护；
   - 宿主机与外部映射端口默认 **`48084`**（可通过 `MCP_PORT` 配置），正式入口为 `http://127.0.0.1:48084/mcp`；旧版 `http://127.0.0.1:48084/sse` 仅作兼容；
   - 支持 Antigravity、Cursor、Claude Desktop 以及局域网内任意客户端并发直连，为操作 Docker 内数据库的唯一途径。
4. **极低 Token 渐进式感知 (Schema on Demand)**：
   - 先通过单行极简列表探测可用表名与记录数；
   - 仅在需要操作某表时按需拉取字段简写；杜绝在 Prompt 中一次性预加载数千行 models.py。
5. **字段投影与智能截断防御 (Projection & Truncation)**：
   - 支持 `fields` 白名单投影，只取所需字段；
   - 查询列表默认限制 5 条（最大 20 条），题干与推导公式自动截断为 80 字符摘要；
   - 锁定目标题目后，再调用单题提取工具拉取未截断全量内容。
6. **自检与原地原子自愈闭环 (Self-Correction Protocol)**：
   - 录入错题后或导出讲义前，自动执行质量检查；
   - 发现 LaTeX 未闭合、公式内含连续下划线等格式问题时，**严禁重跑整套流程，直接调用原子变更工具原地修复**，再继续推进流程。


---

## 🛠️ 核心工具字典 (15 大专用低 Token 工具)

### 1. 🔐 身份认证与安全会话工具

| 工具名称 (Tool Name) | 输入参数 | 核心功能说明 | Token 消耗预估 |
| :--- | :--- | :--- | :--- |
| **`django_auth_login`** | `username`, `password` | 输入 Django 用户账号密码进行验证，签发会话 Token 并锁定权限上下文。 | ~60 Tokens |
| **`django_auth_status`** | `token` (可选) | 查看当前 MCP 会话的登录状态、用户信息（superuser/staff）与权限概况。 | ~40 Tokens |
| **`django_auth_logout`** | `token` (可选) | 主动注销当前会话 Token，释放鉴权状态。 | ~20 Tokens |

### 2. 🗄️ 数据与业务工具 (受 Django 权限守卫保护)

| 工具名称 (Tool Name) | 输入参数 | 核心功能说明 | 所需 Django 权限 |
| :--- | :--- | :--- | :--- |
| **`django_list_models`** | `token` (可选) | 列出当前用户有权访问的核心业务模型清单及其当前记录条数与中文名称。 | 具备模型任一权限 |
| **`django_describe_model`** | `model_name`, `token` (可选) | 按需查看某个指定模型的字段结构（字段名、数据类型、是否必填等）。 | 具备该模型任一权限 |
| **`django_query`** | `model_name`, `filters`, `search`, `aggregates`, `fields`, `order_by`, `limit`, `offset`, `token` (可选) | 条件分页过滤查询。支持跨字段全文模糊检索 (`search`)、安全聚合计算 (`aggregates={"avg": "avg:score"}`)、字段白名单投影与文本智能截断摘要。 | `<app>.view_<model>` |
| **`django_get_detail`** | `model_name`, `id`, `fields`, `token` (可选) | 精准获取单条记录的完整字段内容（题干、公式、标准解析、切片图等）。 | `<app>.view_<model>` |
| **`django_eval_orm`** | 不出现在公开 `tools/list` | 服务端仍保留给直接排障。日常查题用 `django_query`，不要让 Cursor 调用它。 | 不向客户端公开 |
| **`django_mutate`** | `action`, `model_name`, `id`, `data`, `token` (可选) | 原子性数据变更 (`create`/`update`/`delete`)，事务保证；支持所有模型图片字段 (`upload://` / Base64 / 媒体库路径) 自动验图落盘与清空。 | `add_*` / `change_*` / `delete_*` |
| **`django_intake_mistake`** | `payload`, `image_path`, `rotate`, `dual_write_exam`, `token` (可选) | 错题一步式结构化录入（支持 `upload://`、Base64 与媒体库路径、旋转摆正与考点归类）。 | `mistakes.add_mistakerecord` |
| **`django_intake_exam_paper`** | `questions`, `subject`, `year`, `paper_category`, `paper_sequence`, `paper_id`, `sync_paper`, `create_missing_chapter` | 真题试卷批量入库；支持每题 `raw_image`、`image`、`answer_image` 传入 `upload://`、Base64 或媒体库相对路径，回滚零孤儿文件。 | `questions.add/change_examquestion` + 学科授权 |
| **`django_set_question_answer`** | `question_id` / 试卷定位, `answer`, `analysis`, `trap_analysis`, `answer_image`, `answers` | 单题或批量写入试题答案、答案配图 (`answer_image`)、解析与陷阱。 | `questions.change_examquestion` + 学科授权 |
| **`django_create_upload_session`** | `purpose`, `note`, `ttl_minutes` | **【零 Token 传图推荐】** 签发 30 分钟有效短期上传链接 `upload_url`，支持网页拖拽多图与 `.zip` 切图包自动分批上传。 | 错题/真题/笔记任一写权限 |
| **`django_inspect_upload_session`** | `ticket_id` | 查询上传会话内已接收的图片清单，获取轻量 `upload://<ticket>/<file_id>` 引用供任意录题/改题工具绑定。 | 票据创建者本人或超管 |
| **`django_check_quality`** | `model_name`, `id`, `token` (可选) | 排版质量检测（核验 LaTeX $ 闭合性、公式内部下划线残留、括号格式与转义）。 | `<app>.view_<model>` |
| **`django_get_db_stats`** | `token` (可选) | 一次性获取全库考题分布、错题掌握星级、思维导图概况与复习打卡看板数据。 | 登录用户 (自动按权限展示) |
| **`django_mindmap_get`** | `map_id`, `subject`, `compact=True`, `node_id`, `token` (可选) | 【思维导图调阅】获取全景考纲或专题导图的树状脉络结构。 | `curriculum.view_mindmap` |
| **`django_mindmap_manage`** | `action`, `map_id`, `title`, `subject`, `structure_data`, `kp_id`, `mistake_id`, ..., `token` (可选) | 【思维导图治理】导图的新建、结构更新持久化、删除及节点错题关联绑定。 | `add/change/delete_mindmap` |
| **`django_cartridge_list`** | `view`, `subject_tag`, `content_type`, `search`, `identifier`, `share_code` | 【卡带浏览】查询个人卡带盒、卡带广场、我制作的卡带、详情目录与有效分享口令。 | 登录用户（行级隔离） |
| **`django_cartridge_manage`** | `action`, `cartridge_id`, `title`, `recipe_items`, `version`, `archive_ref`, `profile`, `mode` | 【卡带制作与离线包】创建/编辑/发版/删除卡带、口令管理，以及 `.spritedeck` 离线包 `inspect_archive`、`import_archive`、`export_archive`（返回短期票据 `download_path`）。 | 登录用户（作者/授权边界） |
| **`django_cartridge_slot`** | `action`, `slot_id`, `cartridge_id`, `share_code`, `is_mounted`, `item_type`, `item_id` | 【卡带插拔与复刻】安装、兑换、挂载/卸载、升级版本以及将卡带内容复刻至个人库。 | 登录用户（行级隔离） |

> 注：OSS 版通过精简纯 Python 模块 `mcp_server/lecture_export.py` 提供 `GET /exports/{export_id}/{filename}` 短期票据下载（仅允许 `.spritedeck` 离线包，不含 Pandoc 与服务端 `.docx` 讲义导出）；OAuth 2.1 默认白名单已支持 Gemini、ChatGPT、Claude、Grok、Cursor、VS Code Web、主流桌面协议与 RFC 8252 本机回环。

### 图片上传工作流（全入口统一支持 + 零 Token 推荐通道）

所有含图片字段的 MCP 工具（`django_intake_mistake`、`django_intake_exam_paper`、`django_set_question_answer`、`django_mutate` 覆盖 `ExamQuestion` / `MistakeRecord` / `SubjectSpark`）均统一支持三类图片来源：

1. **方式 A：短期票据网页 / ZIP 切图包上传（推荐 · 适配 Gemini 网页端与批量切图）**
   - AI 调用 `django_create_upload_session` 获取 30 分钟有效的 `upload_url`（如 `https://mcp.example.com/uploads/<ticket>`）发给用户；
   - 用户打开网页直接多选图片或拖入 `.zip` 切图包（页面自动分批上传，服务端自动安全解压并校验真实图片）；
   - AI 调用 `django_inspect_upload_session(ticket_id)` 拿到极短的 `upload://<ticket>/<file_id>` 引用，再传入录题/改题工具完成绑定落盘。
2. **方式 B：Bearer HTTP Multipart 直传（推荐 · 适配 Antigravity / Cursor / CLI 脚本）**
   ```bash
   curl -X POST \
     -H "Authorization: Bearer ${MCP_AUTH_TOKEN}" \
     -F "files=@q01.png" \
     -F "files=@2026_cut_pack.zip" \
     "https://mcp.example.com/uploads"
   ```
   一步拿回 `uploaded[].media_ref`（`upload://...`），零图片 Token 消耗。
3. **方式 C：Base64 / Data URI 兜底（适合单张小图快速录入）**
   直接传 `data:image/png;base64,...` 或纯 Base64，服务端统一经 Pillow 真实图片校验并按实际格式分配扩展名落盘。

---

## 🚀 启动与运维方式

### 方式 1：随 Docker 容器一键启动 (生产级推荐)
本项目采用 Docker 容器化纳管，数据与服务完全容器化：
```bash
docker compose up -d
```
MCP 服务将在容器内启动并映射至宿主机 **`48084`** 端口。正式入口 `http://127.0.0.1:48084/mcp`，兼容端点 `http://127.0.0.1:48084/sse`。

### 方式 2：随宿主机一体化脚本启动
```bash
# 启动全部服务 (Django 8000 + Vite 5173 + MCP 48084)
./dev.sh start
```

### 方式 3：独立本地启动
```bash
python mcp_server/run.py --host 0.0.0.0 --port 48084
```

### 方式 4：工具声明与服务健康审查 (mcp_inspect)
```bash
# 查看所有已注册 MCP 工具清单与权限看板
python manage.py mcp_inspect

# 连通性与底层数据库健康体检
python manage.py mcp_inspect --check

# 查看单个工具参数签名与调用 Schema
python manage.py mcp_inspect --tool django_query

# 导出供自动化监控的 JSON 结构
python manage.py mcp_inspect --json
```

---

## 🌐 客户端接入

Cursor 只使用一种接法：在 `mcp.json` 里把凭证放进 `Authorization` 头。不要调用 `django_auth_login`，不要把 token 或密码写进工具参数，也不要放进 URL。

工具参数里的 `token` 仅留给旧客户端，调用时留空。登录和状态接口的返回值不含 token。

远程地址可用 `https://mcp.example.com/mcp`（替换为你的实际域名），本机开发用 `http://127.0.0.1:48084/mcp`。

```json
{
  "mcpServers": {
    "spritedeck": {
      "url": "https://mcp.example.com/mcp",
      "headers": {
        "Authorization": "Bearer ${env:MCP_AUTH_TOKEN}"
      }
    }
  }
}
```

本机调试把 `url` 换成 `http://127.0.0.1:48084/mcp`。凭证放在环境变量 `MCP_AUTH_TOKEN`，不要写进仓库。

旧版 HTTP+SSE (`/sse`) 仍保留，新客户端不要再连它。Stdio 仍可给不能带请求头的本地进程使用；那种客户端登录后，凭证只绑定在会话里，不会出现在工具结果中。

Claude Code 远程连接同样只带请求头：

```bash
claude mcp add --transport http spritedeck "http://127.0.0.1:48084/mcp" --header "Authorization: Bearer ${MCP_AUTH_TOKEN}"
```

### Gemini 网页端

Gemini 自定义连接器只能填 MCP 网址，以及「其他设置」里的 OAuth 客户端 ID 和密钥。它没有自定义 Authorization 头。服务端按 OAuth 2.1 授权码 + PKCE 签发访问凭证，这个凭证就是现有的 Bearer 会话：Gemini 之后的每次无状态调用都会带上 `Authorization: Bearer`。

填写：

| 项 | 值 |
| :--- | :--- |
| MCP 服务器网址 | `https://mcp.example.com/mcp` |
| OAuth 客户端 ID / 密钥 | 见下方，不要写进仓库 |

客户端 ID 和密钥从这里来，二选一：

1. 在 MCP 容器的运行环境里设置 `MCP_OAUTH_CLIENT_ID` 和 `MCP_OAUTH_CLIENT_SECRET`（自行生成随机值，不要写进 compose 或代码），重启 `knowledge_db_mcp` 后把这对值填进 Gemini。
2. 向 `https://mcp.example.com/oauth/register` POST 一次动态注册。响应里的 `client_id` 和 `client_secret` 只出现这一次；服务器只保存密钥的哈希。

发现文档：

- `https://mcp.example.com/.well-known/oauth-authorization-server`
- `https://mcp.example.com/.well-known/oauth-protected-resource`

在 `.env` 中设置 `MCP_PUBLIC_BASE_URL=https://mcp.example.com`（以及反代主机名 `MCP_HTTPS_HOSTS=mcp.example.com`），避免发现文档里出现容器内的 http 地址。

用户登录发生在授权页，不在工具参数里。Gemini 打开授权页后，用你的 Django 账号登录。密码只在这次表单里校验，不会进入代码、仓库或文档。登录成功后授权页会让浏览器自己打开 Gemini 传来的回调地址（地址上带一次性 `code` 和原来的 `state`）。这一步是浏览器跳转，服务器不会去连接 Google。接着 Gemini 再显示已连接。Cursor 仍然只使用 `mcp.json` 里的 Authorization 头，不必打开这个页面。

允许的回调是这些固定地址，其它外站一律拒绝：

- Gemini：`https://oauth-redirect.googleusercontent.com/r/` 与 `/a/`（含 sandbox、test 主机），以及 `https://vertexaisearch.cloud.google.com/oauth-redirect`
- ChatGPT：`https://chatgpt.com/connector_platform_oauth_redirect` 及 `https://chatgpt.com/connector/oauth/` 前缀
- Claude：`https://claude.ai/api/mcp/auth_callback`、`https://claude.com/api/mcp/auth_callback`
- Grok：`https://grok.com/connectors-oauth-exchange-code`（尾部斜杠可有可无）
- VS Code Web：`https://vscode.dev/redirect`
- Cursor 云端代理与桌面：`https://www.cursor.com/agents/mcp/oauth/callback`、`cursor://anysphere.cursor-mcp/oauth/callback`
- 主流桌面客户端自定义协议：`vscode://`、`vscode-insiders://`、`trae://`、`windsurf://`、`claude://`、`cherrystudio://`
- 本机回环：`http(s)://127.0.0.1`、`localhost`、`[::1]`（任意端口，覆盖 Claude Code、Cherry Studio、Chatbox、Trae、Windsurf、Cline / Roo Code、Qwen Code CLI、Kimi Code CLI、腾讯 CodeBuddy 等）

授权页的 `form-action` 放行这些主机，避免浏览器拦住登录后的跳转。

再来一个新连接器时，不用改代码，也不用重新构建镜像。在服务器的 `logs/mcp_oauth_redirects.txt` 里加一行，保存后下一笔注册就会认。容器里的路径是 `/app/logs/mcp_oauth_redirects.txt`。这个文件被 git 忽略。

一行一种写法：

- 完整回调，例如 `https://partner.example/oauth/callback`
- 只写主机，例如 `https://partner.example`，表示这个主机上的任意路径
- 路径前缀，例如 `https://partner.example/oauth/*`，星号只能放在路径末尾

`*`、`https://*` 这种过宽的写法不会生效。也可以把同样的内容用逗号写进环境变量 `MCP_OAUTH_ALLOWED_REDIRECTS`，改环境变量需要重建容器；改上面的文件不需要。

