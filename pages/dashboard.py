"""
pages/3_Dashboard.py - Dashboard for FindIt AI.

All numbers come from the SQLite database through the existing functions in
database.py:
    get_items(user_id=...)          -> the signed-in user's reports
    get_matches_for_item(item_id)   -> suggested matches for one item

app.py shows this page by calling render_page() (see the connection steps).
"""

import streamlit as st

import config
from utils.ui import (
    empty_state, esc, go_to, page_header, require_login, section_title,
    stat_card, time_ago, to_naive_utc,
)

STATUS_ORDER = ["Open", "Matched", "Recovered"]
ACTIVITY_LIMIT = 6


# ---------------------------------------------------------------------------
# 1. Load data (database access only happens here)
# ---------------------------------------------------------------------------
def load_user_data(user_id):
    """Return (items, matches) for one user. Matches are de-duplicated."""
    import database

    items = database.get_items(user_id=user_id)          # newest first
    matches = {}
    for item in items:
        for match in database.get_matches_for_item(item.item_id):
            matches[match.match_id] = match
    return items, list(matches.values())


# ---------------------------------------------------------------------------
# 2. Calculations (pure Python, no database or Streamlit calls)
# ---------------------------------------------------------------------------
def summarise(items, matches, threshold):
    lost = [item for item in items if item.report_type == "Lost"]
    found = [item for item in items if item.report_type == "Found"]
    scores = [(match.final_score or 0.0) for match in matches]
    lost_ids_with_matches = {match.lost_item_id for match in matches}

    return {
        "total": len(items),
        "lost": len(lost),
        "found": len(found),
        "matches": len(matches),
        "by_status": {s: sum(1 for item in items if item.status == s) for s in STATUS_ORDER},
        "strong_matches": sum(1 for score in scores if score >= threshold),
        "best_score": max(scores) if scores else None,
        "lost_waiting": sum(
            1 for item in lost
            if item.status == "Open" and item.item_id not in lost_ids_with_matches
        ),
    }


def build_activity(items, matches, limit=ACTIVITY_LIMIT):
    """Mix the user's reports and suggested matches into one list, newest first."""
    own_items = {item.item_id: item for item in items}
    events = []

    for item in items:
        kind = "lost" if item.report_type == "Lost" else "found"
        icon, tint = ("🔎", "tint-blue") if kind == "lost" else ("📦", "tint-green")
        text = f"You reported a {kind} item: <b>{esc(item.item_name)}</b>"
        events.append((to_naive_utc(item.created_at), icon, tint, text))

    for match in matches:
        mine = own_items.get(match.lost_item_id) or own_items.get(match.found_item_id)
        if mine is None:
            continue
        percent = round((match.final_score or 0.0) * 100)
        text = f"Possible match suggested for <b>{esc(mine.item_name)}</b> ({percent}% similar)"
        events.append((to_naive_utc(match.created_at), "✨", "tint-purple", text))

    from datetime import datetime
    events.sort(key=lambda event: event[0] or datetime.min, reverse=True)
    return events[:limit]


# ---------------------------------------------------------------------------
# 3. HTML builders
# ---------------------------------------------------------------------------
def activity_card_html(events):
    if not events:
        return empty_state(
            "🗂️", "No activity yet",
            "Report a lost or found item and it will appear here.",
        )
    rows = "".join(
        f'<div class="pg-row"><div class="pg-icon {tint}">{icon}</div>'
        f'<div class="pg-row-text">{text}</div>'
        f'<div class="pg-row-time">{time_ago(moment)}</div></div>'
        for moment, icon, tint, text in events
    )
    return f'<div class="pg-card"><div class="pg-card-title">Recent activity</div>{rows}</div>'


def overview_card_html(summary):
    total = summary["total"]

    bars = ""
    for status in STATUS_ORDER:
        count = summary["by_status"][status]
        width = round(count / total * 100) if total else 0
        bars += (
            f'<div class="pg-bar-label"><span>{status}</span><span>{count}</span></div>'
            f'<div class="pg-bar-track"><div class="pg-bar-fill" style="width:{width}%"></div></div>'
        )

    best = summary["best_score"]
    best_text = f"{round(best * 100)}%" if best is not None else "None yet"
    threshold_text = f"{round(config.MATCH_THRESHOLD * 100)}%"

    facts = (
        f'<div class="pg-fact"><span>Suggested matches</span><span>{summary["matches"]}</span></div>'
        f'<div class="pg-fact"><span>At or above {threshold_text}</span><span>{summary["strong_matches"]}</span></div>'
        f'<div class="pg-fact"><span>Highest similarity</span><span>{best_text}</span></div>'
        f'<div class="pg-fact"><span>Open lost items with no suggestions</span><span>{summary["lost_waiting"]}</span></div>'
    )

    weights = getattr(config, "MATCH_WEIGHTS", {})
    chips = "".join(
        f'<span class="pg-chip">{label} {round(weights.get(key, 0) * 100)}%</span>'
        for label, key in (("Text", "text"), ("Image", "image"), ("Location", "location"), ("Date", "date"))
    )

    return (
        '<div class="pg-card"><div class="pg-card-title">AI matching overview</div>'
        f'<div class="pg-muted-title">YOUR REPORTS BY STATUS</div>{bars}'
        f'<div class="pg-muted-title">MATCH SUGGESTIONS</div>{facts}'
        f'<div class="pg-muted-title">SIGNALS AND WEIGHTS</div>{chips}'
        '<div class="pg-note">Suggestions are only possibilities. Please check each item '
        'carefully before contacting anyone.</div></div>'
    )


# ---------------------------------------------------------------------------
# 4. The page
# ---------------------------------------------------------------------------
def render_page():
    if not require_login():
        return

    user_id = st.session_state.user_id
    first_name = (st.session_state.get("user_name") or "there").split()[0]
    page_header(f"Welcome back, {esc(first_name)}!",
                "Here is a summary of your lost and found reports.")

    try:
        items, matches = load_user_data(user_id)
    except Exception as error:
        st.error("Your dashboard could not be loaded from the database. Please try again.")
        st.caption(f"Details: {error}")
        return

    summary = summarise(items, matches, config.MATCH_THRESHOLD)

    # --- Statistics ---
    columns = st.columns(4, gap="medium")
    cards = [
        ("📋", summary["total"], "Total items reported", "tint-purple"),
        ("🔎", summary["lost"], "Lost items", "tint-blue"),
        ("📦", summary["found"], "Found items", "tint-green"),
        ("✨", summary["matches"], "Potential matches", "tint-purple"),
    ]
    for column, (icon, value, label, tint) in zip(columns, cards):
        with column:
            st.markdown(stat_card(icon, value, label, tint), unsafe_allow_html=True)

    # --- Quick actions ---
    section_title("Quick actions")
    a1, a2, a3 = st.columns(3, gap="medium")
    with a1:
        st.button("🔎  Report Lost Item", key="dash_report_lost", type="primary",
                  use_container_width=True, on_click=go_to, args=("Report Lost Item",))
    with a2:
        st.button("📦  Report Found Item", key="dash_report_found", type="secondary",
                  use_container_width=True, on_click=go_to, args=("Report Found Item",))
    with a3:
        st.button("✨  Find Matches", key="dash_find_matches", type="secondary",
                  use_container_width=True, on_click=go_to, args=("Find Matches",))

    # --- Recent activity and AI overview ---
    section_title("Overview")
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        st.markdown(activity_card_html(build_activity(items, matches)), unsafe_allow_html=True)
    with right:
        st.markdown(overview_card_html(summary), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# If Streamlit's own page menu opens this file directly, send the user to
# app.py, which draws the sidebar and the shared design.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.session_state.page = "Dashboard"
    st.switch_page("app.py")