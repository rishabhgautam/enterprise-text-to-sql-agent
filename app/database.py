"""Sample data and request-local row isolation for the SQLite reference adapter."""
import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE customers (tenant_id TEXT NOT NULL, customer_id INTEGER NOT NULL,
 segment TEXT NOT NULL, service TEXT NOT NULL, PRIMARY KEY (tenant_id, customer_id));
CREATE TABLE interactions (tenant_id TEXT NOT NULL, interaction_id INTEGER NOT NULL,
 customer_id INTEGER NOT NULL, contact_date TEXT NOT NULL, channel TEXT NOT NULL,
 handle_minutes REAL NOT NULL, resolved INTEGER NOT NULL,
 PRIMARY KEY (tenant_id, interaction_id));
"""


def initialize(path: str) -> None:
    if Path(path).exists():
        return
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO customers VALUES (?,?,?,?)", [
            ("acme", 1, "Consumer", "Wireless"), ("acme", 2, "Business", "Fiber"),
            ("acme", 3, "Consumer", "Fiber"), ("beta", 4, "Business", "Wireless"),
        ])
        db.executemany("INSERT INTO interactions VALUES (?,?,?,?,?,?,?)", [
            ("acme", 101, 1, "2026-10-03", "Call", 9.0, 1),
            ("acme", 102, 1, "2026-10-04", "Chat", 5.0, 1),
            ("acme", 103, 2, "2026-10-05", "Call", 11.0, 0),
            ("acme", 104, 3, "2026-10-06", "Call", 7.0, 1),
            ("beta", 201, 4, "2026-10-07", "Call", 99.0, 0),
        ])


def scoped_connection(path: str, tenant_id: str) -> sqlite3.Connection:
    """Copy only this tenant's approved columns into a private in-memory database.

    This is a small-data reference adapter. Large production datasets need warehouse
    row policies, scoped credentials, and query cost controls instead.
    """
    private = sqlite3.connect(":memory:")
    private.executescript(SCHEMA)
    with sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True) as source:
        for table, columns in [
            ("customers", "tenant_id,customer_id,segment,service"),
            ("interactions", "tenant_id,interaction_id,customer_id,contact_date,channel,handle_minutes,resolved"),
        ]:
            rows = source.execute(f"SELECT {columns} FROM {table} WHERE tenant_id = ?", (tenant_id,)).fetchall()
            if rows:
                marks = ",".join("?" for _ in rows[0])
                private.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
    private.commit()
    return private
