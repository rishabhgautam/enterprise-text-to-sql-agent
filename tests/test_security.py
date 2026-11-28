import pytest
from app.security import validate_sql

def test_valid():
    assert "LIMIT 200" in validate_sql("SELECT region, AVG(handle_time_minutes) FROM public.interactions GROUP BY region")

def test_limit():
    assert "LIMIT 10" in validate_sql("SELECT region FROM interactions LIMIT 10")

@pytest.mark.parametrize("sql", [
    "DELETE FROM interactions",
    "SELECT * FROM interactions; DROP TABLE interactions",
    "SELECT * FROM pg_catalog.pg_class",
    "SELECT pg_sleep(10) FROM interactions",
    "SELECT * INTO new_table FROM interactions",
    "SELECT * FROM interactions FOR UPDATE",
    "SELECT * FROM interactions JOIN interactions i ON true",
])
def test_rejected(sql):
    with pytest.raises(ValueError):
        validate_sql(sql)
