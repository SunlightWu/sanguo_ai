# 史料与问史数据模型

| 表 | 职责 |
|---|---|
| `corpus_version`、`corpus_passage` | 卷版本和有序原文段落，保留正文或裴注类型。 |
| `corpus_publication` | 每部书、每卷的当前发布指向。历史回答仍按保存的版本和段落 ID 引用。 |
| `corpus_suggestion`、`corpus_audit` | 段落校勘建议及版本操作记录。 |
| `corpus_embedding` | 按段落、模型标识和块序号保存向量及原文片段。 |
| `ask_session`、`ask_run`、`ask_event` | 用户会话、每次问答及流式事件。任务保存提问时的版本范围、最终答案和引用。 |

每次整卷导入按内容计算哈希，重复导入相同底本可跳过。校勘生成新版本，发布时更新指向。删除一条问史会话会级联删除其任务与事件。

实际全书导入命令见[导出与导入](corpus-export.md)，校勘与审核操作见[史料工作流](corpus-guide.md)。
