# Enterprise conversational analytics agent

A runnable reference implementation of governed text to SQL analytics. LangGraph orchestrates **catalog retrieval → SQL generation → validation → tenant-scoped execution → answer narration**. An offline sample mode works without an LLM key; configuring `OPENAI_API_KEY` enables general natural-language questions through structured model output. The UI displays the SQL and returned data for review.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 and enter `local-demo-key`. Try “What is the average handle time by channel?”, “Show resolution rate by channel”, “Count contacts by channel”, “Customers by service”, or “Customers by segment”. The sample database is created on first request; delete `demo.sqlite` to reset it. The offline generator supports only those question families and reports unsupported requests explicitly.

Or call the API:

```bash
curl -s http://127.0.0.1:8000/api/ask \
  -H 'content-type: application/json' -H 'x-api-key: local-demo-key' \
  -d '{"question":"What is the average handle time by channel?"}'
```

For LLM mode set `OPENAI_API_KEY` and optionally `OPENAI_MODEL`. Before exposing the server beyond localhost, set a unique `APP_API_KEY`, use TLS and an identity-aware API gateway, and protect your model key. Optionally set `BETA_API_KEY` to query the separate sample tenant. Credentials select the tenant on the server; clients cannot supply a tenant identifier in the request. The demo key is for localhost only.

## Architecture and trust boundaries

```mermaid
flowchart TD
  A[Authenticated question] --> B[Catalog retrieval]
  B --> C[SQL proposal]
  C --> D[AST policy validation]
  D --> E[Scoped SQLite snapshot]
  E --> F[Bounded read execution]
  F --> G[Answer and visible SQL]
```

The curated catalog documents metrics and joins. `app/catalog.py` contains a small lexical retriever; replace it with embedding search when the catalog grows. `app/workflow.py` implements the LangGraph workflow and a structured-output LLM proposal. `app/sql_guard.py` requires a single approved SELECT, checks tables, columns and functions, disallows CTEs, unions and subqueries, then applies an independent SQLite authorizer, execution deadline and 100-row response cap. `app/database.py` creates an in-memory copy of only the authenticated tenant's approved columns. The model cannot query the underlying database directly. `app/main.py` provides `/api/ask`, `/health`, `/docs`, and the local browser UI.

**Scope:** This is a working reference application on a tiny synthetic dataset. Snapshot copying is unsuitable for millions of rows or 10,000 concurrent users. For a real warehouse, replace the adapter with scoped service identities, warehouse-enforced row and column policies, query cost estimates, audit logs, rate limits, secret management, and per-user SSO. Test the SQL dialect and model outputs against your actual catalog before deployment. The LLM may still propose an incorrect but syntactically valid metric; business definitions and human review matter.

## Tests

```bash
pytest -q
```

Tests cover the complete offline LangGraph path, API authentication, tenant isolation, blocked SQL, runtime function rejection and response limits.
