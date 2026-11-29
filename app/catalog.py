"""Curated semantic catalog; never discover arbitrary database objects at query time."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Table:
    name: str
    description: str
    columns: dict[str, str]


CATALOG = {
    "customers": Table("customers", "One row per customer; customer segment and service line.", {
        "customer_id": "Customer identifier; join to interactions.customer_id",
        "segment": "Consumer or Business",
        "service": "Wireless or Fiber",
    }),
    "interactions": Table("interactions", "One row per support contact; dates are ISO 8601.", {
        "interaction_id": "Unique contact identifier",
        "customer_id": "Customer identifier; join to customers.customer_id",
        "contact_date": "Contact date YYYY-MM-DD",
        "channel": "Call or Chat",
        "handle_minutes": "Agent handle time in minutes; AHT = AVG(handle_minutes)",
        "resolved": "1 if issue resolved, else 0",
    }),
}


def retrieve(question: str, k: int = 2) -> str:
    """Tiny lexical retriever over approved catalog metadata (no external index needed)."""
    words = set(question.lower().replace("_", " ").split())
    ranked = sorted(CATALOG.values(), key=lambda t:
        len(words & set((t.name + " " + t.description + " " + " ".join(t.columns) + " " + " ".join(t.columns.values())).lower().replace("_", " ").split())),
        reverse=True)
    selected = ranked[:k]
    return "\n".join(f"{t.name}: {t.description}\n" + "\n".join(f"  {c}: {d}" for c, d in t.columns.items()) for t in selected)
