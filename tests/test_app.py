import pytest
from fastapi.testclient import TestClient

from app.database import initialize, scoped_connection
from app.main import app
from app.sql_guard import QueryRejected, execute_sql, validate_sql
from app.workflow import ask


@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "demo.sqlite")
    initialize(path)
    return path


def test_complete_workflow(db, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = ask("What is the average handle time by channel?", "acme", db)
    assert result["columns"] == ["channel", "average_handle_minutes"]
    assert result["rows"] == [["Call", 9.0], ["Chat", 5.0]]
    assert "Call" in result["answer"]


def test_tenant_isolation(db):
    with scoped_connection(db, "acme") as conn:
        _, rows = execute_sql(conn, "SELECT MAX(handle_minutes) AS max_minutes FROM interactions")
        assert rows == [[11.0]]
    with scoped_connection(db, "beta") as conn:
        _, rows = execute_sql(conn, "SELECT MAX(handle_minutes) AS max_minutes FROM interactions")
        assert rows == [[99.0]]


@pytest.mark.parametrize("sql", [
    "DELETE FROM interactions", "SELECT * FROM interactions", "SELECT tenant_id FROM customers",
    "SELECT customer_id FROM sqlite_master", "SELECT customer_id FROM customers; DROP TABLE customers",
    "WITH x AS (SELECT customer_id FROM customers) SELECT customer_id FROM x",
    "SELECT load_extension('evil') FROM customers",
    "SELECT customer_id FROM customers UNION SELECT customer_id FROM customers",
])
def test_guard_rejects_unsafe_sql(sql):
    with pytest.raises(QueryRejected):
        validate_sql(sql)


def test_response_limit(db):
    with scoped_connection(db, "acme") as conn:
        columns, rows = execute_sql(conn, "SELECT interaction_id FROM interactions ORDER BY interaction_id", max_rows=2)
    assert columns == ["interaction_id"]
    assert rows == [[101], [102]]


def test_api_auth_and_query(db, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", db)
    monkeypatch.setenv("APP_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    client = TestClient(app)
    assert client.post("/api/ask", json={"question": "contacts by channel"}).status_code == 401
    response = client.post("/api/ask", headers={"x-api-key": "test-key"}, json={"question": "contacts by channel"})
    assert response.status_code == 200
    assert response.json()["rows"] == [["Call", 3], ["Chat", 1]]


def test_runtime_authorizer_blocks_direct_unsafe_access(db):
    with scoped_connection(db, "acme") as conn:
        with pytest.raises(QueryRejected):
            execute_sql(conn, "SELECT hex(customer_id) FROM customers")
