# 三国·史域

《三国志》史料校勘、审核发布与 AI 问史项目。仓库包含业务后台、独立 AI 服务及后续 GraphRAG / 人物足迹建设方案。

## 启动开发环境

首次初始化、配置本机变量和运行数据库迁移，请按[开发指南](docs/development.md)。初始化完成后在仓库根目录运行：

```powershell
npm run dev
```

开发启动器会在一个 PowerShell 窗口中启动 PostgreSQL、业务 API、AI 服务和管理后台，实时显示日志。服务端口、独立窗口启动和排错方法见[开发指南](docs/development.md)。

管理后台：http://127.0.0.1:5173/

新克隆后想通过 Docker 一键运行，请看[Docker Compose 运行指南](docs/docker-compose.md)。

## 项目结构

- `backend/`：账号、史料编辑审核发布、问史会话与业务 API。
- `ai-service/`：史料检索和模型调用。
- `frontend/`：当前的 React 管理后台与问史页面。
- `data/raw/`：本地原始语料输入目录；大型导出 JSON 不提交到 Git。
- `docs/`：开发、数据导入、问史和架构方案。

## 文档导航

| 主题 | 文档 |
|---|---|
| 开发环境、配置、启动和日志 | [开发指南](docs/development.md) |
| 问史接口和生成流程 | [AI 问史](docs/ask.md) |
| 史料导入、向量和发布 | [全书导入](docs/corpus-export.md)、[向量与初始发布](docs/corpus-embeddings.md)、[史料工作流](docs/corpus-guide.md) |
| 仓库架构、重构任务与模块归属 | [架构与重构计划](docs/architecture.md) |
| GraphRAG、知识事实与人物足迹计划 | [落地方案](docs/graph-rag-roadmap.md) |
| 数据模型与接口 | [数据模型](docs/data-model.md)、[API](docs/api.md) |
| 分阶段计划和验收 | [实施计划](docs/implementation-plan.md)、[验收记录](docs/acceptance.md) |

数据库密码、管理员密码、模型密钥和本机环境文件保存在未跟踪的 `.env` 与 `.env.local`。请从示例配置填写本地值；不要把密钥提交到仓库。模板许可见 [LICENSE](LICENSE)。
