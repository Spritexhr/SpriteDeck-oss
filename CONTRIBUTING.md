# 贡献指南 (Contributing Guide)

感谢你关注并愿意参与 **轻灵题库 SpriteDeck** 的开源共建！在提交 Issue 或 Pull Request 前，请先阅读以下规范。

## 版权与隐私红线（必须遵守）

提交到本仓库的任何代码、测试、文档、截图、Skill 或示例数据，**严禁包含**：

- 任何真实考试真题、出版教辅题库或受版权保护的教材/试卷原图；
- 个人数据库文件（`*.sqlite3`）、上传媒体文件（`media/`）、日志文件（`logs/`）；
- 任何真实密钥、Token、密码、私有域名、`.env` 或 OAuth 客户端凭证。

所有示例数据、测试用例与界面截图必须使用完全原创、脱敏的合成数据（推荐直接使用 `python manage.py seed_demo` 生成）。

## 行为准则

- 保持友善、尊重与建设性的技术交流；
- 讨论聚焦于问题本身与可复现的技术细节；
- 提出较大架构变更或新功能前，建议先开 Issue 对齐设计方案。

## 本地开发环境搭建

1. **Fork 并克隆仓库**，创建独立功能分支（如 `feat/xxx`、`fix/xxx`、`docs/xxx`）。
2. **准备 Python 后端环境**（Python 3.10+ / 3.11 推荐）：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 本地调试可将 .env 中 DJANGO_DEBUG 改为 true
python manage.py migrate
python manage.py init_single_user --username owner --password 'YourStrongPassword123!'
python manage.py seed_demo
```

3. **准备前端环境**（Node.js 20+）：

```bash
cd frontend
npm ci
cd ..
```

4. **一键启动本地全栈服务**（Django + Vite + MCP）：

```bash
./dev.sh start
```

## 分支与提交规范

推荐使用 [Conventional Commits](https://www.conventionalcommits.org/) 风格编写 Commit Message：

- `feat:` 新功能
- `fix:` Bug 修复
- `docs:` 文档与示例说明更新
- `test:` 补充或修正测试用例
- `refactor:` 代码重构（不改变外部行为）
- `chore:` 构建、CI、依赖或工程配置维护

## 代码与排版规范

### 后端（Django & MCP）
- 模型变更必须附带对应的迁移文件，且 `makemigrations --check --dry-run` 无漂移；
- 保留单用户模式兼容性（`SINGLE_USER_MODE=true` / `MAX_USERS=1`），不要硬编码个人用户名或私有地址；
- 所有内置示例题目与思维导图节点必须通过 LaTeX 质量检查：
  - 公式定界符 `$` 成对闭合，首尾无多余空格（如 `$x$`）；
  - 填空下划线置于 `$...$` 外部（如 `$f(x) =$ ________`）；
  - 使用原始字符串 `r"..."` 避免 `\f`、`\t` 等控制字符转义损坏；
  - 思维导图节点内避免裸写上下标或方程。

### 前端（Vue 3 + TypeScript + TailwindCSS）
- 遵循 [`frontend/DESIGN_SYSTEM.md`](frontend/DESIGN_SYSTEM.md) 视觉规范；
- 统一使用 `apple-gray-*` 或 `black/[0.0x]` 灰阶 Token，禁止混用默认 `slate`/`gray`/`zinc`/`neutral`；
- 禁止直接调用浏览器原生 `alert()` / `confirm()` / `prompt()`，请使用 `useFeedback()`。

## 提交 PR 前必检清单

请确保以下命令全部通过：

```bash
# 后端：迁移一致性、系统检查与全量测试
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py test --noinput

# 前端：单元测试、样式守卫与类型检查构建
cd frontend
npm test
npm run check:style
npm run build
cd ..

# Docker Compose 配置校验（如本地已安装 Docker）
docker compose config --quiet
```

## 开源协议声明

向本仓库提交的任何贡献均默认在 [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE) 协议下授权分发。
