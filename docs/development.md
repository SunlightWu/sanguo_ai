# 本机开发

在 Windows 安装 Docker Desktop、uv 和 Node.js 24，并启动 Docker Desktop。以下命令均从仓库根目录执行。

## 配置文件

本机有三份生效的环境配置，另有一份可提交的模型配置模板。

| 文件 | 用途 |
|---|---|
| `.env` | 共享的本机开发默认值，包括监听地址、三个端口、数据库、管理员、签名与邮件。每项上方附用途说明。 |
| `.env.local` | 本机私有的模型设置和密钥。两个 Python 服务按根目录 `.env → .env.local → 进程环境` 的优先顺序读取，后者覆盖前者。 |
| `frontend/.env` | 独立运行 Vite 和前端测试时的公开地址。启动器向 Vite 传入由业务端口生成的 API 地址。 |
| `.env.local.example` | 首次填写模型配置的示例。已有 `.env.local` 时保留原文件。 |

新克隆用户也可直接使用 Docker Compose。Compose 必需的管理员、数据库和签名配置列在根目录 `.env.example`；本机开发专用的完整配置仍见 `.env` 文件说明及下文。

Docker 服务由 `compose.yml` 定义，本机容器端口等覆盖项在 `compose.override.yml`，部署覆盖项在 `compose.deploy.yml`。容器内使用服务名 `db` 和 `ai-service`。Compose 默认使用根目录 `.env` 插值，AI 容器另读 `.env.local`。本机数据库连接直接使用 `DATABASE_URL`。

## 首次初始化

```powershell
if (!(Test-Path .env.local)) { Copy-Item .env.local.example .env.local }
# 在 .env.local 填写已开通的模型和密钥。
docker compose -p sanguo-starter up -d --wait db
npx --yes bun install --frozen-lockfile
Push-Location frontend
npm run build
Pop-Location
Push-Location backend
uv sync --frozen
uv run --no-sync alembic upgrade head
uv run --no-sync python -m app.initial_data
Pop-Location
Push-Location ai-service
uv venv --python 3.14 .venv
uv pip install --python .venv\\Scripts\\python.exe -r requirements.txt
Pop-Location
```

## 日常启动

```powershell
npm run dev
```

启动器会检查端口，启动项目 `sanguo-starter` 的数据库，随后在同一终端运行三个服务。两个 Python 进程使用 UTF-8 与热重载，AI 优先使用自己的虚拟环境；若未创建，则使用已安装 AI 依赖的根目录虚拟环境。前端使用项目安装的 Vite。

| 服务 | 默认入口 |
|---|---|
| 管理后台 | http://127.0.0.1:5173/login |
| 业务 API | http://127.0.0.1:8000/docs |
| AI 服务 | http://127.0.0.1:8001/health |

修改 `.env` 中的 `DEV_AI_PORT`、`DEV_API_PORT` 或 `DEV_WEB_PORT` 后重新运行，启动器会同步生成服务间地址和前端来源。用 `npm run dev -- --check` 预览启动地址并检查程序路径。

## 查看日志

`npm run dev` 会将 AI 服务、业务 API 和 Vite 的输出实时写入启动窗口。往上滚动可查看之前的日志。排查某条问答时，从 `[业务问史]` 的入队日志复制任务 ID，在终端搜索同一个 ID：`[AI问史]` 记录召回片段和模型输出，`[业务问史]` 记录回答保存、引用校验与事件推送。浏览器中的 JavaScript 错误请看浏览器开发者工具的 Console。

要把三个应用的日志分开，先在原启动窗口按 Ctrl+C，再确认数据库已启动（`docker compose -p sanguo-starter up -d --wait db`）。随后在仓库根目录打开三个 PowerShell 窗口，各运行一行：

```powershell
npm run dev -- ai   # 窗口一：AI 服务
npm run dev -- api  # 窗口二：业务 API
npm run dev -- web  # 窗口三：Vite
```

本机模式下，PostgreSQL 容器的日志另用 `docker compose -p sanguo-starter logs -f db` 查看。全部服务都运行在 Docker 时，查看应用日志的命令见 [AI 问史](ask.md#中文调试日志)。

按 Ctrl+C 结束本次启动的应用进程。数据库继续运行；需要停止时执行 `docker compose -p sanguo-starter stop db`。端口占用时先检查已有服务。问史不可用时检查 AI 健康接口的 `model_configured` 和本机模型配置。数据库迁移与账号初始化只需在首次使用或升级时按需执行。
