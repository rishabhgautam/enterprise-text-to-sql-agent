# Enterprise Text-to-SQL Agent

A portfolio MVP for conversational telecom customer-care analytics. All data is synthetic.

## Architecture

```mermaid
flowchart LR
 U[Streamlit] --> A[FastAPI]
 A --> R[Schema and KPI context]
 R --> G[LangGraph SQL generation]
 G --> V[SQLGlot validation]
 V --> D[(PostgreSQL read-only role)]
 D --> A
```

The graph generates SQL, validates it, executes it with a restricted database role, and retries once after an error. Results are returned as a table with generated SQL and a bounded row count.

## Quick start

1. Copy .env.example to .env and set OPENAI_API_KEY and LLM_MODEL.
2. Run `docker compose up --build`.
3. Open http://localhost:8501. API documentation: http://localhost:8000/docs.

Example questions:
- What is average handle time by region?
- Which channel has the highest resolution rate?
- How many interactions occurred each month?

## Tests

Install requirements in Python 3.11 and run `python -m pytest`. The unit tests require no API key.

## Security and scope

Local demonstration only. Uses a dedicated read-only database role, a single allowlisted synthetic table, a SQL AST allowlist, statement timeout and maximum 200 rows. The API/UI ports bind to localhost. No authentication, tenant isolation, semantic vector retrieval or production observability yet. Do not connect to confidential databases or expose this service publicly. The schema context is deliberately static for the MVP. SQL execution correctness still needs an integration evaluation with the configured LLM.

## License

See LICENSE.
