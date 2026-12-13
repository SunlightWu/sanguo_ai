import logging
import re
from collections.abc import Iterator
from functools import lru_cache

from fastembed import TextEmbedding

from app.config import settings
from app.model_client import model_stream
from app.retrieval import expand_query, retrieve
from app.schemas import GenerateRequest

logger = logging.getLogger("uvicorn.error.ask.ai")


@lru_cache(maxsize=1)
def encoder() -> TextEmbedding:
    # 首次生成时才加载向量模型，后续请求复用同一实例。
    logger.info("[AI问史] 首次加载本地向量模型：模型=%s", "BAAI/bge-small-zh-v1.5")
    return TextEmbedding("BAAI/bge-small-zh-v1.5", threads=8)


def generate_events(body: GenerateRequest) -> Iterator[dict[str, object]]:
    try:
        query = body.question
        if body.history and re.search(
            r"(^|[，。？\s])(他|她|他们|此人|这|那|后来|还有)", query
        ):
            query = f"{body.history[-1].get('question', '')} {query}"
        semantic_query = expand_query(query).semantic
        logger.info(
            "[AI问史] 开始向量检索：任务=%s，原问题=%r，扩展问题=%r",
            body.run_id,
            query,
            semantic_query,
        )
        vector = next(encoder().query_embed(semantic_query)).tolist()
        logger.info(
            "[AI问史] 问题向量已生成：任务=%s，维度=%d，前8维=%s",
            body.run_id,
            len(vector),
            [round(value, 5) for value in vector[:8]],
        )
        evidence = retrieve(
            settings.DATABASE_URL, body.version_ids, query, vector, run_id=body.run_id
        )
        logger.info(
            "[AI问史] 检索结束：任务=%s，选中片段数=%d", body.run_id, len(evidence)
        )
        # 先发送证据清单，后台才能将随后正文中的引用编号映射到原文。
        yield {"sources": [source for source, _ in evidence]}
        if not evidence:
            logger.info("[AI问史] 未找到证据：任务=%s，返回依据不足", body.run_id)
            yield {
                "delta": "已发布史料中没有找到足够的依据。可以换个问法，或补充人物、事件和年代。"
            }
            yield {"done": True}
            return
        sources = [
            {
                "number": i,
                "volume": source["volume"],
                "chapter": source["chapter"],
                "type": "陈寿正文" if source["kind"] == "main_text" else "裴松之注",
                "excerpt": excerpt,
            }
            for i, (source, excerpt) in enumerate(evidence, 1)
        ]
        for item in sources:
            logger.info(
                "[AI问史] 发送模型证据：任务=%s，编号=%d，卷=%s，篇=%s，类型=%s，摘录=%r",
                body.run_id,
                item["number"],
                item["volume"],
                item["chapter"],
                item["type"],
                item["excerpt"],
            )
        parts: list[str] = []
        for delta in model_stream(body, sources):
            if delta:
                parts.append(delta)
                logger.info(
                    "[AI问史] 模型流式片段：任务=%s，第%d段，内容=%r",
                    body.run_id,
                    len(parts),
                    delta,
                )
                yield {"delta": delta}
        logger.info(
            "[AI问史] 生成完成：任务=%s，片段数=%d，完整回答=%r",
            body.run_id,
            len(parts),
            "".join(parts),
        )
        yield {"done": True}
    except Exception:
        logger.exception(
            "[AI问史] 检索或模型生成失败：任务=%s，问题=%r", body.run_id, body.question
        )
        yield {"error": "模型服务暂时不可用"}
