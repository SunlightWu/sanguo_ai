# 史料管理 API

启动后端后，可在 [OpenAPI 文档](http://127.0.0.1:8000/docs) 查看请求和响应定义。史料接口使用登录获得的 Bearer 令牌。

| 方法与路径 | 用途 |
|---|---|
| GET /api/v1/corpus/ | 列出导入版本及当前发布标记 |
| GET /api/v1/corpus/{version_id}/passages | 读取指定版本的段落，按段序返回 |
| GET /api/v1/corpus/search | 在当前发布的各卷中进行关键词检索 |
| GET /api/v1/corpus/{version_id}/passages/{passage_id} | 读取指定已发布版本中的精确引用 |
| GET /api/v1/corpus/{version_id}/audit | 读取指定版本的操作记录 |
| POST /api/v1/corpus/{version_id}/revisions | 创建修订草稿 |
| PATCH /api/v1/corpus/{version_id}/passages/{sequence} | 校勘修订草稿的单段原文 |
| POST /api/v1/corpus/{version_id}/workflow/{action} | 提交、通过、退回、发布或回滚 |
| POST /api/v1/corpus/{version_id}/passages/{sequence}/corrections | 从阅读页直接保存或提交段落建议 |
| GET /api/v1/corpus/{version_id}/suggestions | 读取当前草稿的待审段落建议 |
| POST /api/v1/corpus/{version_id}/suggestions/{suggestion_id}/decision | 同意或拒绝一条建议 |

快速校勘提交 base_text 以防覆盖新内容。审批采用 expected_text 检查审核界面看到的当前文本。单条建议处理后从待审列表移除。

史料检索需登录。以 `q` 传入关键词，多个词用空格分隔。可选 `kind=main_text` 或 `kind=pei_annotation`，`limit` 默认为 10，最大 30。结果带卷次、篇名、正文或注文、版本 ID 与段落 ID。已发布的历史引用可按两个 ID 回查。

## AI 问史 API

| 方法与路径 | 用途 |
|---|---|
| GET /api/v1/ask/availability | 查询模型配置和已发布卷数 |
| GET /api/v1/ask/sessions | 查询当前账号的会话 |
| POST /api/v1/ask/sessions | 创建会话 |
| GET /api/v1/ask/sessions/{session_id}/runs | 查询会话问答历史 |
| POST /api/v1/ask/sessions/{session_id}/runs | 提交 question，返回任务 ID |
| GET /api/v1/ask/runs/{run_id} | 查询任务状态、回答和引用 |
| GET /api/v1/ask/runs/{run_id}/events | 订阅 SSE 状态，可传 after 续接 |

创建任务需要配置模型并有已发布史料。同一会话一次执行一个任务。运行方式见 [AI 问史](ask.md)。

写入操作均需要 reason，校勘还需要 text。action 接受 submit、approve、reject、publish、rollback。无权限返回 403，版本或段落不存在返回 404，状态冲突返回 409。
