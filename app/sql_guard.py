"""Static SQL policy plus a second, independent SQLite runtime policy."""
import sqlite3
import time

import sqlglot
from sqlglot import exp

from app.catalog import CATALOG


class QueryRejected(ValueError):
    pass


ALLOWED_FUNCTIONS = {"avg", "count", "sum", "min", "max", "round", "coalesce", "lower", "upper", "date", "strftime", "abs"}
ALLOWED_TABLES = set(CATALOG)
ALLOWED_COLUMNS = set().union(*(set(table.columns) for table in CATALOG.values()))


def validate_sql(sql: str) -> str:
    if len(sql) > 4000 or not sql.strip():
        raise QueryRejected("SQL is empty or too long")
    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except sqlglot.errors.ParseError as exc:
        raise QueryRejected("Invalid SQL syntax") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise QueryRejected("Only one SELECT statement is allowed")
    tree = statements[0]
    forbidden = (exp.Subquery, exp.Union, exp.Intersect, exp.Except, exp.With, exp.Into)
    if any(isinstance(node, forbidden) for node in tree.walk()):
        raise QueryRejected("Nested queries, set operations and CTEs are disabled")
    tables = {table.name.lower() for table in tree.find_all(exp.Table)}
    if not tables or not tables <= ALLOWED_TABLES:
        raise QueryRejected("Query references a table outside the approved catalog")
    aliases = {alias.alias.lower() for alias in tree.find_all(exp.Table)} | tables
    output_aliases = {alias.alias.lower() for alias in tree.find_all(exp.Alias)}
    for col in tree.find_all(exp.Column):
        if col.name.lower() not in ALLOWED_COLUMNS | output_aliases or col.table and col.table.lower() not in aliases:
            raise QueryRejected(f"Column is not approved: {col.sql()}")
    for fn in tree.find_all(exp.Func):
        if fn.sql_name().lower() not in ALLOWED_FUNCTIONS:
            raise QueryRejected(f"Function is not approved: {fn.sql_name()}")
    if any(isinstance(node, exp.Star) for node in tree.walk()):
        raise QueryRejected("Select explicit columns; SELECT * is disabled")
    # Normalization also removes comments and canonicalizes the dialect.
    return tree.sql(dialect="sqlite")


def execute_sql(connection: sqlite3.Connection, sql: str, max_rows: int = 100, timeout_seconds: float = 2.0) -> tuple[list[str], list[list]]:
    safe_sql = validate_sql(sql)
    deadline = time.monotonic() + timeout_seconds

    def policy(action: int, arg1: str | None, arg2: str | None, *_: object) -> int:
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and arg1 in ALLOWED_TABLES and arg2 in ALLOWED_COLUMNS | {""}:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in ALLOWED_FUNCTIONS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    connection.set_authorizer(policy)
    connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
    try:
        # Outer LIMIT caps the response; the progress handler caps expensive scans.
        cursor = connection.execute(f"SELECT * FROM ({safe_sql}) AS result LIMIT ?", (max_rows,))
        return [column[0] for column in cursor.description], [list(row) for row in cursor.fetchall()]
    except sqlite3.Error as exc:
        raise QueryRejected(f"Query could not run: {exc}") from exc
    finally:
        connection.set_authorizer(None)
        connection.set_progress_handler(None, 0)
