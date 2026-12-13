import json
import logging
from collections.abc import Iterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from app.config import settings
from app.generation import generate_events
from app.schemas import GenerateRequest

app = FastAPI(title="三国史域 AI 服务")
logger = logging.getLogger("uvicorn.error.ask.ai")


@app.get("/health")
def health() -> dict:
    return {"model_configured": settings.configured}


@app.post("/generate")
def generate(body: GenerateRequest) -> StreamingResponse:
    if not settings.configured:
        logger.error("[AI问史] 拒绝生成：任务=%s，模型或数据库未配置", body.run_id)
        raise HTTPException(503, "尚未配置问史模型")

    logger.info(
        "[AI问史] 收到生成请求：任务=%s，问题=%r，历史=%s，版本数=%d，版本ID=%s",
        body.run_id,
        body.question,
        body.history,
        len(body.version_ids),
        [str(value) for value in body.version_ids],
    )

    def stream() -> Iterator[str]:
        for event in generate_events(body):
            yield f"data: {json.dumps(event, ensure_ascii=False, separators=(',', ':'))}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
