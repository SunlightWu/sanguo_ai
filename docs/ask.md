# AI 问史

问史页面为 `/ask`。`backend/` 与 `ai-service/` 是同级独立服务。前端只请求业务 API；业务 API 保存账号隔离的会话、史料版本、回答及引用，并把 AI 服务生成的增量回答作为 SSE 事件推给前端。AI 服务读取已发布史料和向量库，负责混合检索及模型生成。它只应暴露在本机或私有网络。

会话列表可删除本人会话。删除前会确认，删除后该会话的全部问答记录和流式事件也会一并移除；当前会话被删除时自动切换到剩余会话。

## 配置

从仓库根目录的 `.env.local.example` 复制一份为 `.env.local`，填入模型地址、名称、协议和密钥。已有配置可直接沿用。AI 服务需要已发布的史料和可用模型，详细步骤见[本机开发指南](development.md)。

## 本机启动

在仓库根目录运行 `npm run dev`，打开 [AI 问史](http://127.0.0.1:5173/ask)。可在 [AI 健康接口](http://127.0.0.1:8001/health) 查看模型是否配置。

## 全部使用 Docker

在项目根目录执行：

```powershell
Set-Location 'D:\sanguo\backend-starter'
docker compose -p sanguo-starter up --build -d --wait db backend ai-service
```

管理页面由业务服务提供，打开 [Docker 后台入口](http://localhost:8000/) 后进入登录页。查看运行状态用 `docker compose -p sanguo-starter ps`；停止用 `docker compose -p sanguo-starter stop backend ai-service db`。Docker 模式与上面的本机模式不要同时占用 8000、8001 端口。若 Docker Hub 拉取基础镜像失败，按本机启动方式运行。

业务 API 启动后通过 `backend/app/ask/dispatcher.py` 领取任务、调用 AI 服务并保存流式事件。`backend/app/ask/models.py` 定义会话、任务与事件表。检索和模型推理由 `ai-service/app/` 负责。调度器重启后会重新领取未完成且租约过期的任务。

## 中文调试日志

两个服务的运行窗口都会以 `[业务问史]`、`[AI问史]` 开头打印 `INFO` 日志，并使用同一个任务 ID 串联。业务服务会记录问题入队、任务领取、AI 调用、检索候选、每段回答的接收与保存、引用校验和 SSE 推送。AI 服务会记录向量维度及前 8 维、关键词、混合排序及摘录、模型名称、每段生成内容和完整回答。出现异常时会输出中文阶段提示和堆栈。日志不打印模型密钥或登录令牌；问题、史料摘录和回答会出现在本机控制台及容器日志中。

Docker 模式分别查看：

```powershell
docker compose -p sanguo-starter logs -f backend
docker compose -p sanguo-starter logs -f ai-service
```

## 流程与限制

1. 提交问题时，业务服务固定当前已发布的史料版本，并写入任务。
2. AI 服务计算 BGE 向量，并读取已发布版本进行向量与关键词混合检索。
3. AI 服务按已选史料流式生成；业务服务持久化每段增量，SSE 发送给前端。页面重连可按事件 ID 续接，已完成的回答可以回看。
4. 生成结束时校验引用编号并保存对应版本和段落。回答有正文和检索候选、但没有有效编号时，业务服务保留正文并附上候选作为参考史料；这些候选不能视为每条论断都已核实。

已有全书向量继续使用。后续新发布的版本需按[史料向量化指南](corpus-embeddings.md)生成向量，否则只能依靠关键词检索。业务 API 与 AI 服务之间目前没有内部鉴权，AI 服务应只绑定本机地址或部署在私有网络。
