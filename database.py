"""
database.py - SQLite database for FindIt AI, managed with SQLAlchemy.

Tables:
    users    - registered people
    items    - lost and found reports
    matches  - possible matches between a lost item and a found item
    notifications - unread/read match notifications for each participant

Install the requirement once:   pip install sqlalchemy
"""

import hashlib
import hmac
import os
from contextlib import contextmanager
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    inspect as sa_inspect,
    select,
    text,
)
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import declarative_base, joinedload, relationship, sessionmaker

import config

# ---------------------------------------------------------------------------
# 1. ENGINE AND SESSION SETUP
# ---------------------------------------------------------------------------
engine = create_engine(
    config.DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},   # Streamlit runs code in several threads
)


@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    """SQLite ignores foreign keys unless we switch them on for each connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()


def utc_now():
    """Current time in UTC (used as the default for created_at)."""
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# 2. TABLE DEFINITIONS
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    items = relationship("Item", back_populates="owner", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.user_id}: {self.email}>"


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("report_type IN ('Lost', 'Found')", name="ck_items_report_type"),
        CheckConstraint("status IN ('Open', 'Matched', 'Recovered')", name="ck_items_status"),
    )

    item_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"),
                     nullable=False, index=True)
    item_name = Column(String(150), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(60), nullable=False)
    image_path = Column(String(500), nullable=True)
    report_type = Column(String(10), nullable=False, index=True)    # Lost or Found
    location_name = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_details = Column(Text, nullable=True)         # exact place (found items)
    item_date = Column(Date, nullable=False)       # date it was lost or found
    status = Column(String(15), nullable=False, default=config.DEFAULT_ITEM_STATUS, index=True)
    contact_name = Column(String(100), nullable=True)      # how to reach the reporter
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(30), nullable=True)
    custody_status = Column(String(60), nullable=True)     # where a found item is now
    created_at = Column(DateTime, nullable=False, default=utc_now)

    owner = relationship("User", back_populates="items")

    def __repr__(self):
        return f"<Item {self.item_id}: {self.report_type} - {self.item_name}>"


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("lost_item_id", "found_item_id", name="uq_matches_pair"),
        CheckConstraint("lost_item_id != found_item_id", name="ck_matches_different_items"),
    )

    match_id = Column(Integer, primary_key=True, autoincrement=True)
    lost_item_id = Column(Integer, ForeignKey("items.item_id", ondelete="CASCADE"),
                          nullable=False, index=True)
    found_item_id = Column(Integer, ForeignKey("items.item_id", ondelete="CASCADE"),
                           nullable=False, index=True)
    text_score = Column(Float, nullable=False, default=0.0)
    image_score = Column(Float, nullable=False, default=0.0)
    location_score = Column(Float, nullable=False, default=0.0)
    final_score = Column(Float, nullable=False, default=0.0)   # weighted combination
    created_at = Column(DateTime, nullable=False, default=utc_now)

    lost_item = relationship("Item", foreign_keys=[lost_item_id])
    found_item = relationship("Item", foreign_keys=[found_item_id])

    def __repr__(self):
        return f"<Match {self.match_id}: lost={self.lost_item_id} found={self.found_item_id}>"


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "match_id", name="uq_notifications_user_match"),
    )

    notification_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"),
                     nullable=False, index=True)
    match_id = Column(Integer, ForeignKey("matches.match_id", ondelete="CASCADE"),
                      nullable=False, index=True)
    recipient_item_id = Column(Integer, ForeignKey("items.item_id", ondelete="CASCADE"),
                               nullable=False)
    other_item_id = Column(Integer, ForeignKey("items.item_id", ondelete="CASCADE"),
                            nullable=False)
    notification_type = Column(String(20), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    match = relationship("Match")
    recipient_item = relationship("Item", foreign_keys=[recipient_item_id])
    other_item = relationship("Item", foreign_keys=[other_item_id])


# ---------------------------------------------------------------------------
# 3. SESSION HELPER AND DATABASE CREATION
# ---------------------------------------------------------------------------
@contextmanager
def get_session():
    """
    Usage:
        with get_session() as session:
            ...
    Saves (commits) on success and undoes (rolls back) if an error happens.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# Columns added after the first version of the project: name -> SQL type
NEW_ITEM_COLUMNS = {
    "contact_name": "VARCHAR(100)",
    "contact_email": "VARCHAR(255)",
    "contact_phone": "VARCHAR(30)",
    "location_details": "TEXT",
    "custody_status": "VARCHAR(60)",
}


def add_missing_item_columns():
    """
    create_all() never changes a table that already exists, so an older
    findit_ai.db would lack the contact columns. This adds them (keeping all
    existing data). Safe to call many times.
    """
    existing = {column["name"] for column in sa_inspect(engine).get_columns("items")}
    with engine.begin() as connection:
        for name, sql_type in NEW_ITEM_COLUMNS.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE items ADD COLUMN {name} {sql_type}"))


def init_db():
    """Create all tables if they do not exist yet. Safe to call many times."""
    config.create_required_folders()
    notifications_table_missing = "notifications" not in sa_inspect(engine).get_table_names()
    Base.metadata.create_all(bind=engine)
    add_missing_item_columns()
    if notifications_table_missing:
        backfill_match_notifications()


def backfill_match_notifications():
    """Notify participants about matches saved before the notifications table existed."""
    with get_session() as session:
        matches = (
            session.query(Match)
            .options(joinedload(Match.lost_item), joinedload(Match.found_item))
            .all()
        )
        for match in matches:
            _ensure_match_notifications(session, match, match.lost_item, match.found_item)


# ---------------------------------------------------------------------------
# 4. PASSWORD HELPERS (standard library only, no extra packages)
# ---------------------------------------------------------------------------
def hash_password(password):
    """Return 'salt$hash' using PBKDF2-SHA256 with a random salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, config.PASSWORD_HASH_ITERATIONS
    )
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    """Check a plain password against a stored 'salt$hash' string."""
    try:
        salt_hex, digest_hex = stored_hash.split("$")
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, config.PASSWORD_HASH_ITERATIONS
    )
    return hmac.compare_digest(actual, expected)


# ---------------------------------------------------------------------------
# 5. USER FUNCTIONS
# ---------------------------------------------------------------------------
def create_user(name, email, password):
    """Register a new user. Raises ValueError for bad input or a duplicate email."""
    name = name.strip()
    email = email.strip().lower()

    if not name:
        raise ValueError("Name is required.")
    if "@" not in email or "." not in email:
        raise ValueError("Please enter a valid email address.")
    if len(password) < config.MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")

    user = User(name=name, email=email, password_hash=hash_password(password))
    try:
        with get_session() as session:
            session.add(user)
    except IntegrityError:
        raise ValueError("An account with this email already exists.")
    return user


def get_user_by_email(email):
    with get_session() as session:
        return session.query(User).filter(User.email == email.strip().lower()).first()


def get_user_by_id(user_id):
    with get_session() as session:
        return session.get(User, user_id)


def authenticate_user(email, password):
    """Return the User if the email and password are correct, otherwise None."""
    user = get_user_by_email(email)
    if user and verify_password(password, user.password_hash):
        return user
    return None


# ---------------------------------------------------------------------------
# 6. ITEM FUNCTIONS
# ---------------------------------------------------------------------------
def add_item(user_id, item_name, description, category, report_type, location_name,
             item_date, image_path=None, latitude=None, longitude=None,
             contact_name=None, contact_email=None, contact_phone=None,
             location_details=None, custody_status=None):
    """Save a new lost or found report. item_date must be a datetime.date."""
    if report_type not in config.REPORT_TYPES:
        raise ValueError(f"report_type must be one of {config.REPORT_TYPES}.")
    if not item_name.strip() or not description.strip() or not location_name.strip():
        raise ValueError("Item name, description and location are required.")
    if not isinstance(item_date, date):
        raise ValueError("item_date must be a date.")
    if custody_status and custody_status not in config.FOUND_CUSTODY_OPTIONS:
        raise ValueError(f"custody_status must be one of {config.FOUND_CUSTODY_OPTIONS}.")

    item = Item(
        user_id=user_id,
        item_name=item_name.strip(),
        description=description.strip(),
        category=category,
        image_path=image_path,
        report_type=report_type,
        location_name=location_name.strip(),
        latitude=latitude,
        longitude=longitude,
        item_date=item_date,
        status=config.DEFAULT_ITEM_STATUS,
        contact_name=contact_name.strip() if contact_name else None,
        contact_email=contact_email.strip().lower() if contact_email else None,
        contact_phone=contact_phone.strip() if contact_phone else None,
        location_details=location_details.strip() if location_details else None,
        custody_status=custody_status or None,
    )
    with get_session() as session:
        session.add(item)
    return item


def get_item(item_id):
    with get_session() as session:
        return session.get(Item, item_id)


def get_items(report_type=None, status=None, user_id=None):
    """Return items, newest first. Every filter is optional."""
    with get_session() as session:
        query = session.query(Item)
        if report_type:
            query = query.filter(Item.report_type == report_type)
        if status:
            query = query.filter(Item.status == status)
        if user_id:
            query = query.filter(Item.user_id == user_id)
        return query.order_by(Item.created_at.desc()).all()


def update_item_status(item_id, new_status):
    """Change an item's status. Returns True if the item was found."""
    if new_status not in config.ITEM_STATUSES:
        raise ValueError(f"status must be one of {config.ITEM_STATUSES}.")
    with get_session() as session:
        item = session.get(Item, item_id)
        if item is None:
            return False
        item.status = new_status
        return True


# Fields a user may change through update_item(), and which may be left empty
EDITABLE_ITEM_FIELDS = {
    "item_name", "description", "category", "location_name", "item_date",
    "image_path", "contact_name", "contact_email", "contact_phone",
    "location_details", "custody_status", "status",
}
OPTIONAL_ITEM_FIELDS = {
    "image_path", "contact_name", "contact_email", "contact_phone",
    "location_details", "custody_status",
}


def update_item(item_id, user_id, **changes):
    """
    Update the given fields of an item that belongs to user_id.
    Returns True if updated, False if the item does not exist or is not theirs.
    Raises ValueError for unknown fields or invalid values.
    """
    unknown = set(changes) - EDITABLE_ITEM_FIELDS
    if unknown:
        raise ValueError(f"These fields cannot be edited: {', '.join(sorted(unknown))}.")

    cleaned = {}
    for field, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        if field == "contact_email" and value:
            value = value.lower()
        if value in ("", None):
            if field not in OPTIONAL_ITEM_FIELDS:
                raise ValueError(f"{field.replace('_', ' ').capitalize()} is required.")
            value = None
        cleaned[field] = value

    if "item_date" in cleaned and not isinstance(cleaned["item_date"], date):
        raise ValueError("item_date must be a date.")
    if "status" in cleaned and cleaned["status"] not in config.ITEM_STATUSES:
        raise ValueError(f"status must be one of {config.ITEM_STATUSES}.")
    if cleaned.get("custody_status") and cleaned["custody_status"] not in config.FOUND_CUSTODY_OPTIONS:
        raise ValueError(f"custody_status must be one of {config.FOUND_CUSTODY_OPTIONS}.")

    with get_session() as session:
        item = session.get(Item, item_id)
        if item is None or item.user_id != user_id:
            return False
        for field, value in cleaned.items():
            setattr(item, field, value)
        return True


def delete_item(item_id, user_id=None):
    """
    Delete an item (and its matches). Returns True if it was deleted.
    If user_id is given, the item is deleted only when it belongs to that user.
    """
    with get_session() as session:
        item = session.get(Item, item_id)
        if item is None:
            return False
        if user_id is not None and item.user_id != user_id:
            return False
        session.delete(item)
        return True


# ---------------------------------------------------------------------------
# 7. MATCH FUNCTIONS
# ---------------------------------------------------------------------------
def calculate_final_score(text_score, image_score, location_score):
    """Combine the three scores using the weights from config.py."""
    weights = config.MATCH_WEIGHTS
    return round(
        text_score * weights["text"]
        + image_score * weights["image"]
        + location_score * weights["location"],
        4,
    )


def create_match(lost_item_id, found_item_id, text_score=0.0, image_score=0.0,
                 location_score=0.0, final_score=None):
    """
    Save a possible match. Returns the existing Match (updated with the new
    scores) if this lost/found pair was already stored. When final_score is
    provided, store the matching engine's calculated score; otherwise calculate
    it from the three component scores for existing callers.
    """
    if final_score is None:
        final_score = calculate_final_score(text_score, image_score, location_score)
    else:
        final_score = round(float(final_score), 4)

    with get_session() as session:
        lost = session.get(Item, lost_item_id)
        found = session.get(Item, found_item_id)
        if lost is None or found is None:
            raise ValueError("Both items must exist.")
        if lost.report_type != "Lost" or found.report_type != "Found":
            raise ValueError("First item must be a Lost report and second a Found report.")

        match = (
            session.query(Match)
            .filter(Match.lost_item_id == lost_item_id, Match.found_item_id == found_item_id)
            .first()
        )
        if match is None:
            match = Match(lost_item_id=lost_item_id, found_item_id=found_item_id)
            session.add(match)
        match.text_score = text_score
        match.image_score = image_score
        match.location_score = location_score
        match.final_score = final_score
        session.flush()
        _ensure_match_notifications(session, match, lost, found)
    return match


def _ensure_match_notifications(session, match, lost_item, found_item):
    """Create one unread notification per distinct item owner, without duplicates."""
    if lost_item.user_id == found_item.user_id:
        return

    recipients = (
        (
            lost_item.user_id,
            lost_item.item_id,
            found_item.item_id,
            "lost_match",
            "Great news! Your lost item has matched an item reported as found by another user.",
        ),
        (
            found_item.user_id,
            found_item.item_id,
            lost_item.item_id,
            "found_match",
            "Your found item matches an item reported lost by another user. "
            "You may be able to return it to its owner.",
        ),
    )
    for user_id, recipient_item_id, other_item_id, notification_type, message in recipients:
        session.execute(
            sqlite_insert(Notification)
            .values(
                user_id=user_id,
                match_id=match.match_id,
                recipient_item_id=recipient_item_id,
                other_item_id=other_item_id,
                notification_type=notification_type,
                message=message,
                is_read=False,
                created_at=utc_now(),
            )
            .on_conflict_do_nothing(index_elements=["user_id", "match_id"])
        )


def get_matches_for_item(item_id):
    """All matches that involve this item (as lost or found), best score first."""
    with get_session() as session:
        return (
            session.query(Match)
            .filter((Match.lost_item_id == item_id) | (Match.found_item_id == item_id))
            .order_by(Match.final_score.desc())
            .all()
        )


def get_unread_notification_count(user_id):
    """Return the number of unread notifications belonging to this user."""
    if user_id is None:
        return 0
    with get_session() as session:
        return (
            session.query(Notification.notification_id)
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .count()
        )


def get_notifications_for_user(user_id, limit=50):
    """
    Return notification and matched-item details for the user who owns them.
    Contact data is taken from the matched item's owner and item contact phone;
    password/account credential fields are never returned.
    """
    if user_id is None:
        return []

    with get_session() as session:
        notifications = (
            session.query(Notification)
            .options(
                joinedload(Notification.match)
                .joinedload(Match.lost_item)
                .joinedload(Item.owner),
                joinedload(Notification.match)
                .joinedload(Match.found_item)
                .joinedload(Item.owner),
                joinedload(Notification.recipient_item),
                joinedload(Notification.other_item).joinedload(Item.owner),
            )
            .filter(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.notification_id.desc())
            .limit(limit)
            .all()
        )

        results = []
        for notification in notifications:
            match = notification.match
            recipient = notification.recipient_item
            other = notification.other_item
            if (
                match is None
                or recipient is None
                or other is None
                or recipient.user_id != user_id
                or other.user_id == user_id
                or user_id not in (match.lost_item.user_id, match.found_item.user_id)
                or {recipient.item_id, other.item_id}
                != {match.lost_item_id, match.found_item_id}
            ):
                continue

            other_owner = other.owner
            results.append({
                "notification_id": notification.notification_id,
                "match_id": match.match_id,
                "notification_type": notification.notification_type,
                "message": notification.message,
                "is_read": notification.is_read,
                "created_at": notification.created_at,
                "match_status": "Matched",
                "final_score": match.final_score,
                "recipient_item": {
                    "item_name": recipient.item_name,
                    "report_type": recipient.report_type,
                },
                "matched_item": {
                    "item_name": other.item_name,
                    "description": other.description,
                    "category": other.category,
                    "image_path": other.image_path,
                    "report_type": other.report_type,
                    "location_name": other.location_name,
                    "location_details": other.location_details,
                    "item_date": other.item_date,
                },
                "matched_person": {
                    "name": other_owner.name if other_owner else None,
                    "email": other_owner.email if other_owner else None,
                    "phone": other.contact_phone,
                },
            })
        return results


def mark_notification_read(user_id, notification_id):
    """Mark a notification read only when the user is a match participant."""
    if user_id is None:
        return False

    with get_session() as session:
        notification = (
            session.query(Notification)
            .filter(
                Notification.notification_id == notification_id,
                Notification.user_id == user_id,
            )
            .first()
        )
        if notification is None:
            return False

        match = session.get(Match, notification.match_id)
        recipient = session.get(Item, notification.recipient_item_id)
        other = session.get(Item, notification.other_item_id)
        if (
            match is None
            or recipient is None
            or other is None
            or recipient.user_id != user_id
            or other.user_id == user_id
            or user_id not in (match.lost_item.user_id, match.found_item.user_id)
            or {recipient.item_id, other.item_id}
            != {match.lost_item_id, match.found_item_id}
        ):
            return False

        notification.is_read = True
        return True


def get_match_count_for_user(user_id):
    """Count unique saved matches involving any item owned by the user."""
    if user_id is None:
        return 0

    with get_session() as session:
        own_item_ids = select(Item.item_id).where(Item.user_id == user_id)
        return (
            session.query(Match.match_id)
            .filter(
                Match.lost_item_id.in_(own_item_ids)
                | Match.found_item_id.in_(own_item_ids)
            )
            .count()
        )


def get_match_summary_for_user(user_id):
    """
    One-query summary for the My Items cards:
        {item_id: {"count": number_of_matches, "best": best_final_score}}
    Only the user's own items appear as keys.
    """
    with get_session() as session:
        own_ids = {row[0] for row in session.query(Item.item_id).filter(Item.user_id == user_id)}
        if not own_ids:
            return {}
        matches = (
            session.query(Match)
            .filter(Match.lost_item_id.in_(own_ids) | Match.found_item_id.in_(own_ids))
            .all()
        )
        summary = {}
        for match in matches:
            for item_id in (match.lost_item_id, match.found_item_id):
                if item_id in own_ids:
                    entry = summary.setdefault(item_id, {"count": 0, "best": 0.0})
                    entry["count"] += 1
                    entry["best"] = max(entry["best"], match.final_score or 0.0)
        return summary


def get_match_details_for_item(item_id):
    """
    Plain dictionaries (safe to use after the session closes) describing every
    match of an item, best first. Only public facts of the OTHER item are
    returned. No contact details.
    """
    with get_session() as session:
        matches = (
            session.query(Match)
            .options(joinedload(Match.lost_item), joinedload(Match.found_item))
            .filter((Match.lost_item_id == item_id) | (Match.found_item_id == item_id))
            .order_by(Match.final_score.desc())
            .all()
        )
        details = []
        for match in matches:
            other = match.found_item if match.lost_item_id == item_id else match.lost_item
            details.append({
                "match_id": match.match_id,
                "other_item_id": other.item_id,
                "other_name": other.item_name,
                "other_type": other.report_type,
                "other_category": other.category,
                "other_location": other.location_name,
                "other_date": other.item_date,
                "other_status": other.status,
                "text_score": match.text_score,
                "image_score": match.image_score,
                "location_score": match.location_score,
                "final_score": match.final_score,
            })
        return details


# ---------------------------------------------------------------------------
# 8. CREATE THE TABLES AUTOMATICALLY ON IMPORT
# ---------------------------------------------------------------------------
init_db()


if __name__ == "__main__":
    print("Database ready at:", config.DATABASE_PATH)
    print("Tables:", ", ".join(Base.metadata.tables.keys()))