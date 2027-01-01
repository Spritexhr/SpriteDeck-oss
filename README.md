# 轻灵题库 SpriteDeck

**面向理工科与备考学习的自托管智能题库、错题复盘、交互式思维导图与 MCP AI 协作工作台（单用户开源版）。**

![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)
![Backend: Django 5.2](https://img.shields.io/badge/Backend-Django%205.2-092E20.svg)
![Frontend: Vue 3 + TypeScript](https://img.shields.io/badge/Frontend-Vue%203%20%2B%20TS-42b883.svg)
![Protocol: MCP](https://img.shields.io/badge/Protocol-MCP%20Streamable%20HTTP-0f766e.svg)
![Mode: Single--User Self--Hosted](https://img.shields.io/badge/Mode-Single--User%20Self--Hosted-1d4ed8.svg)

> 轻灵题库 SpriteDeck 保留了完整的学科/试卷/考点/错题数据模型，通过配置层以 **`SINGLE_USER_MODE=true`** 与 **`MAX_USERS=1`** 运行，开箱即服务于个人深度学习。同时内置独立 MCP 服务，让 Cursor、Claude Code、Gemini 等 AI 客户端直接成为你的私域知识库助教。

---

## 核心亮点

- **双态知识卡带与 `.spritedeck` 离线包**：将个人试卷、学科笔记与思维导图打包为不可变版本快照（SHA-256 硬链接零拷贝媒体仓），支持在「卡带盒」热插拔、无损升级与 `.spritedeck` 离线包流式导出 / 分片导入（附静态 SVG 安全校验；详情见 [docs/spritedeck-archive-v1.md](docs/spritedeck-archive-v1.md)）。
- **多维题库与考频反推**：按「科目 → 试卷类别 → 卷次 → 章节 → 考点」组织题目，避免真题与模拟卷混淆；关联考点后通过信号自动反向计算真题考查频次。
- **错题深度复盘工坊**：支持完整拍照/截图保留（无需强制裁切）、错因根因分类、掌握度星级（0～3 星）、选择题交互自测与卡带原题保底快照（拔卡不断链）。
- **学科笔记多维绑定与单栏阅读器**：重构单栏文章阅读/写作视图，支持笔记双向绑定考点、错题、个人题目与卡带题目，并在各详情页反向展示关联笔记。
- **暖纸衬线设计系统与深浅主题**：全新轻灵题库视觉语言、离线字体与自动/手动深浅主题切换，全离线 KaTeX / MathJax + `mhchem` 化学式原生渲染。
- **交互式思维导图 & 错题联动**：内置 4 套主题与 4 种布局，支持裸写工程公式自动规范化与知识点节点待攻克错题聚合。
- **学习日记、番茄钟与回收站**：内置每日专注记录、番茄钟自动汇总与原子化回收站批次恢复，降低误删风险。
- **原生 MCP AI 协作中枢**：独立提供 Streamable HTTP (`/mcp`)、兼容 SSE (`/sse`)、OAuth 2.1 (PKCE，支持 ChatGPT / Gemini / Claude / Grok / Cursor / VS Code Web / 本机回环与主流桌面协议回调)、个人持久化 Bearer Token 管理弹窗（支持豆包、阿里百炼、腾讯元宝智能体、扣子 Coze 等自定义 Header 平台）、短期图片上传票据 (`/uploads`)、`.spritedeck` 离线包短期票据下载 (`/exports`) 及卡带管理工具。
- **严格单用户自托管与二元权限模型**：默认 `SINGLE_USER_MODE=true` / `MAX_USERS=1` 关闭公开注册，前端支持 60 秒一次性 SSO 票据自动免密登录 Django Admin，精简单用户卡带界面与二元角色后台。

---

## 与普通错题本的区别

| 对比维度 | 普通拍照错题本 App | 通用笔记软件 (Notion / Obsidian) | 轻灵题库 SpriteDeck (本项目) |
| :--- | :--- | :--- | :--- |
| **数据结构** | 以单张图片/文件夹堆叠为主 | 自由文档，需手工维护模板与双链 | 强结构化关系模型（试卷/章节/考点/错题/导图联动） |
| **公式与化学式** | 识别后常为静态图片或乱码 | 依赖插件配置，导图内公式体验参差 | 前后端全离线 KaTeX / MathJax + `mhchem` 原生渲染 + 裸公式规范化 |
| **考频与薄弱点定位** | 仅支持简单标签筛选 | 需自行写查询公式/脚本 | 考点考频自动反推，思维导图实时聚合待攻克错题数量 |
| **AI 协同深度** | 内置封闭 AI，难以接入自有模型 | 需第三方插件或复制粘贴上下文 | 原生 MCP 服务（低 Token 投影查询、质量自检、原地原子修复） |
| **图片传给 AI 的成本** | 多为云端私有上传 | 手动拖图进对话，易爆 Token | 短期票据网页/ZIP 直传（`upload://`），零 Base64 Token 膨胀 |
| **隐私与数据主权** | 强绑定厂商云端与订阅 | 云端托管或需自建同步 | 100% 本地/自托管，SQLite + 媒体目录归你所有，无埋点 |
| **导出与二次排版** | 受限于固定 PDF 模板 | 格式各异，Word 公式易崩坏 | AI 客户端按需拉取并净化下划线/公式后输出 Markdown / Word / PDF |

> 注：本开源版不包含服务端 `pandoc` 或 `.docx` 讲义导出功能。需要复习讲义时，直接通过 MCP 让 AI 客户端读取题库数据按需排版生成即可。

---

## 1 分钟快速启动

### 方式一：Docker Compose（推荐）

```bash
# 1. 复制环境变量模板
cp .env.example .env

# 2. 生成随机 DJANGO_SECRET_KEY 并替换 .env 中的占位值
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
# 请编辑 .env，将上述输出填入 DJANGO_SECRET_KEY=...

# 3. 构建并启动前后端与 MCP 服务
docker compose up -d --build

# 4. 初始化唯一所有者账号（也可直接打开 http://localhost:8080/login 通过 Web 向导完成）
docker compose exec backend python manage.py init_single_user \
  --username owner \
  --password 'YourStrongPassword123!'

# 5. 一键导入 100% 原创脱敏示例数据（1 个科目、3 章 5 考点、5 道自编题、2 条错题、1 条导图、1 篇绑定笔记、1 张 v1.0.0 示范卡带）
docker compose exec backend python manage.py seed_demo
```

默认访问地址（可在 `.env` 中通过 `FRONTEND_PORT`、`BACKEND_PORT`、`MCP_PORT` 调整）：

| 服务 | 默认地址 | 说明 |
| :--- | :--- | :--- |
| **Web 前端** | `http://localhost:8080` | Vue 3 工作台（首次 0 用户自动跳转初始化向导） |
| **Django Admin** | `http://localhost:8080/admin/` | 后台管理（同源反代，静态与媒体由 Nginx 直出） |
| **MCP 端点** | `http://127.0.0.1:48084/mcp` | Streamable HTTP 正式入口（兼容 `/sse`） |

> 大陆网络环境如需加速镜像构建，可在 `.env` 中填写可选参数：`APT_MIRROR`、`PIP_INDEX_URL`、`NPM_REGISTRY`。

### 方式二：本地开发（非 Docker）

```bash
# 1. 准备后端虚拟环境与依赖
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. 复制配置并将 DJANGO_DEBUG 设为 true（或自行生成 DJANGO_SECRET_KEY）
cp .env.example .env

# 3. 迁移数据库、初始化唯一账号并导入原创示例数据
python manage.py migrate
python manage.py init_single_user --username owner --password 'YourStrongPassword123!'
python manage.py seed_demo

# 4. 安装前端依赖
cd frontend && npm ci && cd ..

# 5. 一键启动 Django (8000) + Vite (5173) + MCP (48084)
./dev.sh start
```

> 如需清空并重新生成示例数据，可执行：`python manage.py seed_demo --reset`。

---

## 界面预览

> 以下所有截图均基于 `python manage.py seed_demo` 生成的 100% 原创脱敏示例数据截取，不含任何真实真题、教辅内容或个人隐私信息。

### 学习总览（`/`）

![学习总览](docs/screenshots/dashboard.png)

### 双态卡带与 `.spritedeck` 离线包（`/cartridges`）

![卡带中心](docs/screenshots/cartridges.png)

### 交互式思维导图与公式联动（`/mindmap`）

![交互式思维导图](docs/screenshots/mindmap.png)

### 学科笔记单栏阅读器与多维绑定（`/sparks`）

![学科笔记](docs/screenshots/sparks.png)

### 错题复盘工坊（`/mistakes`）

![错题复盘工坊](docs/screenshots/mistakes.png)

### 题库浏览与离线 KaTeX 渲染（`/questions`）

![题库浏览](docs/screenshots/questions.png)

### MCP 智能体协作工作流（Streamable HTTP `/mcp`）

![MCP AI 协作](docs/screenshots/mcp-workflow.png)

---

## MCP 接入说明

完整的架构与工具说明见 [mcp_server/README.md](mcp_server/README.md)，通用示例 Skill 见 [.agents/skills/README.md](.agents/skills/README.md)。

### 1. Cursor（推荐，使用 `Authorization` 请求头）

```json
{
  "mcpServers": {
    "spritedeck": {
      "url": "http://127.0.0.1:48084/mcp",
      "headers": {
        "Authorization": "Bearer ${env:MCP_AUTH_TOKEN}"
      }
    }
  }
}
```

### 2. Claude Code

```bash
claude mcp add --transport http spritedeck \
  "http://127.0.0.1:48084/mcp" \
  --header "Authorization: Bearer ${MCP_AUTH_TOKEN}"
```

### 3. Gemini / ChatGPT 网页端 / 无自定义请求头客户端

内置 **OAuth 2.1 授权码 + PKCE** 支持（默认白名单已放行 Gemini、ChatGPT、Claude、Grok、Cursor、VS Code Web、主流桌面协议如 `vscode://` / `trae://` / `windsurf://` / `claude://` / `cherrystudio://`，以及 RFC 8252 本机回环地址）：在 `.env` 配置 `MCP_PUBLIC_BASE_URL` 与 `MCP_HTTPS_HOSTS`，通过预设 `MCP_OAUTH_CLIENT_ID` / `MCP_OAUTH_CLIENT_SECRET` 或 `POST /oauth/register` 动态注册即可连接；对于不支持 OAuth 的国产平台（豆包、阿里百炼、腾讯智能体、扣子 Coze 等），可直接在工作台侧栏「AI MCP 接入」弹窗一键生成个人专属 Bearer Token（仅存哈希，可随时重置/撤销）。详见 [mcp_server/README.md](mcp_server/README.md)。

### 4. 图片上传与 `.spritedeck` 离线包传输通道

- **图片上传（零 Token 推荐）**：调用 `django_create_upload_session` 生成 30 分钟短期上传页（支持拖拽多图与 `.zip` 切图包），再用 `django_inspect_upload_session` 获取 `upload://<ticket>/<file_id>`；CLI/IDE 可直接 `POST /uploads`（`multipart/form-data`）；单张小图支持 Base64 Data URI 兜底。
- **`.spritedeck` 离线包导入导出**：通过 `django_cartridge_manage` 支持 `inspect_archive`、`import_archive` 与 `export_archive`（返回 `/exports/<export_id>/<filename>` 30 分钟短期下载票据；仅用于 `.spritedeck` 离线包，不含服务端 `.docx` 讲义导出）。

---

## 关键环境变量

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | 开发模式自动随机生成 | `DJANGO_DEBUG=false` 时必填 |
| `DJANGO_DEBUG` | `false`（`.env.example`） | 生产环境务必保持 `false` |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,backend` | 逗号分隔主机名 |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | 本机 `8080`/`8000` 来源 | 逗号分隔可信来源 |
| `SINGLE_USER_MODE` / `MAX_USERS` | `true` / `1` | 严格单用户模式开关与账号上限 |
| `DEFAULT_OWNER_USERNAME` | 空 | 可选 CLI/兜底归属用户名 |
| `INIT_ADMIN_USERNAME` / `INIT_ADMIN_PASSWORD` | 空 | 首次启动自动建号（幂等） |
| `FRONTEND_PORT` / `BACKEND_PORT` / `MCP_PORT` | `8080` / `8000` / `48084` | 宿主机端口映射 |
| `MCP_STATIC_ADMIN_TOKEN` | 空 | 可选长期 MCP Bearer Token（建号后自动惰性激活） |
| `MCP_PUBLIC_BASE_URL` / `MCP_HTTPS_HOSTS` | 空 | 反代公网 MCP 基地址与 HTTPS 主机名列表 |

---

## 常用检查与测试

```bash
# 后端：系统检查、迁移漂移检查与单元测试
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput

# 示例数据初始化（幂等 / 重置）
python manage.py seed_demo
python manage.py seed_demo --reset

# 前端：单元测试、样式守卫与类型检查构建
cd frontend
npm test
npm run check:style
npm run build
cd ..

# Docker Compose 配置校验
docker compose config --quiet
```

---

## 目录结构

```text
apps/
  cartridges/   # 双态知识卡带、不可变版本快照、MediaBlob 媒体仓与 .spritedeck 离线包导入导出
  common/       # 认证、Admin SSO/CSRF、单用户模式服务、回收站、seed_demo 示例命令与通用基类
  curriculum/   # 科目、章节、考点、学科题型配置与思维导图
  questions/    # 真题、试卷类别与卷次
  mistakes/     # 错题记录、卡带原题保底快照与自定义私有错题本
  sparks/       # 学科笔记与灵感（支持考点/错题/题目多维双向绑定）
  study_logs/   # 学习日记、番茄钟与倒计时配置
docs/
  screenshots/  # README 截图占位区与规范
  spritedeck-archive-v1.md  # .spritedeck 离线归档包格式契约规范
exams/          # 向后兼容路由、服务层与管理命令
frontend/       # Vue 3 + TypeScript + TailwindCSS 前端
knowledge_db/   # Django 项目配置（环境变量驱动）
mcp_server/     # 独立 MCP 服务端（Streamable HTTP / SSE / OAuth / 上传票据）
static/         # Django Admin 定制资源与本地化 MathJax
tests/          # 集成、MCP、隔离性与 seed_demo 回归测试
.agents/skills/ # 通用、无私有 Token 的 AI Skill 示例与说明
```

---

## 隐私与版权声明

1. **隐私与数据主权**：本项目为纯自托管软件，不包含任何遥测统计、广告埋点或第三方云端同步逻辑。你的题库、错题图片、学习日记与 MCP 认证状态全部存储于你自行管理的本地/私有服务器目录中。
2. **不含真实真题与教辅内容**：本开源仓库**不包含**任何真实考试真题、商业教辅题库、原卷扫描件或受版权保护的教材内容。`seed_demo` 命令仅生成完全原创、脱敏的数学/工科示例题与导图。
3. **用户内容合规提示**：请仅录入你拥有合法使用权或用于个人学习合理使用范围的资料，切勿将受版权保护的试卷或出版物公开发布或用于商业分发，并遵守所在地法律法规及原出版方版权声明。

---

## 参与贡献、安全与许可证

- 贡献流程与版权/隐私红线请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 漏洞上报与自托管加固清单请阅读 [SECURITY.md](SECURITY.md)。
- 本项目基于 [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE) 开源发布。若你修改本项目并向公众提供网络服务，请依据 AGPL-3.0 第 13 条向用户提供对应的修改后源代码。
