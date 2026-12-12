# Asset Manager

> **Asset catalog and publish browser for VFX pipelines** — one window, opened from inside Maya or Houdini, reading a PostgreSQL catalog. It knows which show / sequence / shot you are on because the launcher told it.
>
> **影视管线资产目录与发布浏览器** —— 同一扇窗口，在 Maya / Houdini 里打开，背后是 PostgreSQL 资产库；show / sequence / shot 由启动器传进来，它不需要你手填路径。

**One row per publish stream, not one row per asset.** `cache v004` and `script v006` are two rows of the same asset, each with its own version counter and its own status. Approving a row changes that stream only.

**一行一次发布，不是一行一个资产。** `cache v004` 与 `script v006` 是同一资产的两行，各有独立的版本计数与状态；批准哪一行，改的就是哪个流。

**Status / 状态：v2.2.0** — 2026-12-12 · 148 tests · PySide6 / PySide2 · SQLAlchemy 2.0 · PostgreSQL 16
状态：v2.2.0 · 2026-12-12 · 148 项测试 · PySide6 / PySide2 · SQLAlchemy 2.0 · PostgreSQL 16

## 快速开始 / Quick Start

```bash
# Project-local env, Python 3.11 (not shipped in the repo — see environment.yml)
# 项目内 env，Python 3.11（仓内不附带，重建见 environment.yml）
./env/bin/python -m pip install -e '.[dev]'

# GUI / 图形界面
./env/bin/python main.py

# Environment and database probe / 环境与数据库探针
./env/bin/python main.py --info
./env/bin/python main.py --version
```

> No path is hard-coded in the UI: the launcher injects `SHOW` / `SEQ` / `SHOT` / `PUBLISH_ROOT`, and the browser opens on that shot.
>
> 界面不写死任何路径：启动器注入 `SHOW` / `SEQ` / `SHOT` / `PUBLISH_ROOT`，浏览器直接落在那个镜头。

## 数据库 / Database

Connection comes from the environment — `AM_DB_HOST` / `AM_DB_PORT` / `AM_DB_NAME` / `AM_DB_USER` / `AM_DB_PASSWORD` (defaults: `localhost:5432`, database `asset_manager`).

连接参数取自环境变量 `AM_DB_HOST` / `AM_DB_PORT` / `AM_DB_NAME` / `AM_DB_USER` / `AM_DB_PASSWORD`（默认 `localhost:5432`，库名 `asset_manager`）。

Schema changes are **scripted, not Alembic**: each `scripts/migrate_*.py` takes `--status` / `--dry-run` / `--rollback`, dumps a `pg_dump` copy into `plan/` before touching data, and refuses to guess.

Schema 变更是**脚本迁移，不是 Alembic**：`scripts/migrate_*.py` 支持 `--status` / `--dry-run` / `--rollback`，动手前先 `pg_dump` 一份到 `plan/`，遇到无法判断的状态直接拒绝。

If the probe fails, the window still opens — over mock data — and says so with a red `MOCK DATA — <reason>` banner in the header. A silent fallback looks exactly like a working database, so this one is not silent.

探针失败时窗口照常打开，但走假数据，并在页头用红条 `MOCK DATA — <原因>` 标明。静默降级看起来和正常连着库一模一样，所以这里不允许静默。

## 在 DCC 里 / Inside a DCC

| Host | How it runs | Setup |
|:--|:--|:--|
| **Maya 2026** | in-process, PySide6; `userSetup.py` registers the **Asset Manager** menu | `scripts/maya/userSetup.py` |
| **Houdini 20.5** | in-process, PySide2 (no subprocess — the host only exists in this process); menu entry lives in the pipeline repo | menu entry, pipeline repo |
| **Nuke** | catalog writes go through the external `scripts/record_publish.py` CLI; Nuke's interpreter has no sqlalchemy | `scripts/record_publish.py --help` |

| 宿主 | 运行方式 | 安装 |
|:--|:--|:--|
| **Maya 2026** | 进程内，PySide6；`userSetup.py` 注册 **Asset Manager** 菜单 | `scripts/maya/userSetup.py` |
| **Houdini 20.5** | 进程内，PySide2（不拉子进程——宿主只存在于本进程）；菜单入口在管线仓 | 菜单入口，管线仓 |
| **Nuke** | 写库走外部 `scripts/record_publish.py` CLI；Nuke 解释器没有 sqlalchemy | `scripts/record_publish.py --help` |

Both hosts ship their own Python without sqlalchemy or psycopg2. Install `sqlalchemy>=2.0,<2.1` and `psycopg2-binary` into the host's **user** site-packages (Maya: `~/Library/Preferences/Autodesk/maya/<ver>/scripts/site-packages`; Houdini: `$HOUDINI_USER_PREF_DIR/scripts/site-packages`). `dal/database.py` puts those two directories on `sys.path` as a fallback, and the window says `MOCK DATA — <reason>` when the database still cannot be reached.

两个宿主都自带 Python，里面没有 sqlalchemy 也没有 psycopg2。把 `sqlalchemy>=2.0,<2.1` 与 `psycopg2-binary` 装进宿主的**用户** site-packages（Maya：`~/Library/Preferences/Autodesk/maya/<ver>/scripts/site-packages`；Houdini：`$HOUDINI_USER_PREF_DIR/scripts/site-packages`）。`dal/database.py` 会把这两个目录兜底加进 `sys.path`；仍连不上库时窗口显示 `MOCK DATA — <原因>`。

Inside a host the window title carries `— hosted in maya` / `— hosted in houdini`, and right-clicking an asset imports it into the current scene (Maya: USD Import; Houdini: a `/stage` LOP referencing the published USD).

在宿主里，窗口标题会带 `— hosted in maya` / `— hosted in houdini`；右键资产即可导入当前场景（Maya 走 USD Import；Houdini 在 `/stage` 下建引用已发布 USD 的 LOP）。

## 数据模型 / Data Model

`Show → Sequence → Shot → Asset → AssetVersion`, plus `Feedback` for review notes.

`Show → Sequence → Shot → Asset → AssetVersion`，另有 `Feedback` 承载反馈。

`department` is the **data axis** (path segment, version counter, approval): `model / rig / anim / layout / fx / lighting / comp`. The DCC that produced a version is **provenance**, recorded on each publish — never part of the identity.

`department` 是**数据轴**（路径段、版本计数、审批）：`model / rig / anim / layout / fx / lighting / comp`。产出该版本的 DCC 只是 **provenance**，随每次发布记录，永不进入身份。

## 功能 / Features

- **Publish streams** — version counters and status are per `(department[, dcc], publish type)`; two streams never share a number.
  **发布流** —— 版本计数与状态按 `(部门[, DCC], 产物类型)` 划分，两个流互不串号。
- **Status per row** — Approve / Deprecate targets the publish you clicked, matched on stream, not on a label that appears twice.
  **逐行状态** —— Approve / Deprecate 作用在你点的那次发布上，按流匹配，而不是按屏幕上重名的版本标签。
- **Import into the host** — one dispatcher, three outcomes; a missing host or publish root produces a sentence, not a traceback.
  **导入宿主** —— 单一分发器、三种结果；缺宿主或缺发布根时给一句话，不给 traceback。
- **Refresh in place** — ⟳ re-queries shows / sequences / shots and re-loads the selected shot's assets, keeping the search text.
  **原地刷新** —— ⟳ 重查 show / sequence / shot，并重载当前镜头的资产，搜索词保留。
- **Plugin registry** — detects the host and lazy-imports its plugin; the UI loads only when the artist clicks the menu.
  **插件注册表** —— 识别宿主并惰性导入插件；UI 只在艺术家点菜单时才加载。
- **Qt binding shim** — `qt_compat` is the one place that knows PySide6 (`exec`) from PySide2 (`exec_`).
  **Qt 兼容层** —— `qt_compat` 是唯一知道 PySide6（`exec`）与 PySide2（`exec_`）差别的地方。

## 技术栈 / Tech Stack

| Layer | Technology | Notes |
|:--|:--|:--|
| UI | PySide6 / PySide2 | One codebase, `ui/qt_compat.py` picks the binding |
| ORM | SQLAlchemy 2.0 | Pinned `<2.1` inside DCCs; explicit `postgresql+psycopg2://` |
| Database | PostgreSQL 16 | JSONB metadata; the catalog of record |
| Migrations | Scripted | Idempotent, dry-run, rollback, pg_dump first |
| Config | Pydantic Settings | Environment-driven, no config files to edit |
| Tests | pytest | 148, database-free by default (in-memory SQLite) |

| 层 | 技术 | 说明 |
|:--|:--|:--|
| UI | PySide6 / PySide2 | 一套代码，`ui/qt_compat.py` 选择绑定 |
| ORM | SQLAlchemy 2.0 | DCC 内钉 `<2.1`；URL 显式 `postgresql+psycopg2://` |
| 数据库 | PostgreSQL 16 | JSONB 元数据；真相在库 |
| 迁移 | 脚本 | 幂等、可 dry-run、可回滚、先 pg_dump |
| 配置 | Pydantic Settings | 全部走环境变量，不手改配置文件 |
| 测试 | pytest | 148 项，默认不依赖数据库（内存 SQLite） |

## 项目结构 / Layout

```
asset_manager/
├── main.py                  # entry: python main.py [--info|--version]
├── src/asset_manager/
│   ├── config/              # Pydantic settings
│   ├── core/                # models, services, import_dispatch, publish_stream
│   ├── dal/                 # repositories, database, scripted migrations
│   ├── plugins/             # houdini / maya / nuke
│   └── ui/                  # widgets, dialogs, styles, qt_compat
├── scripts/                 # migrations, record_publish CLI, DCC startup hooks
└── tests/
```

## 测试 / Testing

```bash
./env/bin/python -m pip install -e '.[dev]'
./env/bin/python -m pytest -q        # 148 passed
```

## 许可 / License

MIT — see [LICENSE](LICENSE).
MIT 许可 —— 见 [LICENSE](LICENSE)。
