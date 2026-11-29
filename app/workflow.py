"""LangGraph retrieve -> generate -> validate -> execute -> narrate workflow."""
import os
from typing import TypedDict

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from app.catalog import retrieve
from app.database import scoped_connection
from app.sql_guard import QueryRejected, execute_sql, validate_sql


class State(TypedDict, total=False):
    question: str
    tenant_id: str
    database_path: str
    schema: str
    sql: str
    columns: list[str]
    rows: list[list]
    answer: str
    error: str


class SqlProposal(BaseModel):
    sql: str = Field(description="A single SQLite SELECT using approved columns and tables")


def model():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0, timeout=20, max_retries=1)


def retrieve_node(state: State) -> dict:
    return {"schema": retrieve(state["question"])}


def demo_sql(question: str) -> str:
    """Explicitly limited offline examples, never an arbitrary natural language parser."""
    q = question.lower()
    if any(word in q for word in ("average handle", "aht")):
        return "SELECT channel, ROUND(AVG(handle_minutes), 2) AS average_handle_minutes FROM interactions GROUP BY channel ORDER BY channel"
    if "resolution" in q or "resolved" in q:
        return "SELECT channel, COUNT(interaction_id) AS contacts, ROUND(100.0 * AVG(resolved), 1) AS resolution_pct FROM interactions GROUP BY channel ORDER BY channel"
    if "service" in q or "fiber" in q or "wireless" in q:
        return "SELECT service, COUNT(customer_id) AS customers FROM customers GROUP BY service ORDER BY customers DESC"
    if "segment" in q:
        return "SELECT segment, COUNT(customer_id) AS customers FROM customers GROUP BY segment ORDER BY customers DESC"
    if "channel" in q or "contact" in q or "interaction" in q:
        return "SELECT channel, COUNT(interaction_id) AS contacts FROM interactions GROUP BY channel ORDER BY contacts DESC"
    raise QueryRejected("Offline demo supports AHT, resolution, service, segment, and channel questions. Configure OPENAI_API_KEY for other questions.")


def generate_node(state: State) -> dict:
    if not os.getenv("OPENAI_API_KEY"):
        return {"sql": demo_sql(state["question"])}
    llm = model().with_structured_output(SqlProposal, method="function_calling")
    response = llm.invoke([
        ("system", "You generate SQLite SELECT queries. Use only catalog tables and columns. Never use tenant_id. Never use SELECT *, subqueries, CTEs, or unapproved functions. Return one query. Do not invent columns. Dates are stored YYYY-MM-DD. AHT is AVG(handle_minutes). Your query runs only against data authorized for the caller."),
        ("human", f"Catalog:\n{state['schema']}\n\nBusiness question: {state['question']}"),
    ])
    return {"sql": response.sql}


def validate_node(state: State) -> dict:
    return {"sql": validate_sql(state["sql"])}


def execute_node(state: State) -> dict:
    with scoped_connection(state["database_path"], state["tenant_id"]) as conn:
        columns, rows = execute_sql(conn, state["sql"])
    return {"columns": columns, "rows": rows}


def narrate_node(state: State) -> dict:
    rows = state["rows"]
    if not rows:
        return {"answer": "No matching records were found in your authorized data."}
    if not os.getenv("OPENAI_API_KEY"):
        lines = [", ".join(f"{name}: {value}" for name, value in zip(state["columns"], row)) for row in rows[:5]]
        return {"answer": "; ".join(lines) + (f" (showing 5 of {len(rows)} rows)" if len(rows) > 5 else "")}
    result = model().invoke([
        ("system", "Explain the returned data concisely. Use only values present in the results. State when results are empty or limited. Never infer causes or claim actions were taken."),
        ("human", f"Question: {state['question']}\nColumns: {state['columns']}\nRows: {rows[:20]}\nTotal returned rows: {len(rows)} (maximum 100)."),
    ])
    return {"answer": str(result.content)}


builder = StateGraph(State)
for name, fn in [("retrieve", retrieve_node), ("generate", generate_node), ("validate", validate_node), ("execute", execute_node), ("narrate", narrate_node)]:
    builder.add_node(name, fn)
builder.set_entry_point("retrieve")
builder.add_edge("retrieve", "generate")
builder.add_edge("generate", "validate")
builder.add_edge("validate", "execute")
builder.add_edge("execute", "narrate")
builder.add_edge("narrate", END)
graph = builder.compile()


def ask(question: str, tenant_id: str, database_path: str) -> State:
    if not question.strip() or len(question) > 500:
        raise QueryRejected("Question must contain 1 to 500 characters")
    return graph.invoke({"question": question, "tenant_id": tenant_id, "database_path": database_path})
