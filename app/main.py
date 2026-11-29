"""HTTP API; API credentials select tenant server-side, never from request JSON."""
import hmac
import os

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.database import initialize
from app.sql_guard import QueryRejected
from app.workflow import ask

app = FastAPI(title="Conversational Analytics", version="0.1.0")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class Answer(BaseModel):
    answer: str
    sql: str
    columns: list[str]
    rows: list[list]


def tenant(x_api_key: str = Header(default="")) -> str:
    keys = {"acme": os.getenv("APP_API_KEY", "local-demo-key")}
    if os.getenv("BETA_API_KEY"):
        keys["beta"] = os.environ["BETA_API_KEY"]
    for name, key in keys.items():
        if hmac.compare_digest(x_api_key, key):
            return name
    raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/ask", response_model=Answer)
def query(body: Question, tenant_id: str = Depends(tenant)):
    path = os.getenv("DATABASE_PATH", "demo.sqlite")
    initialize(path)
    try:
        result = ask(body.question, tenant_id, path)
    except QueryRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Answer(answer=result["answer"], sql=result["sql"], columns=result["columns"], rows=result["rows"])


@app.get("/", response_class=HTMLResponse)
def home():
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conversational Analytics</title><style>body{font:16px system-ui;background:#f4f7fb;color:#152236;margin:0}main{max-width:920px;margin:45px auto;padding:26px;background:white;border-radius:16px;box-shadow:0 8px 25px #c7d3e366}input,button{font:inherit;padding:12px;border:1px solid #bdc9d8;border-radius:8px}input{width:100%;box-sizing:border-box;margin:8px 0 18px}button{background:#1559bb;color:white;cursor:pointer}table{border-collapse:collapse;width:100%;margin-top:12px}td,th{border-bottom:1px solid #d8e0eb;padding:9px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf2f8;padding:14px;border-radius:8px}.hint{color:#536477}</style>
<main><h1>Conversational Analytics</h1><p class="hint">Try “What is the average handle time by channel?” or “Show resolution rate by channel.”</p><label>API key<input id="key" type="password" placeholder="local-demo-key"></label><label>Business question<input id="question" value="What is the average handle time by channel?"></label><button id="ask">Ask</button><p id="status" role="status"></p><h2>Answer</h2><p id="answer"></p><h2>Validated SQL</h2><pre id="sql"></pre><h2>Results</h2><div id="results"></div></main>
<script>document.getElementById('ask').onclick=async()=>{let status=document.getElementById('status');status.textContent='Running…';try{let response=await fetch('/api/ask',{method:'POST',headers:{'content-type':'application/json','x-api-key':document.getElementById('key').value},body:JSON.stringify({question:document.getElementById('question').value})});let data=await response.json();if(!response.ok)throw Error(data.detail||'Request failed');document.getElementById('answer').textContent=data.answer;document.getElementById('sql').textContent=data.sql;let table=document.createElement('table');let header=table.insertRow();for(let c of data.columns){let th=document.createElement('th');th.textContent=c;header.append(th)}for(let row of data.rows){let tr=table.insertRow();for(let value of row){let td=tr.insertCell();td.textContent=value===null?'':String(value)}}document.getElementById('results').replaceChildren(table);status.textContent='Done'}catch(e){status.textContent=e.message}}</script></html>"""
