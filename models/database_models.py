"""
models/database_models.py - Database models for FindIt AI.

IMPORTANT: your project already defines its tables in database.py using
SQLAlchemy (users, items, matches). Lost and found reports share ONE table,
`items`, and are told apart by the `report_type` column ("Lost" or "Found").

To avoid duplicate tables, a second declarative Base, or a changed schema,
this file does NOT define any new tables. It:

  1. re-exports the existing classes   User, Item, Match, Notification, Base
  2. adds small read-only helpers      lost/found checks, queries, item_to_dict
  3. adds check_schema()               compares the real database file with the
                                       models WITHOUT changing anything

Import direction (no circular imports):
    config  <-  database  <-  models.database_models
database.py never imports from models/.
"""

import config
import database
from database import Base, Item, Match, Notification, User, engine, get_session
from sqlalchemy import inspect as sa_inspect

REPORT_LOST = "Lost"
REPORT_FOUND = "Found"

# Statuses of reports that can still be matched (a Recovered item is finished)
MATCHABLE_STATUSES = ("Open", "Matched")


# ---------------------------------------------------------------------------
# 1. Small helpers on report types
# ---------------------------------------------------------------------------
def is_lost(item):
    """True if the item is a Lost report."""
    return getattr(item, "report_type", None) == REPORT_LOST


def is_found(item):
    """True if the item is a Found report."""
    return getattr(item, "report_type", None) == REPORT_FOUND


def opposite_type(report_type):
    """'Lost' -> 'Found' and 'Found' -> 'Lost'. Anything else returns None."""
    if report_type == REPORT_LOST:
        return REPORT_FOUND
    if report_type == REPORT_FOUND:
        return REPORT_LOST
    return None


# ---------------------------------------------------------------------------
# 2. Read-only queries (they reuse database.get_items)
# ---------------------------------------------------------------------------
def get_lost_items(user_id=None, status=None):
    """All Lost reports (newest first). user_id and status are optional filters."""
    return database.get_items(report_type=REPORT_LOST, status=status, user_id=user_id)


def get_found_items(user_id=None, status=None):
    """All Found reports (newest first). user_id and status are optional filters."""
    return database.get_items(report_type=REPORT_FOUND, status=status, user_id=user_id)


def get_user_items(user_id):
    """Every report (lost and found) made by one user."""
    if user_id is None:
        return []
    return database.get_items(user_id=user_id)


def get_match_candidates(item, exclude_own=True):
    """
    Reports of the OPPOSITE type that can still be matched with `item`.
    By default the user's own reports are left out (you cannot find your own
    lost item with your own found report).
    """
    wanted_type = opposite_type(getattr(item, "report_type", None))
    if wanted_type is None:
        return []

    candidates = []
    for status in MATCHABLE_STATUSES:
        candidates.extend(database.get_items(report_type=wanted_type, status=status))

    if exclude_own:
        candidates = [c for c in candidates if c.user_id != item.user_id]
    candidates.sort(key=lambda c: c.item_id)
    return candidates


def item_to_dict(item):
    """
    Plain dictionary of one item (dates as text). Contact details are NOT
    included, so the result is safe to show to other users.
    """
    if item is None:
        return {}
    item_date = getattr(item, "item_date", None)
    created_at = getattr(item, "created_at", None)
    return {
        "item_id": item.item_id,
        "user_id": item.user_id,
        "report_type": item.report_type,
        "item_name": item.item_name,
        "description": item.description,
        "category": item.category,
        "location_name": item.location_name,
        "location_details": item.location_details,
        "latitude": item.latitude,
        "longitude": item.longitude,
        "item_date": item_date.isoformat() if item_date else None,
        "status": item.status,
        "image_path": item.image_path,
        "created_at": created_at.isoformat() if created_at else None,
    }


# ---------------------------------------------------------------------------
# 3. Schema check (read-only: it never creates, alters or deletes anything)
# ---------------------------------------------------------------------------
def check_schema():
    """
    Compare the models with the real SQLite database file.

    Returns {"ok": bool, "missing_tables": [...], "missing_columns": {table: [...]}}.
    Nothing is changed in the database.
    """
    inspector = sa_inspect(engine)
    existing_tables = set(inspector.get_table_names())

    missing_tables = []
    missing_columns = {}
    for table_name, table in Base.metadata.tables.items():
        if table_name not in existing_tables:
            missing_tables.append(table_name)
            continue
        real_columns = {column["name"] for column in inspector.get_columns(table_name)}
        missing = [column.name for column in table.columns if column.name not in real_columns]
        if missing:
            missing_columns[table_name] = missing

    return {
        "ok": not missing_tables and not missing_columns,
        "missing_tables": missing_tables,
        "missing_columns": missing_columns,
    }


__all__ = [
    "Base", "Item", "Match", "Notification", "User", "engine", "get_session",
    "REPORT_LOST", "REPORT_FOUND", "MATCHABLE_STATUSES",
    "is_lost", "is_found", "opposite_type",
    "get_lost_items", "get_found_items", "get_user_items", "get_match_candidates",
    "item_to_dict", "check_schema",
]


if __name__ == "__main__":
    print("Database file :", config.DATABASE_PATH)
    print("Tables        :", ", ".join(Base.metadata.tables.keys()))
    print("Schema check  :", check_schema())
    print("Lost reports  :", len(get_lost_items()))
    print("Found reports :", len(get_found_items()))