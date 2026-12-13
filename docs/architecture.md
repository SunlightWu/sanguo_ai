# 项目重构任务与执行计划

| 顺序 | 任务 | 验收 |
| --- | --- | --- |
| 1 | 确认应用、部署与数据边界 | 记录 Web、业务 API、AI 服务、数据与脚本归属 |
| 2 | 按史料领域归并模型、导入、文本查询和向量查询 | API、CLI、Alembic 入口及表名维持兼容 |
| 2a | 拆分 AI 服务的 HTTP、生成编排、请求模型和模型供应商协议 | 健康检查与生成流协议兼容 |
| 2b | 将业务问史的入队事务从 HTTP 路由移入问史模块 | 会话所有权、并发约束和版本快照保持兼容 |
| 3 | 补充版本与导入逻辑的注释 | 可从代码理解历史引用与当前版本指针的区别 |
| 4 | 检查静态规则、模块导入及运行入口 | 逐项记录可运行的验证及环境阻塞 |
| 5 | 预留 GraphRAG 与人物足迹的代码归属和发布契约 | 有明确落地顺序与验收标准 |

## 仓库边界

| 目录 | 职责 |
| --- | --- |
| backend/app/api | HTTP 接口、认证依赖和路由注册 |
| backend/app/corpus | 史料模型、导入、段落与向量查询 |
| backend/app/ask | 问史会话、任务入队事务、事件和调度 |
| backend/app/core | 配置、安全和数据库连接 |
| backend/app/alembic | 数据库迁移及模型注册 |
| ai-service/app/main.py | 健康检查、请求校验入口和 SSE 编码 |
| ai-service/app/generation.py | 向量检索、证据组装和回答事件编排 |
| ai-service/app/model_client.py | 模型请求组装及供应商流式协议解析 |
| ai-service/app/retrieval.py、relations.py | 现有文本和向量检索、关系词扩展 |
| ai-service/app/config.py、schemas.py | AI 服务配置和生成请求协议 |
| frontend | React 管理后台及 API 客户端 |
| packages | 工作区共享包 |
| data、scripts、docs | 史料数据、维护命令和项目文档 |
| 仓库根目录的 Compose 文件 | 本地与部署环境的服务编排 |

CLI 继续从 backend/app 顶层进入，调用领域模块。Alembic 显式加载各领域的表模型。部署目录和服务进程沿用现有边界。

## 下一阶段的代码归属

以下路径作为实施时的落点。

| 计划路径 | 职责 |
| --- | --- |
| backend/app/knowledge | 人物、地点、事件、事实主张、证据、候选审核及知识发布 |
| backend/app/knowledge/footprints.py | 基于已审核到场事实生成可分页的人物足迹 |
| backend/app/knowledge/projections | 从已审核版本构建、校验和重建 Neo4j 投影 |
| backend/app/api/routes/knowledge.py | 对外提供带证据的人物、足迹、关系和事件查询 |
| ai-service/app/graphrag | 图检索模板及图文证据组装，由 generation.py 编排调用 |
| frontend/src/features/knowledge | 管理后台的候选审核与发布状态 |

先用完整《先主传》验证原文到候选、审核和可枚举事实，再构建 Neo4j、接入图文问答和足迹界面，最后用同一流程覆盖 65 卷。数据库继续以 PostgreSQL 保存史料与已审核事实。每次发布冻结史料版本和事实集合，图投影通过校验后切换发布指针。问答任务及足迹分页都固定使用一个知识发布号，返回覆盖范围及逐项证据。

足迹以到场事实为依据，返回历史地名、时间范围与精度、到场等级、坐标精度和引用。默认展示明确到场。籍贯、任官、遣将和统辖分别保留事实类型。未定位地点可保留在列表中。证据只支持已知地点之间的时间顺序时，界面将连线标为推定或仅展示地点序列。

详细事实模型、构建和发布操作、各阶段验收见[GraphRAG 与人物足迹落地方案](graph-rag-roadmap.md)。
