"""Read-only hybrid search over published corpus versions."""
import logging
import re
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.relations import match_relation

MODEL_NAME = "BAAI/bge-small-zh-v1.5/context-v1"
logger = logging.getLogger("uvicorn.error.ask.retrieval")


@dataclass(frozen=True)
class QueryExpansion:
    semantic: str
    terms: list[str]
    chapter_terms: list[str]
    relation_terms: tuple[str, ...] = ()


def lexical_terms(question: str) -> list[str]:
    terms: dict[str, None] = {}
    for word in re.findall(r"[\u3400-\u9fff]+|[a-zA-Z0-9]{2,}", question):
        size = min(3, len(word))
        if size >= 2:
            for i in range(len(word) - size + 1):
                terms[word[i:i + size]] = None
    return list(terms)[:20]


def expand_query(question: str) -> QueryExpansion:
    """Bridge modern relationship questions to wording used in classical text."""
    terms = dict.fromkeys(lexical_terms(question))
    chapter_terms: list[str] = []
    semantic_parts = [question]
    relation = match_relation(question)
    if relation:
        entity_patterns = (
            r"([\u3400-\u9fff]{2,6})(?:跟|和|与)谁(?:是)?(?:好友|朋友|友人|敌人|仇人|不和|交战)",
            r"([\u3400-\u9fff]{2,6})(?:的|有哪些|有)(?:好友|朋友|友人|敌人|仇人|亲信|亲戚)",
            r"([\u3400-\u9fff]{2,6})(?:和谁|跟谁|与谁)(?:关系不好|有仇|交战)",
        )
        entity = next(
            (match.group(1) for pattern in entity_patterns
             if (match := re.search(pattern, question))),
            None,
        )
        if entity:
            entity = re.sub(r"^(?:请问|那么|那么请问)", "", entity)
            chapter_terms.append(entity)
            terms[entity] = None
            if 2 <= len(entity) <= 4:
                terms[entity[-1]] = None
        for term in relation.expressions:
            terms[term] = None
        semantic_parts.extend(relation.expressions)
    return QueryExpansion(
        semantic=" ".join(semantic_parts),
        terms=list(terms)[:40],
        chapter_terms=chapter_terms,
        relation_terms=relation.expressions if relation else (),
    )


def split_passage(text: str):
    start = 0
    while start < len(text):
        stop = min(start + 384, len(text))
        if stop < len(text):
            breaks = list(re.finditer(r"[。！？；\n]", text[max(start, stop - 96):stop]))
            if breaks:
                stop = max(start, stop - 96) + breaks[-1].end()
        chunk = text[start:stop].strip()
        if chunk:
            yield chunk
        if stop == len(text):
            break
        start = stop - 48


def retrieve(database_url: str, version_ids: list[uuid.UUID], query: str,
             vector: list[float], *, run_id: uuid.UUID | None = None) -> list[tuple[dict, str]]:
    if not version_ids:
        logger.info("[AI问史] 跳过检索：任务=%s，版本列表为空", run_id)
        return []
    started = time.perf_counter()
    expansion = expand_query(query)
    scores: defaultdict[uuid.UUID, float] = defaultdict(float)
    # 按原文段落融合两路检索排名，避免同一段落的多个向量切片重复计分。
    evidence: dict[uuid.UUID, tuple[dict, str]] = {}
    with psycopg.connect(database_url.replace("postgresql+psycopg://", "postgresql://"), row_factory=dict_row) as conn:
        register_vector(conn)
        with conn.cursor() as cursor:
            cursor.execute(
                """SELECT e.passage_id, p.version_id, v.work, v.volume, v.chapter,
                          p.sequence, p.kind, p.text, e.text AS excerpt
                   FROM corpus_embedding e
                   JOIN corpus_passage p ON p.id = e.passage_id
                   JOIN corpus_version v ON v.id = p.version_id
                   WHERE e.model = %s AND p.version_id = ANY(%s::uuid[])
                     AND v.status = 'published'
                   ORDER BY e.embedding <=> %s LIMIT 35""",
                (MODEL_NAME, version_ids, Vector(vector)),
            )
            ranked: set[uuid.UUID] = set()
            for row in cursor.fetchall():
                passage_id = row["passage_id"]
                if passage_id in ranked:
                    continue
                ranked.add(passage_id)
                scores[passage_id] += 1 / (60 + len(ranked))
                evidence[passage_id] = (source(row), row["excerpt"])
            logger.info("[AI问史] 向量检索完成：任务=%s，候选段落数=%d", run_id, len(ranked))
            terms = expansion.terms
            logger.info(
                "[AI问史] 检索词扩展：任务=%s，语义问题=%r，关键词=%s，篇名词=%s",
                run_id, expansion.semantic, terms, expansion.chapter_terms,
            )
            if terms:
                chapter_terms = expansion.chapter_terms
                # 关系问题同时匹配关系词和人物线索，人物也可由传记篇名定位。
                if chapter_terms and expansion.relation_terms:
                    entity_terms = list(dict.fromkeys(
                        [*chapter_terms, *(term[-1] for term in chapter_terms)]
                    ))
                    relation_where = " OR ".join(
                        "p.text LIKE %s" for _ in expansion.relation_terms
                    )
                    entity_text_where = " OR ".join(
                        "p.text LIKE %s" for _ in entity_terms
                    )
                    chapter_where = " OR ".join(
                        "v.chapter LIKE %s" for _ in chapter_terms
                    )
                    where = (
                        f"({relation_where}) AND "
                        f"({entity_text_where} OR {chapter_where})"
                    )
                    patterns = [
                        *(f"%{term}%" for term in expansion.relation_terms),
                        *(f"%{term}%" for term in entity_terms),
                        *(f"%{term}%" for term in chapter_terms),
                    ]
                else:
                    where = " OR ".join("p.text LIKE %s" for _ in terms)
                    patterns = [f"%{term}%" for term in terms]
                coverage = " + ".join(
                    f"CASE WHEN p.text LIKE %s THEN {4 if term in expansion.relation_terms else 1} ELSE 0 END"
                    for term in terms
                )
                chapter_coverage = " + ".join(
                    "CASE WHEN v.chapter LIKE %s THEN 2 ELSE 0 END"
                    for _ in chapter_terms
                )
                total_coverage = coverage + (
                    f" + {chapter_coverage}" if chapter_coverage else ""
                )
                score_patterns = [*(f"%{term}%" for term in terms),
                                  *(f"%{term}%" for term in chapter_terms)]
                cursor.execute(
                    f"""SELECT p.id AS passage_id, p.version_id, v.work, v.volume,
                              v.chapter, p.sequence, p.kind, p.text
                       FROM corpus_passage p JOIN corpus_version v ON v.id = p.version_id
                       WHERE p.version_id = ANY(%s::uuid[]) AND v.status = 'published'
                         AND ({where})
                       ORDER BY ({total_coverage}) DESC, v.volume, p.sequence LIMIT 30""",
                    (version_ids, *patterns, *score_patterns),
                )
                rows = cursor.fetchall()
                logger.info("[AI问史] 关键词检索完成：任务=%s，候选段落数=%d", run_id, len(rows))
                lexical_weight = 2 if expansion.chapter_terms else 1
                for rank, row in enumerate(rows, 1):
                    passage_id = row["passage_id"]
                    scores[passage_id] += lexical_weight / (60 + rank)
                    if passage_id not in evidence:
                        excerpt = max(split_passage(row["text"]),
                                      key=lambda chunk: sum(term in chunk for term in terms),
                                      default=row["text"][:384])
                        evidence[passage_id] = (source(row), excerpt)
    selected = sorted(scores, key=scores.__getitem__, reverse=True)[:8]
    for number, passage_id in enumerate(selected, 1):
        passage, excerpt = evidence[passage_id]
        logger.info("[AI问史] 混合排序第%d条：任务=%s，分数=%.6f，段落ID=%s，卷=%s，篇=%s，类型=%s，摘录=%r", number, run_id, scores[passage_id], passage_id, passage["volume"], passage["chapter"], passage["kind"], excerpt)
    logger.info("[AI问史] 混合检索完成：任务=%s，结果数=%d，耗时=%.3f秒", run_id, len(selected), time.perf_counter() - started)
    return [evidence[passage_id] for passage_id in selected]


def source(row: dict) -> dict:
    return {key: str(row[key]) if key in ("passage_id", "version_id") else row[key]
            for key in ("passage_id", "version_id", "work", "volume", "chapter",
                        "sequence", "kind", "text")}
