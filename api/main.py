from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from db import engine
from pipeline import MatchPipeline

app = FastAPI(title="case-match")
pipeline = MatchPipeline()


class MatchRequest(BaseModel):
    text: str  # 의뢰 글


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def database_health():
    try:
        with engine.connect() as conn:
            version = conn.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="DB 연결 실패") from None
    if not version:
        raise HTTPException(status_code=503, detail="pgvector 설치 필요")
    return {"status": "ok", "pgvector": version}


@app.post("/v1/requests")
def create_request(request: MatchRequest):
    try:
        return pipeline.run(request.text)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
