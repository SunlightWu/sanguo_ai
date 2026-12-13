# 新克隆项目：Docker Compose 启动

本文介绍如何在新电脑上通过 Docker Desktop 运行 PostgreSQL、业务 API、AI 服务和管理后台。命令从仓库根目录执行。

## 需要准备

- 安装并启动 Docker Desktop（Windows/macOS）或 Docker Engine 与 Compose 插件（Linux）。
- Git 克隆本仓库并进入目录。
- 首次构建需要联网下载容器基础镜像和 Python/前端依赖。
- 问史需要一个兼容 OpenAI API 的模型服务和 API 密钥。没有密钥时，管理后台与史料功能仍可启动，问史生成不可用。

## 1. 配置环境

```powershell
Copy-Item .env.example .env
Copy-Item .env.local.example .env.local
```

编辑 `.env`，替换 PostgreSQL 密码、管理员密码和签名密钥。`.env.local` 中填写模型地址、模型名称、接口协议与密钥。两份文件只保存在本机，不要提交。

`ASK_MODEL_URL` 填供应商 API 根地址，不带 `/responses` 或 `/chat/completions`。`ASK_MODEL_API_STYLE` 必须与供应商接口相符。方舟可填写 `ARK_API_KEY`，其他供应商使用 `ASK_MODEL_API_KEY`。

## 2. 构建并启动

```powershell
docker compose up --build -d --wait db backend ai-service
```

Compose 会构建业务和 AI 镜像，创建 PostgreSQL 数据卷，等待数据库健康后启动两个服务。首次构建与 AI 模型首次下载需要一些时间。前端静态文件已经打包在业务镜像中。

打开：

- 管理后台：http://localhost:8000/
- API 文档：http://localhost:8000/docs
- AI 服务健康状态：http://localhost:8001/health

登录账号和密码是 `.env` 里的 `FIRST_SUPERUSER` 与 `FIRST_SUPERUSER_PASSWORD`。该账号在数据库首次初始化时创建；改环境变量不会重置已有账号密码。

## 3. 导入并发布史料

新数据库初始为空。要使用 AI 问史，管理员需要准备项目支持的《三国志》65 卷 JSON 底本。出于文件大小和来源授权考虑，完整语料不随 Git 仓库分发。

把获准使用的导出文件放到 `data/raw/`，先按[全书导入指南](corpus-export.md)执行导入，再按[向量与初始发布指南](corpus-embeddings.md)生成向量并发布。向量化会下载模型并占用本机 CPU、内存和磁盘，所需时间依硬件而定。只启动 Docker 服务不会自动下载或导入史料，也不会自动配置模型供应商。

## 查看日志与状态

```powershell
docker compose ps
docker compose logs -f backend
docker compose logs -f ai-service
docker compose logs -f db
```

按 Ctrl+C 只退出日志查看。查看最近日志可加 `--tail 200`，例如 `docker compose logs --tail 200 ai-service`。

## 停止、重启和更新

```powershell
docker compose stop backend ai-service db
```

重新启动：

```powershell
docker compose start db backend ai-service
```

拉取最新 Git 代码后重建应用镜像：

```powershell
docker compose up --build -d --wait backend ai-service
```

数据库内容保存在 Docker 命名卷 `app-db-data` 中。普通 `stop`、`down` 和镜像重建保留数据库。备份、清理与云端部署步骤尚不在本文范围；执行 `docker compose down -v` 会删除此项目数据库卷及其数据。

## 常见问题

- **变量未设置**：检查根目录 `.env` 是否由 `.env.example` 复制，并替换示例占位值。
- **端口被占用**：检查本机 8000、8001、5432 是否已有服务；关闭冲突服务后再启动。
- **模型未配置**：检查 `.env.local`，随后运行 `docker compose restart ai-service`，再访问 `/health`。
- **登录密码不对**：检查是否复用了已有 `app-db-data` 数据卷；`FIRST_SUPERUSER_PASSWORD` 只在首次初始化时生效。
- **问史提示没有足够史料**：确认数据库中已有向量化并发布的卷，检查 AI 日志与模型服务连通性。
- **Docker 无法拉取镜像**：确认 Docker Desktop 正在运行且网络可访问镜像仓库。
