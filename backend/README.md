# 三国·史域：业务 API

`backend/app/` 提供账号、史料管理、审核发布和问史业务接口。模型调用与史料检索由仓库根目录的 `ai-service/` 独立提供。

- 本地开发、配置和日志：[`docs/development.md`](../docs/development.md)
- 问史及引用接口：[`docs/api.md`](../docs/api.md)、[`docs/ask.md`](../docs/ask.md)
- 数据表及迁移：[`docs/data-model.md`](../docs/data-model.md)

数据库升级：

```powershell
uv run --no-sync alembic upgrade head
```

改动 SQLModel 后生成迁移，并检查迁移内容：

```powershell
uv run alembic revision --autogenerate -m "中文说明"
```

测试前配置独立测试数据库，避免指向开发库。邮件模板位于 `app/email-templates/`。
