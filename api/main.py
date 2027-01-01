from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from pipeline import MatchPipeline

app = FastAPI(title="case-match")
pipeline = MatchPipeline()


class MatchRequest(BaseModel):
    text: str  # 의뢰 글


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/requests")
def create_request(request: MatchRequest):
    try:
        return pipeline.run(request.text)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
