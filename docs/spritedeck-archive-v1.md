# SpriteDeck `.spritedeck` 离线卡带包跨端互通格式规范（`spritedeck-cartridge/v1`）

> **文档状态**：正式冻结契约（v1.0）
> **协议标识**：`spritedeck-cartridge/v1`
> **归档格式**：`spritedeck-archive`（基于标准 ZIP 容器）
> **适用范围**：轻灵题库 SpriteDeck 多用户服务端（`server/`）、单用户开源部署版（`oss/`）及第三方兼容导入/导出工具

---

## 1. 规范概述与定位

`.spritedeck` 是轻灵题库 SpriteDeck 定义的开放式、自包含、去敏感化的离线知识卡带归档格式，用于将一套**不可变卡带版本快照（`CartridgeRelease`）**及其依赖的去重媒体资源打包为单一可分发的压缩文件。

### 1.1 设计目标

1. **多账号离线分享**：无需依赖公网在线口令或统一账号体系，即可通过网盘、即时通讯、邮件或本地介质在多名学习者之间流转完整题库、笔记与思维导图。
2. **个人全量备份与灾备迁移**：学习者可将原创卡带导出为带校验和的离线归档，在重装实例或迁移部署环境时无损恢复结构、公式（Markdown/LaTeX）与图片资产。
3. **`server/` 多用户版与 `oss/` 单用户版安全互通**：以稳定的 UUID 与内容寻址 SHA-256 为唯一跨端锚点，彻底解耦数据库自增主键（整数 `id`）、账号体系与本地存储路径，实现跨版本、跨部署形态的幂等导入与脱敏分发。
4. **隐私最小化与防盗发**：默认剥离私人错题记录、登录账号、邮箱、分享口令与服务器信息，并通过来源谱系字段区分原创与导入资产。

### 1.2 边界与非目标

- `.spritedeck` **不包含**个人错题本（`MistakeRecord`）、学习打卡日记（`StudyDailyLog`）、账户凭据或权限配置。
- `.spritedeck` 是**只读快照格式**，不支持在 ZIP 包内做增量补丁合并；版本更新通过发布并交换携带新 `release_uid` 与递增 `version` 的完整归档完成。
- 与平台内部数据库字段 `CartridgeRelease.manifest_json`（记录 `files` 与 `items` 摘要供站内快照校验）不同，离线包内的 `manifest.json` 面向跨实例传输，使用 `data_files`、`media_files` 与 `archive_checksum_sha256` 描述容器完整性。

---

## 2. 文件命名、MIME 类型与标准 ZIP 目录布局

### 2.1 文件扩展名与 MIME 类型

| 属性 | 标准值 | 说明 |
| --- | --- | --- |
| 文件扩展名 | `.spritedeck` | 统一小写；前端与上传接口按扩展名识别为归档包，严禁当作普通切图 ZIP 解包 |
| MIME 类型 | `application/vnd.spritedeck.cartridge+zip` | HTTP 下载响应 `Content-Type` 与协议协商使用 |
| 容器标准 | ZIP (UTF-8 文件名编码) | 推荐使用 ZIP64（仅在必要时启用）以兼容大包流式写入 |

### 2.2 文件命名规范

推荐导出文件名格式：

```text
<sanitized_title_or_slug>_v<version>[_light].spritedeck
```

- **字符清洗**：移除路径分隔符（`/`、`\`）、Windows/POSIX 保留非法字符（`<>:"|?*`）以及 ASCII 控制字符（`0x00`–`0x1F`），合并多余空白与下划线并截断至合理长度。
- **轻享包后缀**：当 `export_profile == "light"`（跳过原卷扫描图）时追加 `_light` 后缀；完整包（`full`）不加后缀。
- **HTTP 响应头**：服务端下载应同时输出 RFC 5987 编码的 `Content-Disposition`（提供安全 ASCII 回退名 `cartridge.spritedeck` 与 `filename*=UTF-8''...`），并附带：
  - `X-Archive-Checksum`: `<archive_checksum_sha256>`
  - `X-Archive-Profile`: `full` 或 `light`

示例：

```text
chem_principles_v1.2.0.spritedeck
chem_principles_v1.2.0_light.spritedeck
高等数学核心真题_v1.0.0.spritedeck
```

### 2.3 标准 ZIP 目录布局（严格白名单）

归档包内成员路径一律使用 POSIX 正斜杠（`/`），且**必须**命中以下白名单模式；任何未声明的隐藏文件（如 `__MACOSX/`、`.DS_Store`）、目录穿越路径或可执行文件在导入校验时一律拒绝。

```text
<package>.spritedeck
├── manifest.json                 # 必填：包元数据、文件清单、统计与整包校验和
├── data/
│   ├── chapters.json             # 必填：章节树（父 -> 子拓扑序）
│   ├── knowledge_points.json     # 必填：核心考点清单
│   ├── papers.json               # 必填：试卷清单
│   ├── questions.json            # 必填：题目快照清单
│   ├── notes.json                # 必填：学科笔记清单（含同包题目关联）
│   └── mindmaps.json             # 必填：脱敏思维导图清单
└── media/                        # 可选：按 SHA-256 前两位分片的内容寻址媒体仓
    └── <h[:2]>/
        └── <h><ext>              # 例：media/ab/ab12cd34...ef.png
```

媒体路径约束：

- `<h>` 为该媒体文件原始字节的 64 位小写十六进制 SHA-256 摘要；
- `<h[:2]>` 为 `<h>` 的前两个字符，用于避免单目录文件数量过多；
- `<ext>` 为规范化小写扩展名（`.jpeg` 统一规范化为 `.jpg`），允许白名单为 `.png`、`.jpg`、`.webp`、`.gif`、`.bmp`、`.tiff`。

---

## 3. 压缩与低内存流式策略

为兼顾云主机小内存环境（如 1.6 GiB RAM）的稳定性与传输效率，规范规定以下压缩、导出档位与上传阈值策略。

### 3.1 分类型压缩策略

| 成员类型 | 路径模式 | ZIP 压缩算法 | 原因 |
| --- | --- | --- | --- |
| 清单与结构化数据 | `manifest.json`、`data/*.json` | `ZIP_DEFLATED` | UTF-8 JSON 文本重复率高，压缩比通常达 60%–85% |
| 图片媒体文件 | `media/<h[:2]>/<h><ext>` | `ZIP_STORED` | PNG/JPEG/WebP 等图片本身已高度压缩，避免无效 CPU 消耗与二次膨胀，同时支持流式零缓冲读写 |

### 3.2 导出档位：`full` vs `light`

| 对比维度 | 完整离线包（`full`） | 轻享离线包（`light`） |
| --- | --- | --- |
| `export_profile` | `"full"` | `"light"` |
| `include_raw_images` | `true` | `false` |
| 原卷扫描图（`raw_image_sha256`） | 完整打包进 `media/` 并写入 SHA-256 | **跳过不打包**，所有题目 `raw_image_sha256` 置为 `null` |
| 题干示意图（`image_sha256`） | 打包 | 打包 |
| 答案配图（`answer_image_sha256`） | 打包 | 打包 |
| 笔记配图（`image_sha256`） | 打包 | 打包 |
| 结构化文本、公式、答案解析、导图 | 完整打包 | 完整打包 |
| 适用场景 | 全量备份、离线精校、原卷对照 | 社群快速分享、低带宽传输、移动端查看 |

> **估算接口约定**：导出前可基于数据库 `MediaBlob` 集合去重计算 `full` 与 `light` 的媒体数量、媒体字节数、估算总包体以及单独统计的 `raw_images`（数量与字节数），避免在实际打包前误触发超大文件下载。

### 3.3 低内存流式 I/O 与大包分片上传策略

1. **流式导出**：导出服务不得在内存中拼接整包 `BytesIO`，应将归档流式写入临时目录（如 `MEDIA_ROOT/cartridges/tmp_exports/`），先写临时文件再通过 `os.replace` 原子就位；HTTP 响应使用 `FileResponse` 分块输出，并在响应 `close()` 回调中自动清理临时文件（同时配套定期清理任务回收超过 2 小时的孤儿临时文件）。
2. **上传阈值与分片建议**：
   - **流式落盘阈值**：**10 MB**（服务端配置 `FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024`，超过 10 MB 的上传体自动落盘临时文件，避免进程内存峰值飙升）。
   - **单包直传 vs 分片上传**：客户端在文件大小 `<= 10 MB` 时走单次 `multipart/form-data` 直传校验接口；`> 10 MB` 时自动切换至分片上传协议。
   - **默认分片大小**：**8 MB**（`8 * 1024 * 1024` 字节）；服务端单分片上限建议 **16 MB**，最大分片数建议 **200 片**，以兼容反向代理默认请求体上限（如 Nginx `client_max_body_size 100M;`）。
   - **暂存会话管理**：上传暂存目录以正则校验后的 `staging_token` 隔离（如 `MEDIA_ROOT/cartridges/tmp_imports/<staging_token>/`），元数据持久化绑定 `user_id` 与 **30 分钟 TTL**（`1800` 秒）；失败、取消或超期超过 2 小时自动清理。
3. **媒体流式入仓**：导入端解压媒体时逐块（如 64 KiB）写入目标分片目录的临时文件，边写边计算 SHA-256，校验通过后再以 Pillow `verify()` 验真并读取宽高。若同哈希对象已存在于内容寻址仓（`MediaBlob`），直接删除临时文件实现零重复写盘；否则 `os.replace` 原子落盘。

---

## 4. `manifest.json` 完整字段定义与整包校验规则

### 4.1 顶层字段表

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `schema` | `string` | 是 | 固定为 `"spritedeck-cartridge/v1"` |
| `format` | `string` | 是 | 固定为 `"spritedeck-archive"` |
| `export_profile` | `"full" \| "light"` | 是 | 导出档位标识 |
| `include_raw_images` | `boolean` | 是 | 是否包含原卷扫描图（`full` 为 `true`，`light` 为 `false`） |
| `cartridge_uid` | `string` (UUID) | 是 | 逻辑源卡带 UID（若为转导包，优先取源卡带 `origin_uid`，否则取当前 `cartridge.uid`） |
| `release_uid` | `string` (UUID) | 是 | 逻辑源发版 UID（若为转导包，优先取源快照 `origin_release_uid`，否则取当前 `release.uid`） |
| `version` | `string` | 是 | 语义版本号（如 `"1.2.0"`，最长 32 字符） |
| `title` | `string` | 是 | 卡带标题（最长 120 字符） |
| `summary` | `string` | 是 | 卡带简介（无则为空字符串 `""`） |
| `subject_tag` | `string` | 是 | 标准化学科代号（小写，如 `"math2"`、`"chem803"`、`"cs408"`、`"english1"`、`"politics"`、`"custom"`） |
| `subject_name` | `string` | 是 | 学科展示名称（如 `"化工原理"`） |
| `cover_icon` | `string` | 是 | 封面图标或 Emoji（默认 `"🎴"`） |
| `cover_color` | `string` | 是 | 封面主题色（默认 `"#2563eb"`） |
| `allow_fork` | `boolean` | 是 | 是否允许接收方复刻/直接导入个人可编辑库（Mode B）及二次导出 |
| `author` | `string` | 是 | 对外署名；**默认 `""`（匿名脱敏）**，仅当导出者显式传入 `author_label` 时写入清洗后的纯文本（去控制字符，限 80 字符） |
| `changelog` | `string` | 是 | 当前版本更新日志（无则为空字符串 `""`） |
| `created_at` | `string` (ISO 8601) | 是 | 快照发布时间（带时区） |
| `stats` | `object` | 是 | 内容统计摘要对象（见 4.2） |
| `data_files` | `object` | 是 | 6 张数据文件的路径、SHA-256 与记录数索引（见 4.3） |
| `media_files` | `array` | 是 | 媒体文件清单，建议按 `sha256` 升序排列（见 4.4） |
| `archive_checksum_sha256` | `string` | 是 | 64 位小写十六进制整包规范化校验和（见 4.5） |

### 4.2 `stats` 对象字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `chapters_count` | `integer` | `chapters.json` 节点总数 |
| `knowledge_points_count` | `integer` | `knowledge_points.json` 考点总数 |
| `papers_count` | `integer` | `papers.json` 试卷总数 |
| `questions_count` | `integer` | `questions.json` 题目总数 |
| `notes_count` | `integer` | `notes.json` 笔记总数 |
| `mindmaps_count` | `integer` | `mindmaps.json` 导图总数 |
| `media_count` | `integer` | `media_files` 数组长度（实际打包的去重媒体数） |
| `media_total_bytes` | `integer` | `media_files` 所有项的 `size_bytes` 之和 |

### 4.3 `data_files` 对象结构

键名固定为 6 个：`chapters`、`knowledge_points`、`papers`、`questions`、`notes`、`mindmaps`。每项结构为：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `path` | `string` | 固定为 `"data/<key>.json"` |
| `sha256` | `string` | 该 JSON 文件原始 UTF-8 字节的 64 位小写十六进制 SHA-256 |
| `count` | `integer` | 该 JSON 顶层数组元素数量 |

### 4.4 `media_files` 数组元素结构

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `path` | `string` | ZIP 内路径，格式严格为 `"media/<sha256[:2]>/<sha256><ext>"` |
| `sha256` | `string` | 媒体文件原始字节的 64 位小写十六进制 SHA-256 |
| `ext` | `string` | 含前导点的小写规范扩展名（如 `".png"`、`".jpg"`） |
| `size_bytes` | `integer` | 未压缩原始字节数 |
| `width` | `integer` | 图片像素宽度（Pillow 读取；无则为 `0`） |
| `height` | `integer` | 图片像素高度（Pillow 读取；无则为 `0`） |

### 4.5 `manifest.json` 完整示例

```json
{
  "schema": "spritedeck-cartridge/v1",
  "format": "spritedeck-archive",
  "export_profile": "full",
  "include_raw_images": true,
  "cartridge_uid": "11111111-2222-4333-8444-555555555555",
  "release_uid": "66666666-7777-4888-8999-aaaaaaaaaaaa",
  "version": "1.2.0",
  "title": "化工原理高频考点示例卡带",
  "summary": "覆盖流体流动、传热与精馏单元操作的核心真题与思维导图。",
  "subject_tag": "chem803",
  "subject_name": "化工原理",
  "cover_icon": "⚗️",
  "cover_color": "#2563eb",
  "allow_fork": true,
  "author": "示例作者",
  "changelog": "补充同包笔记与真题关联。",
  "created_at": "2026-12-27T08:00:00+00:00",
  "stats": {
    "chapters_count": 2,
    "knowledge_points_count": 1,
    "papers_count": 1,
    "questions_count": 1,
    "notes_count": 1,
    "mindmaps_count": 1,
    "media_count": 2,
    "media_total_bytes": 184320
  },
  "data_files": {
    "chapters": {
      "path": "data/chapters.json",
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "count": 2
    },
    "knowledge_points": {
      "path": "data/knowledge_points.json",
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "count": 1
    },
    "papers": {
      "path": "data/papers.json",
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "count": 1
    },
    "questions": {
      "path": "data/questions.json",
      "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "count": 1
    },
    "notes": {
      "path": "data/notes.json",
      "sha256": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
      "count": 1
    },
    "mindmaps": {
      "path": "data/mindmaps.json",
      "sha256": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
      "count": 1
    }
  },
  "media_files": [
    {
      "path": "media/01/0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef.png",
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "ext": ".png",
      "size_bytes": 143360,
      "width": 1240,
      "height": 680
    },
    {
      "path": "media/89/89abcdef0123456789abcdef0123456789abcdef0123456789abcdef01234567.png",
      "sha256": "89abcdef0123456789abcdef0123456789abcdef0123456789abcdef01234567",
      "ext": ".png",
      "size_bytes": 40960,
      "width": 640,
      "height": 420
    }
  ],
  "archive_checksum_sha256": "9999999999999999999999999999999999999999999999999999999999999999"
}
```

### 4.6 `archive_checksum_sha256` 规范化 JSON 计算规则

整包校验和**仅对以下 8 个确定性核心字段**做规范化 JSON 序列化后计算 UTF-8 SHA-256（避免时间戳、署名、排版换行差异导致误判）：

- `schema`
- `cartridge_uid`
- `release_uid`
- `version`
- `export_profile`
- `allow_fork`
- `data_files`
- `media_files`

**规范化 JSON（Canonical JSON）规则**：
1. 递归对所有对象（JSON Object）的键名按 Unicode 码点升序排序；
2. 保留非 ASCII 字符原样输出（UTF-8，不转义为 `\uXXXX`）；
3. 冒号与逗号后不留任何多余空白（紧凑分隔符 `","` 与 `":"`）；
4. 保留数组原始顺序（导出端应确保 `media_files` 按 `sha256` 升序排列）。

#### Python 参考实现

```python
import hashlib
import json
from typing import Any


def canonical_json(data: Any) -> str:
    """生成确定性规范化 JSON 字符串（键排序、UTF-8 不转义、无多余空白）"""
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def compute_archive_checksum(manifest: dict[str, Any]) -> str:
    """计算 spritedeck-cartridge/v1 整包 SHA-256 校验和"""
    payload = {
        "schema": manifest["schema"],
        "cartridge_uid": manifest["cartridge_uid"],
        "release_uid": manifest["release_uid"],
        "version": manifest["version"],
        "export_profile": manifest["export_profile"],
        "allow_fork": bool(manifest["allow_fork"]),
        "data_files": manifest["data_files"],
        "media_files": manifest["media_files"],
    }
    encoded = canonical_json(payload).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
```

#### TypeScript 参考实现

```typescript
function sortKeysDeep(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(sortKeysDeep);
  }
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    const sorted: Record<string, unknown> = {};
    for (const key of Object.keys(record).sort()) {
      sorted[key] = sortKeysDeep(record[key]);
    }
    return sorted;
  }
  return value;
}

export function canonicalJson(data: unknown): string {
  // JSON.stringify 默认不插入多余空白，且不将中文转义为 \uXXXX
  return JSON.stringify(sortKeysDeep(data));
}

export async function computeArchiveChecksum(
  manifest: Record<string, unknown>
): Promise<string> {
  const payload = {
    schema: manifest.schema,
    cartridge_uid: manifest.cartridge_uid,
    release_uid: manifest.release_uid,
    version: manifest.version,
    export_profile: manifest.export_profile,
    allow_fork: Boolean(manifest.allow_fork),
    data_files: manifest.data_files,
    media_files: manifest.media_files,
  };
  const bytes = new TextEncoder().encode(canonicalJson(payload));
  const digestBuffer = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digestBuffer))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}
```

> **跨语言兼容性提示**：若 `manifest` 内存在浮点数，双方应避免引入不必要的浮点值；当前 8 个核心字段仅含字符串、布尔值与非负整数，在 Python `json.dumps` 与 JavaScript `JSON.stringify` 下可实现逐字节一致。

---

## 5. 六张 `data/*.json` Schema 详表与示例

6 个数据文件的顶层结构**均为 JSON 数组**（若某类数据为空则导出为 `[]`）。所有对象间引用一律使用 UUID 字符串或媒体 SHA-256 字符串，严禁出现数据库自增整数 `id`。

### 5.1 `data/chapters.json`（章节树）

**拓扑排序约束**：导出端**必须**保证数组严格遵循 **父 -> 子拓扑序**（若某节点 `parent_uid != null`，其父节点必须出现在数组更靠前的位置，且内置防环保护）。同层按 `(order, id)` 排序。

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `uid` | `string` (UUID) | 否 | 章节稳定标识（对应 `CartridgeReleaseChapter.source_uid`） |
| `parent_uid` | `string` (UUID) | 是 | 父章节 `uid`；根章节为 `null` |
| `name` | `string` | 否 | 章节名称（最长 100 字符） |
| `order` | `integer` | 否 | 同级显示排序值（≥ 0） |

示例：

```json
[
  {
    "uid": "10000000-0000-4000-8000-000000000001",
    "parent_uid": null,
    "name": "第一章 流体流动",
    "order": 1
  },
  {
    "uid": "10000000-0000-4000-8000-000000000002",
    "parent_uid": "10000000-0000-4000-8000-000000000001",
    "name": "1.3 流体流动的基本方程",
    "order": 3
  }
]
```

### 5.2 `data/knowledge_points.json`（核心考点）

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `uid` | `string` (UUID) | 否 | 考点稳定标识（对应 `CartridgeReleaseKnowledgePoint.source_uid`） |
| `chapter_uid` | `string` (UUID) | 否 | 所属章节 `uid`（必须存在于 `chapters.json`） |
| `name` | `string` | 否 | 考点名称（最长 120 字符） |
| `importance` | `integer` | 否 | 重要程度（默认 `3`） |
| `frequency` | `integer` | 否 | 卡带内统计考频（≥ 0） |
| `examiner_style` | `string` | 否 | 命题风格与陷阱分析（支持 Markdown/LaTeX，无则为 `""`） |
| `core_formulas` | `string` | 否 | 核心公式与结论（支持 Markdown/LaTeX，无则为 `""`） |
| `summary_notes` | `string` | 否 | 知识点突破笔记（无则为 `""`） |

示例：

```json
[
  {
    "uid": "20000000-0000-4000-8000-000000000001",
    "chapter_uid": "10000000-0000-4000-8000-000000000002",
    "name": "柏努利方程与压头损失",
    "importance": 5,
    "frequency": 12,
    "examiner_style": "常与离心泵特性曲线联合考查截面选取与基准面确定。",
    "core_formulas": "$$z_1 + \\frac{p_1}{\\rho g} + \\frac{u_1^2}{2g} + H_e = z_2 + \\frac{p_2}{\\rho g} + \\frac{u_2^2}{2g} + \\sum h_f$$",
    "summary_notes": "注意区分表压与绝压，以及动能修正因子在层流与湍流下的取值差异。"
  }
]
```

### 5.3 `data/papers.json`（试卷清单）

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `uid` | `string` (UUID) | 否 | 试卷稳定标识（对应 `CartridgeReleasePaper.source_uid`） |
| `category_uid` | `string` (UUID) | 否 | 所属试卷类别稳定标识（用于多卷聚合） |
| `category_name` | `string` | 否 | 试卷类别名称（最长 100 字符，如 `"示例院校真题"`） |
| `sequence` | `string` | 否 | 卷次标识（最长 20 字符，如 `"2024年"`） |
| `order` | `integer` | 否 | 包内排序序号（≥ 0） |

示例：

```json
[
  {
    "uid": "30000000-0000-4000-8000-000000000001",
    "category_uid": "31000000-0000-4000-8000-000000000001",
    "category_name": "示例真题汇编",
    "sequence": "2024年",
    "order": 0
  }
]
```

### 5.4 `data/questions.json`（题目快照）

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `uid` | `string` (UUID) | 否 | 题目稳定标识（对应 `CartridgeReleaseQuestion.source_uid`） |
| `paper_uid` | `string` (UUID) | 是 | 所属试卷 `uid`；无则为 `null` |
| `chapter_uid` | `string` (UUID) | 是 | 归属章节 `uid`；无则为 `null` |
| `knowledge_point_uids` | `string[]` | 否 | 关联考点 `uid` 数组（仅限同包内考点） |
| `year` | `integer` | 是 | 年份（如 `2024`） |
| `source` | `string` | 否 | 题目来源说明（最长 100 字符） |
| `question_type` | `string` | 否 | 题型代码（如 `CHOICE`、`SINGLE`、`MULTIPLE`、`FILL_BLANK`、`TRUE_FALSE_CORRECTION`、`SHORT_ANSWER`、`CALCULATION`、`PROOF`、`COMPREHENSIVE`、`CLOZE`、`READING_A` 或学科自定义代码） |
| `question_type_display` | `string` | 否 | 题型展示名称（如 `"计算解答题"`） |
| `question_number` | `string` | 否 | 题号（最长 30 字符，如 `"1"`） |
| `page` | `integer` | 是 | 原卷页码 |
| `score` | `string \| number` | 否 | 分值（建议按十进制字符串或数字存储，精度 1 位小数，如 `"10.0"` 或 `10.0`） |
| `difficulty` | `integer` | 否 | 难度评级（`1`–`5`，默认 `3`） |
| `truncation_type` | `string` | 否 | 跨页截断标注：`NONE`、`BOTTOM`、`TOP`、`BOTH` |
| `content` | `string` | 否 | 题干 Markdown / LaTeX 正文 |
| `options` | `object` | 否 | 选择题选项字典（如 `{"A": "...", "B": "..."}`；无则为 `{}`） |
| `sub_questions` | `array` | 否 | 大题小问拆解数组（无则为 `[]`） |
| `answer` | `string` | 否 | 参考答案 |
| `analysis` | `string` | 否 | 标准解析 |
| `trap_analysis` | `string` | 否 | 易错陷阱警示 |
| `raw_image_sha256` | `string` | 是 | 原卷扫描图媒体 SHA-256（**轻享包 `light` 必须为 `null`**） |
| `image_sha256` | `string` | 是 | 题干示意图媒体 SHA-256；无则为 `null` |
| `answer_image_sha256` | `string` | 是 | 答案配图媒体 SHA-256；无则为 `null` |

示例：

```json
[
  {
    "uid": "40000000-0000-4000-8000-000000000001",
    "paper_uid": "30000000-0000-4000-8000-000000000001",
    "chapter_uid": "10000000-0000-4000-8000-000000000002",
    "knowledge_point_uids": ["20000000-0000-4000-8000-000000000001"],
    "year": 2024,
    "source": "示例真题",
    "question_type": "CALCULATION",
    "question_type_display": "计算解答题",
    "question_number": "1",
    "page": 1,
    "score": "15.0",
    "difficulty": 3,
    "truncation_type": "NONE",
    "content": "某水平管路内径 $d = 50\\,\\mathrm{mm}$，输送密度 $\\rho = 1000\\,\\mathrm{kg/m^3}$ 的清水，求截面间的压降。",
    "options": {},
    "sub_questions": [
      {
        "label": "(1)",
        "content": "计算雷诺数 $Re$ 并判断流型。"
      }
    ],
    "answer": "流型为湍流。",
    "analysis": "代入 $Re = \\frac{du\\rho}{\\mu}$ 判定。",
    "trap_analysis": "切勿将管径单位毫米直接代入国际单位制公式。",
    "raw_image_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "image_sha256": "89abcdef0123456789abcdef0123456789abcdef0123456789abcdef01234567",
    "answer_image_sha256": null
  }
]
```

### 5.5 `data/notes.json`（学科笔记，含同包题目关联）

**同包关联红线**：`related_question_uids` **仅允许**包含同时存在于本包 `questions.json` 中的题目 `uid`（即 `CartridgeReleaseNote.related_questions` 快照关联）。包外个人题与私人错题（`related_mistakes`）一律在发版与导出阶段剥离。

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `uid` | `string` (UUID) | 否 | 笔记稳定标识（对应 `CartridgeReleaseNote.source_uid`） |
| `chapter_uid` | `string` (UUID) | 是 | 归属章节 `uid`；无则为 `null` |
| `knowledge_point_uids` | `string[]` | 否 | 关联同包考点 `uid` 数组 |
| `related_question_uids` | `string[]` | 否 | 关联**同包**题目 `uid` 数组（升序去重，用于挂载态题↔笔记双向联动与复刻重绑） |
| `title` | `string` | 否 | 笔记标题（最长 150 字符） |
| `note_type` | `string` | 否 | 笔记形式：`ARTICLE`（专题文章）或 `TIP`（快速小贴士） |
| `spark_type` | `string` | 否 | 灵感类型：`INTUITION`、`ANALOGY`、`MNEMONIC`、`TRICK`、`EUREKA`、`QUESTION` |
| `content` | `string` | 否 | 笔记正文（Markdown / LaTeX） |
| `image_sha256` | `string` | 是 | 笔记配图媒体 SHA-256；无则为 `null` |

示例：

```json
[
  {
    "uid": "50000000-0000-4000-8000-000000000001",
    "chapter_uid": "10000000-0000-4000-8000-000000000002",
    "knowledge_point_uids": ["20000000-0000-4000-8000-000000000001"],
    "related_question_uids": ["40000000-0000-4000-8000-000000000001"],
    "title": "柏努利方程基准面选取心法",
    "note_type": "TIP",
    "spark_type": "INTUITION",
    "content": "优先选低处截面作为基准水平面，可使至少一项势能为零，减少符号错误。",
    "image_sha256": null
  }
]
```

> **导入与复刻重绑行为**：
> - 在 `mount_cartridge` 模式下，依据 `related_question_uids` 重建 `CartridgeReleaseNote.related_questions` M2M；题卡详情页的「关联笔记」即可直接展示同包绑定笔记。
> - 在 `import_personal`（或用户单篇复刻 `fork_release_note`）模式下，在所有题目落盘后，优先匹配个人库中 `uid == source_uid` 或 `forked_from_uid == source_uid` 的 `ExamQuestion` 写入 `related_questions`；若个人库不存在对应题目，可回退绑定 `related_cartridge_questions` 快照引用（拔卡后仍保留关联）。

### 5.6 `data/mindmaps.json`（脱敏思维导图）

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `uid` | `string` (UUID) | 否 | 导图稳定标识（对应 `CartridgeReleaseMindMap.source_uid`） |
| `title` | `string` | 否 | 导图标题（最长 120 字符） |
| `description` | `string` | 否 | 导图说明（无则为 `""`） |
| `structure_data` | `object` | 否 | **已完成隐私脱敏**的导图节点树 JSON 对象 |

**`structure_data` 脱敏与 `source_kp_uid` 规约**：
- 导出端与导入端必须**双重执行** `sanitize_mindmap_structure` 递归清洗；
- 对于 `data.node_type == "knowledge_point"` 的考点节点：
  - **移除**源实例私有数据库主键 `data.db_id`（严禁泄漏本地主键）；
  - **保留/注入** `data.source_kp_uid`（对应 `knowledge_points.json` 中的 `uid` 字符串）；
- 个人库复刻（`import_personal` 或 `fork_release_mindmap`）时，调用 `remap_mindmap_kp_ids` 按 `source_kp_uid` 匹配用户个人库中的 `KnowledgePoint.uid` 或 `forked_from_uid`，自动回填目标实例自己的 `data.db_id`。

示例：

```json
[
  {
    "uid": "60000000-0000-4000-8000-000000000001",
    "title": "流体流动核心脉络",
    "description": "按基础指标、水力机理、方程应用与避坑梳理。",
    "structure_data": {
      "data": {
        "text": "流体流动"
      },
      "children": [
        {
          "data": {
            "text": "柏努利方程与压头损失",
            "node_type": "knowledge_point",
            "source_kp_uid": "20000000-0000-4000-8000-000000000001"
          },
          "children": []
        }
      ]
    }
  }
]
```

---

## 6. 信息安全、脱敏红线与导入端防御要求

### 6.1 导出端脱敏红线与禁导字段清单

任何兼容 `spritedeck-cartridge/v1` 的导出实现，**严禁**将以下信息写入 `manifest.json`、`data/*.json` 或打包进 `media/`：

| 类别 | 严禁导出的字段 / 对象 | 处理方式 |
| --- | --- | --- |
| 数据库内部主键 | 所有模型的自增整数 `id`、导图节点 `data.db_id` | 一律剔除，改用 `uid` / `source_kp_uid` |
| 用户与身份隐私 | `owner.username`、`email`、`user_id`、手机号、密码哈希、Token | 一律剔除；`manifest.author` 默认 `""`（匿名） |
| 站点与运维信息 | 服务器域名、内网 IP、绝对文件路径、环境变量 | 一律剔除；媒体仅记录包内相对路径 |
| 分发与权限控制 | `CartridgeShareCode`（分享口令/兑换码）、使用记录 | 一律剔除 |
| 个人学习隐私 | `MistakeRecord`（私人错题）、`StudyDailyLog`（学习日记） | 一律剔除，且禁止将私人错题配图带入 `media/` |
| 笔记私有外键 | `SubjectSpark.related_mistakes`、包外题目引用 | 一律剔除，仅保留同包 `related_question_uids` |
| 导图私人错题角标 | `mistake_ids`、`mistake_count`、`unresolved_count`、`zero_star_count`、`starred_count` | 递归 `pop` 剥离 |
| 导图错题标签 | `data.tag` 数组中以 `🔴` / `🟢` 开头或含 `待攻克`、`已攻克`、`错题` 的项 | 过滤移除；若数组变空则连同 `tag` 键一并删除 |

**默认匿名署名规则**：
- 导出接口可选接受用户主动填写的 `author_label`；
- 未填写或留空时，`manifest.author` 必须输出为空字符串 `""`，严禁默认回退填充登录用户名 `owner.username`；
- 填写时必须剔除控制字符并截断至最长 80 字符。

### 6.2 导入端纵深安全防御清单

所有 `.spritedeck` 解析与入库入口必须将外来归档视为**不可信输入**，严格执行以下检查：

1. **包体与解压炸弹防护**：

   | 防护项 | 硬性上限常量 | 说明 |
   | --- | --- | --- |
   | 压缩包总大小 | `MAX_ARCHIVE_BYTES = 500 MiB` | `500 * 1024 * 1024` 字节 |
   | 解压后累计总大小 | `MAX_UNCOMPRESSED_BYTES = 600 MiB` | `600 * 1024 * 1024` 字节（按实际读取流式累计，不轻信 ZIP header 声明值） |
   | ZIP 成员数量上限 | `MAX_ZIP_ENTRIES = 10,000` | 防止海量空文件耗尽 inode / 内存 |
   | 单个 JSON 成员上限 | `MAX_JSON_ENTRY_BYTES = 50 MiB` | `50 * 1024 * 1024` 字节 |
   | 单个媒体成员上限 | `MAX_MEDIA_ENTRY_BYTES = 25 MiB` | `25 * 1024 * 1024` 字节 |

2. **路径穿越（Zip-Slip）与成员类型防御**：
   - 严禁成员名包含 `..`、反斜杠 `\`、空字节 `\x00`、盘符或以 `/` 开头；
   - 严禁成员重复（同名成员出现两次直接拒绝）；
   - 检测并拒绝所有**符号链接（Symlink）**：若 `(info.external_attr >> 16) & 0o170000 == 0o120000`，立即抛错拒收；
   - 忽略或拒绝非白名单成员（仅允许 `manifest.json`、6 个 `data/*.json` 及 `manifest.media_files` 声明的 `media/<h[:2]>/<h><ext>`）。
3. **媒体真伪校验（Pillow 位图魔数验真 + 静态 SVG 安全校验）**：
   - 禁止仅凭扩展名放行媒体；
   - 位图文件（`JPEG`/`PNG`/`GIF`/`WEBP`/`BMP`/`TIFF`）必须使用 Pillow 打开解压流执行 `Image.verify()` 验真并校验真实格式属于允许集合，同时重新打开读取真实 `width`、`height`；
   - 静态矢量图（`.svg`）限额 10 MiB，须通过 UTF-8 + XML 解析校验：根节点必须为 `<svg>`，禁止 `<!ENTITY>` / `<!ELEMENT>` / `<!ATTLIST>` 及内部 DTD 子集（防 XXE / Billion Laughs），禁止 `<script>` / `<foreignObject>` / `<iframe>` / 动画与嵌入标签、所有 `on*` 事件属性、危险/外链 URI（`javascript:`、`vbscript:`、`data:text/html`、`http(s)://`、`//`）以及危险 CSS（`@import`、`expression(` 等）；
   - 将 HTML 或 SVG 伪装为 `.png` 等位图后缀时仍会被 Pillow 验真拒绝，损坏文件会立即删除临时文件。
4. **三级 SHA-256 完整性校验**：
   - **逐 JSON 校验**：读取每个 `data/<key>.json` 的原始字节并校验 SHA-256 与数组长度是否与 `manifest.data_files[key]` 一致；
   - **逐媒体校验**：流式解压每个媒体文件并校验 SHA-256、字节数及路径前缀 `<h[:2]>/<h>` 是否与 `manifest.media_files` 一致；
   - **整包校验**：按 4.6 规范重新计算 `archive_checksum_sha256` 并与 `manifest.archive_checksum_sha256` 做等值比对；任一不一致即视为篡改或损坏并终止导入。
5. **跨用户暂存隔离**：
   - 暂存目录的 `staging_token`（或 MCP `upload://<ticket>/<file_id>`）严格校验格式防路径穿越；
   - 读取、追加分片、合并、校验预览、提交导入与删除暂存时，必须校验调用者 `user_id` 与暂存会话归属权一致，越权一律返回 `403` / `PermissionError`。
6. **导入端二次脱敏**：
   - 即使对方声明来源可信，导入端在落盘 `CartridgeReleaseMindMap` 与 `MindMap` 前仍应再次执行 `sanitize_mindmap_structure`，防止恶意构造的导图注入脏 `db_id` 或错题统计字段。
7. **权限与导出控制**：
   - `can_export_cartridge(user, cartridge)` 遵循最小权限原则：未认证或无 `latest_release` 一律拒绝；超级管理员或 `origin_type == "AUTHORED"` 且本人拥有者允许导出；其余已授权访问者必须满足 `cartridge.allow_fork == True`。

---

## 7. 跨实例与多跳流转谱系规则

为支持「作者 A → 用户 B → 用户 C」以及「`server/` 多用户实例 ↔ `oss/` 单用户实例」的多跳流转与幂等升级，规范定义了统一的来源谱系模型。

### 7.1 谱系标识字段

| 所在模型 | 字段 | 语义 |
| --- | --- | --- |
| `Cartridge` | `origin_type` | `"AUTHORED"`（本地原创）或 `"IMPORTED"`（离线包导入） |
| `Cartridge` | `origin_uid` | 外部源卡带 UUID（原创为空，导入时写入 `manifest.cartridge_uid`） |
| `Cartridge` | `origin_author_label` | 外部作者署名（导入时写入 `manifest.author`，最长 80 字符） |
| `CartridgeRelease` | `origin_release_uid` | 外部源发版 UUID（原创为空，导入时写入 `manifest.release_uid`） |
| `Chapter` / `KnowledgePoint` / `ExamPaper` / `ExamQuestion` / `SubjectSpark` / `MindMap` | `forked_from_uid` | 个人库复刻对象的源对象 UUID |

### 7.2 防同站多用户 UID 冲突约束

假设在同一 `server/` 实例上，用户 B 和用户 C 同时导入了用户 A 导出的同一份 `.spritedeck` 包（`cartridge_uid = U_A`）：

- 若直接以全局唯一键 `Cartridge.uid = U_A` 建卡，将导致第二个用户发生主键/唯一约束冲突；
- 若为每个导入用户分配独立的新 `Cartridge.uid`（本地 UUID），同时把源标识存入 `origin_uid = U_A`，并建立**条件唯一约束**：

```text
UNIQUE (owner, origin_uid) WHERE origin_type = 'IMPORTED' AND origin_uid IS NOT NULL
```

这样即可同时满足：
1. 用户 B 与用户 C 各自拥有物理隔离的导入卡带与槽位，互不影响；
2. 同一用户重复导入同一源卡带的新版 `.spritedeck` 时，能够精准识别同源关系并执行版本升级；
3. 当用户 B 在 `allow_fork = true` 前提下将导入卡带再次导出（多跳流转给用户 C）时，导出端优先取 `cartridge.origin_uid` 作为 `manifest.cartridge_uid`、取 `release.origin_release_uid` 作为 `manifest.release_uid`，从而保证用户 C 导入时仍能正确识别原始谱系，避免重复分叉。

### 7.3 导入模式 A：`mount_cartridge`（只读挂载）

默认推荐模式，适合日常刷题、插拔切换与接收作者后续新版离线包。

1. **隔离与防盗发**：
   - 按 `(owner=user, origin_type="IMPORTED", origin_uid=manifest.cartridge_uid)` 查找或创建卡带；
   - **强制**设置 `visibility = "PRIVATE"` 与 `origin_type = "IMPORTED"`；
   - 服务端拦截对 `origin_type == "IMPORTED"` 卡带的所有作者级写操作（编辑配方、发版、生成分享口令 `CartridgeShareCode`），一律返回 `403 Forbidden`，防止将他人离线包冒充原创重新上架或发口令盗发；
   - 我的创作列表（`authored`）仅展示 `origin_type == "AUTHORED"` 的卡带。
2. **版本幂等与自动升级**：
   - 若目标隔离卡带下已存在 `version == manifest.version` 或 `origin_release_uid == manifest.release_uid` 的快照，则不重复写入，返回 `action: "already_exists"`、`idempotent: true`（若 `auto_mount=true` 则确保槽位存在且 `is_mounted=True`）；
   - 否则新建不可变快照 6 表（含 `CartridgeReleaseNote.related_questions` 与导图二次脱敏），更新 `cartridge.latest_release`，为该用户创建或自动升级 `UserCartridgeInstall` 槽位（返回 `action: "installed"` 或 `"upgraded"`）。

### 7.4 导入模式 B：`import_personal`（导入个人可编辑库）

适合将允许复刻的离线包直接沉淀为本地可编辑的学科、章节、考点、试卷、笔记与导图。

1. **`allow_fork` 硬约束**：
   - 导入端**必须**校验 `manifest.allow_fork == true`；若为 `false`，在校验预览阶段标记 `can_import_personal = false` 并给出禁用原因，在提交阶段直接抛 `PermissionError`（HTTP `403`）拦截。
2. **幂等落盘策略**：
   - 复用 `fork_service` 公共函数（`ensure_user_subject`、`ensure_user_chapter_and_kps`、`copy_blob_to_field`、`build_unique_paper_sequence`、`remap_mindmap_kp_ids`）；
   - 按 `uid` / `forked_from_uid` 检测并跳过个人库中已存在的试卷、题目、笔记与导图，返回 `created` 与 `skipped_duplicates` 统计；
   - 全部题目落盘完成后统一重建笔记 ↔ 题目（`related_questions`）关联；
   - 导图落盘前按个人库考点 `uid` / `forked_from_uid` 映射回填 `data.db_id`。

### 7.5 预览阶段状态判定

校验预览（`inspect_spritedeck_archive`）建议向前端返回：

- `schema` / `export_profile` / `include_raw_images` / `checksum_sha256`（验证通过）；
- `cartridge_uid` / `release_uid` / `version` / `title` / `summary` / `subject_tag` / `subject_name` / `author` / `allow_fork` / `stats`；
- 同源对比状态：全新导入、可升级（展示现有版本 → 包内版本）或同版本已存在；
- `can_import_personal` 与不可用原因文案；
- 精简目录预览（试卷列表、笔记列表、导图列表）。

---

## 8. 面向下一轮 `oss/` 单用户开源部署版对接实施对照表

单用户开源部署版（`oss/`）通常不具备多用户广场、分享口令或复杂的跨账号隔离需求，但为实现与 `server/` 多用户版双向无损互通 `.spritedeck`（`spritedeck-cartridge/v1`），建议在下一轮迭代中补齐以下最小对齐点：

| 层次 | 对齐模块 / 能力 | `server/` 多用户版现状 | `oss/` 单用户版需补齐的最小改动 | 优先级 |
| --- | --- | --- | --- | --- |
| **数据模型** | 业务对象稳定 UID | `Subject` / `Chapter` / `KnowledgePoint` / `MindMap` / `ExamPaperCategory` / `ExamPaper` / `ExamQuestion` / `SubjectSpark` 均具备 `uid`（UUID）与 `forked_from_uid` | 确保上述核心模型全部具备 `uid` 与 `forked_from_uid`（迁移补齐存量 UUID） | P0 |
| **数据模型** | 媒体内容寻址仓 `MediaBlob` | 独立 `MediaBlob` 表 + `MEDIA_ROOT/cartridges/blobs/<h[:2]>/<h><ext>` | 复用同结构 `MediaBlob` 表与分片路径规则，避免重复拷贝媒体 | P0 |
| **数据模型** | 卡带与快照谱系字段 | `Cartridge`（`origin_type`, `origin_uid`, `origin_author_label` + 条件唯一约束）、`CartridgeRelease`（`origin_release_uid`）、`CartridgeReleaseNote.related_questions` M2M | 若 `oss/` 仅采用直导个人库（Mode B），可仅记录导入日志表；若支持只读挂载（Mode A），同步引入轻量快照 6 表与上述谱系字段 | P0（Mode A）/ P1（Mode B） |
| **核心服务** | 媒体归档与验真 `blob_service` | SHA-256 流式计算、硬链接零拷贝、Pillow 验真、路径穿越防护 | 直接复用，保持 `MEDIA_ROOT` 越界检查与 `.jpeg -> .jpg` 规范化 | P0 |
| **核心服务** | 导图脱敏与重绑 | `sanitize_mindmap_structure`（剥离错题角标/字段、注入 `source_kp_uid`）与 `remap_mindmap_kp_ids` | 完全复用，导出时务必剔除 `data.db_id` | P0 |
| **核心服务** | 归档引擎 `archive_service` | 流式 `ZIP_DEFLATED`/`ZIP_STORED` 读写、`full`/`light` 档位、`canonical_json` 校验和、安全防御常量、`mount_cartridge` + `import_personal` | 完全复用，单用户下 `owner` 默认指向本地唯一用户；强制校验 `allow_fork` 与匿名默认署名 | P0 |
| **核心服务** | 分片暂存 `archive_staging_service` | 8 MB 分片、10 MB 落盘阈值、30 分钟 TTL、2 小时清理 | 复用（可简化多用户归属校验为单用户鉴权，仍保留 token 正则防穿越） | P1 |
| **HTTP API** | 导出与导入路由 | `GET /cartridges/<id>/export-estimate/`、`GET /cartridges/<id>/export/`、`POST /cartridges/import/inspect/`、`POST /cartridges/import/upload/{init,<token>/chunk/,<token>/complete/}`、`DELETE /cartridges/import/upload/<token>/`、`POST /cartridges/import/commit/` | 保持与 `server/` 相同的路由路径与 JSON 契约，便于同一套前端组件与外部工具无感对接 | P0 |
| **运行时配置** | 大文件与反向代理阈值 | `FILE_UPLOAD_MAX_MEMORY_SIZE = 10 MiB`、`client_max_body_size 100M` | 同步写入 `oss/` Django `settings.py` 与默认 `nginx.conf` / Docker 编排 | P0 |
| **前端 UI** | 纯函数工具与单测 | `cartridgeArchive.ts`（分片规划、RFC 5987 文件名解析、扩展名校验、字节格式化） | 直接复用（零 DOM 依赖） | P1 |
| **前端 UI** | 导出 / 导入弹窗与交互 | `CartridgeExportModal.vue`（版本、完整/轻享、估算体积、可选署名）、`CartridgeImportModal.vue`（拖拽、8 MB 分片进度、取消清理、SHA-256 预览、双模式单选） | 直接复用，根据单用户能力隐藏「口令管理」与「卡带广场可见性」等仅多用户选项 | P1 |
| **合规门禁** | 脱敏与兼容性测试 | 导出包全字段脱敏扫描、Zip-Slip/Symlink/损坏媒体拒收、双模式幂等与同包笔记↔题目关联往返测试 | 用本规范第 4–6 节构造互通回归用例，验证 `server/ 导出 -> oss/ 导入` 与 `oss/ 导出 -> server/ 导入` 双向校验和一致 | P0 |

---

## 附录 A：快速自检清单（实现方参考）

- [ ] ZIP 成员全部命中 `manifest.json`、`data/*.json`（6 张）与 `media/<h[:2]>/<h><ext>` 白名单。
- [ ] `manifest.json` 与 `data/*.json` 采用 `ZIP_DEFLATED`；`media/*` 采用 `ZIP_STORED`。
- [ ] `chapters.json` 满足父 → 子拓扑序且无环。
- [ ] `light` 档位下所有题目 `raw_image_sha256` 为 `null`，且 `media/` 不含仅被 `raw_image` 引用的文件。
- [ ] `notes.json` 的 `related_question_uids` 仅引用同包 `questions.json` 中存在的 `uid`。
- [ ] `mindmaps.json` 已递归剔除 `data.db_id`、私人错题计数、错题 ID 与错题标签角标，并在考点节点写入 `source_kp_uid`。
- [ ] `manifest.author` 默认为空字符串 `""`，未显式传署名时不含用户名或邮箱。
- [ ] `archive_checksum_sha256` 严格按 8 个核心字段与 Canonical JSON 规则计算，Python 与 TypeScript 输出一致。
- [ ] 导入端完整执行大小上限、成员数上限、Zip-Slip、Symlink、重复成员、Pillow `verify()` / 静态 SVG 防 XSS·XXE 校验与三级 SHA-256 校验。
- [ ] `mount_cartridge` 导入后强制标记 `origin_type="IMPORTED"` 与 `visibility="PRIVATE"`，并拦截编辑/发版/口令生成；`import_personal` 严格校验 `allow_fork == true`。
