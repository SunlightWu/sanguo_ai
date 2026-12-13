# 全书向量化

本机索引覆盖导入的《三国志》简体裴注版 65 卷。正文与注文沿用原有类型，每个向量块关联原文的段落 ID，因此可以回到准确的卷次和史料版本。

当前嵌入模型为 `BAAI/bge-small-zh-v1.5`，通过 FastEmbed 在本机 CPU 上生成 512 维向量。长段每块最多 384 字符，尽量在标点处切分，相邻块保留 48 字符重叠。编码时在原文前加入书名、篇名、卷次和正文/裴注类型，帮助短段中的人物简称与完整姓名对应；`corpus_embedding.text` 仍保留原文片段，供引用展示。上下文索引以 `BAAI/bge-small-zh-v1.5/context-v1` 标识，与旧索引并存。向量保存在 PostgreSQL 的 pgvector 表 `corpus_embedding`。初次运行会下载模型文件，生成过程在本机执行。

## 生成或续跑

在仓库根目录启动支持 pgvector 的 PostgreSQL 容器，再执行迁移和全书索引命令。

```powershell
docker compose -p sanguo-starter up -d --wait db
Set-Location backend
uv run --extra embedding alembic upgrade head
uv run --extra embedding python -m app.embed_corpus --probe '诸葛亮为何提出三分天下'
```

索引按批提交。重复运行会跳过已有块。每块保留模型名，检索时应使用同一模型编码问题。要更换到不同维度的模型，需要升级向量列并重建索引。

本机探针允许读取尚未发布的导入原文，用于检查向量。从史料检索进入 AI 问史时，任务应固定读取的已发布版本，后续修订内容需要在发布前写入对应的新向量块。
## 首次发布全书

完成导入和向量生成后，在 backend 目录运行 `uv run --no-sync python -m app.publish_imported_book`。该命令检查每卷的向量和初始管理员，只为尚无发布指向的卷执行初始发布。
