import sqlglot
from sqlglot import exp

ALLOWED_FUNCTIONS = {
    "COUNT", "SUM", "AVG", "MIN", "MAX", "ROUND", "DATE_TRUNC",
    "TIMESTAMP_TRUNC", "COALESCE", "NULLIF", "CAST", "CASE", "IF",
    "EXTRACT", "ABS", "LOWER", "UPPER"
}

def validate_sql(sql: str) -> str:
    trees = sqlglot.parse(sql, read="postgres")
    if len(trees) != 1 or not isinstance(trees[0], exp.Select):
        raise ValueError("Exactly one SELECT is required")
    tree = trees[0]
    if any(tree.find_all(exp.Subquery, exp.CTE, exp.Into, exp.Lock, exp.SetOperation)):
        raise ValueError("Nested queries, CTEs, locks and set operations are disabled")
    tables = list(tree.find_all(exp.Table))
    if len(tables) != 1 or tables[0].name != "interactions" or tables[0].db not in ("", "public") or tables[0].catalog:
        raise ValueError("Only public.interactions is allowed")
    if not isinstance(tables[0].this, exp.Identifier):
        raise ValueError("Table functions are disabled")
    for func in tree.find_all(exp.Func):
        name = func.name.upper() if isinstance(func, exp.Anonymous) else func.sql_name()
        if name not in ALLOWED_FUNCTIONS:
            raise ValueError("Unsupported SQL function")
    if tree.args.get("offset"):
        raise ValueError("OFFSET is disabled")
    limit = tree.args.get("limit")
    if limit:
        value = limit.expression
        if not isinstance(value, exp.Literal) or not value.is_int or int(value.this) < 0:
            raise ValueError("LIMIT must be a nonnegative integer")
        count = min(int(value.this), 200)
    else:
        count = 200
    return tree.limit(count).sql(dialect="postgres")
