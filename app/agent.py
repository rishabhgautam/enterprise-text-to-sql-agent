import os
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from openai import OpenAI
import psycopg
from psycopg.rows import dict_row
from app.context import SCHEMA
from app.security import validate_sql

class State(TypedDict, total=False):
    question: str
    sql: str
    rows: list[dict]
    error: str
    attempts: int

def generate(state: State):
    client = OpenAI(timeout=20, max_retries=0)
    response = client.chat.completions.create(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        messages=[
            {"role": "system", "content": "Generate one PostgreSQL SELECT only, without markdown. If unsupported, return UNSUPPORTED. Never invent schema.\n" + SCHEMA},
            {"role": "user", "content": state["question"] + ("\nPrevious SQL was rejected; use a simpler valid query." if state.get("error") else "")}
        ],
    )
    return {"sql": (response.choices[0].message.content or "").strip(),
            "attempts": state.get("attempts", 0)+1, "error": "", "rows": []}

def execute(state: State):
    try:
        sql = validate_sql(state["sql"])
        with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL statement_timeout = '5s'")
                cur.execute(sql)
                return {"sql": sql, "rows": cur.fetchall(), "error": ""}
    except (ValueError, psycopg.Error) as exc:
        return {"error": "Query rejected or execution failed.", "rows": []}
    except Exception:
        return {"error": "Unable to process query.", "rows": []}

def route(state: State):
    return "generate" if state.get("error") and state["attempts"] < 2 else END

graph = StateGraph(State)
graph.add_node("generate", generate)
graph.add_node("execute", execute)
graph.add_edge(START, "generate")
graph.add_edge("generate", "execute")
graph.add_conditional_edges("execute", route)
agent = graph.compile()
