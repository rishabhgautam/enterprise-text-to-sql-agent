import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.agent import agent

app = FastAPI(title="Enterprise Text-to-SQL Agent")

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/query")
def query(request: Question):
    try:
        result = agent.invoke({"question": request.question, "attempts": 0})
    except Exception:
        logging.exception("Agent request failed")
        raise HTTPException(503, "Agent unavailable. Check configuration.")
    if result.get("error"):
        raise HTTPException(422, result["error"])
    return {"sql": result["sql"], "rows": result["rows"], "row_count": len(result["rows"])}
