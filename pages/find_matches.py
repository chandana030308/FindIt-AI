"""
pages/6_Find_Matches.py - Find Matching Items page for FindIt AI.

How it works
  1. The user picks one of THEIR OWN open reports (lost or found).
  2. The page loads the open reports of the opposite type from OTHER users
     (so an item can never match itself or the user's own reports).
  3. modules/match_engine.py compares every pair using text, photos, location
     and dates and returns scores, labels and plain-language reasons.
  4. Matches at or above config.MATCH_THRESHOLD are saved in the existing
     `matches` table (so the Dashboard can count them).
  5. The user can say "Interested" or "Not relevant" on a result. Both match
     participants can also see each other's contact details in notifications.

Nothing here confirms ownership or marks an item as returned automatically.
The only status change is the user marking THEIR OWN report as Recovered,
after an explicit confirmation.

app.py shows this page by calling render_page() (see the connection steps).
"""

import streamlit as st

import config
from modules.match_engine import find_matches
from utils.helpers import make_reference
from utils.ui import (
    empty_state, esc, go_to, inject_form_css, page_header, require_login, section_title,
)

ALL_CATEGORIES = "All categories"
REFERENCE_PREFIX = {"Lost": "LOST", "Found": "FOUND"}

LABEL_COLOURS = {
    "Very High Match": "#22C55E",
    "High Match": "#3B82F6",
    "Possible Match": "#8B5CF6",
    "Low Match": "#64748B",
}

FM_CSS = """
<style>
.fm-tag { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.08em; color: #94A3B8; text-transform: uppercase; margin-bottom: 8px; }
.fm-name { font-size: 1.1rem; font-weight: 700; color: #FFFFFF; margin: 10px 0 6px 0; }
.fm-chip { display: inline-block; font-size: 0.75rem; font-weight: 600; color: #C4B5FD; background: rgba(139, 92, 246, 0.14); border-radius: 999px; padding: 3px 11px; }
.fm-desc { color: #E2E8F0; font-size: 0.9rem; line-height: 1.55; margin: 10px 0; }
.fm-meta { color: #94A3B8; font-size: 0.85rem; line-height: 1.7; }
.fm-noimg { height: 130px; border-radius: 14px; border: 1px dashed #232C45; background: #0D1117; display: flex; align-items: center; justify-content: center; color: #64748B; font-size: 0.85rem; }
.fm-score { text-align: center; padding-top: 10px; }
.fm-ring { width: 124px; height: 124px; border-radius: 50%; margin: 0 auto 12px auto; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 34px rgba(139, 92, 246, 0.20); }
.fm-ring-inner { width: 94px; height: 94px; border-radius: 50%; background: #151B2B; display: flex; align-items: center; justify-content: center; font-size: 1.65rem; font-weight: 800; color: #FFFFFF; }
.fm-badge { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 0.8rem; font-weight: 700; }
.fm-score-note { color: #94A3B8; font-size: 0.78rem; line-height: 1.5; margin-top: 12px; }
.fm-list { list-style: none; padding: 0; margin: 6px 0 0 0; }
.fm-list li { color: #E2E8F0; font-size: 0.9rem; padding: 4px 0; line-height: 1.5; }
.fm-warn li { color: #FBBF24; }
.fm-contact { background: rgba(34, 197, 94, 0.08); border: 1px solid rgba(34, 197, 94, 0.35); border-radius: 14px; padding: 14px 16px; margin-top: 10px; }
.fm-contact b { color: #FFFFFF; }
.fm-contact div { color: #E2E8F0; font-size: 0.9rem; line-height: 1.7; }
.fm-contact .fm-safe { color: #94A3B8; font-size: 0.8rem; margin-top: 8px; }
.stApp [class*="st-key-sec_fm_result"] { margin-top: 6px; }
.stApp div[role="radiogroup"] label p { color: #FFFFFF !important; }
</style>
"""


# ---------------------------------------------------------------------------
# 1. Small pure helpers (no database, no Streamlit)
# ---------------------------------------------------------------------------
def apply_filters(candidates, search="", category=None, location=""):
    """Narrow the list of candidate items using the search boxes."""
    search, location = (search or "").strip().lower(), (location or "").strip().lower()
    kept = []
    for item in candidates:
        if search and search not in (item.item_name or "").lower():
            continue
        if category and category != ALL_CATEGORIES and item.category != category:
            continue
        if location and location not in (item.location_name or "").lower():
            continue
        kept.append(item)
    return kept


def shorten(text, limit=200):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def threshold_percent():
    return int(round(config.MATCH_THRESHOLD * 100))


# ---------------------------------------------------------------------------
# 2. Searching and saving matches
# ---------------------------------------------------------------------------
def run_search(user_id, source_id, mode, search, category, location):
    """
    Compare one of the user's reports with the opposite reports of other users.
    mode is "Lost" (user lost something) or "Found" (user found something).
    Returns a plain dict that is stored in st.session_state.
    """
    import database

    source = database.get_item(source_id)
    if source is None or source.user_id != user_id:
        raise PermissionError("You can only search with your own reports.")
    if source.status != "Open":
        raise ValueError("Only open reports can be matched.")

    other_type = "Found" if mode == "Lost" else "Lost"
    pool = [item for item in database.get_items(report_type=other_type, status="Open")
            if item.user_id != user_id]
    total_before_filters = len(pool)
    pool = apply_filters(pool, search, category, location)

    results = find_matches(source, pool, source_is_lost=(mode == "Lost"))

    rows, warnings = [], []
    for result in results:
        candidate = result["item"]
        match_id = None
        if result["percent"] >= threshold_percent():
            lost_id, found_id = ((source.item_id, candidate.item_id) if mode == "Lost"
                                 else (candidate.item_id, source.item_id))
            try:
                match = database.create_match(
                    lost_id, found_id,
                    text_score=result["signals"]["text"],
                    image_score=result["signals"]["image"] or 0.0,   # 0.0 when photos were not compared
                    location_score=result["signals"]["location"],
                    final_score=result["final_score"],
                )
                match_id = match.match_id
            except Exception as error:
                warnings.append(f"A match could not be saved ({error}).")

        rows.append({
            "candidate_id": candidate.item_id, "match_id": match_id,
            "percent": result["percent"], "label": result["label"],
            "signals": result["signals"], "used_weights": result["used_weights"],
            "location_method": result["location_method"],
            "reasons": result["reasons"], "cautions": result["cautions"], "notes": result["notes"],
        })
    return {"source_id": source_id, "mode": mode, "rows": rows,
            "total_candidates": total_before_filters, "compared": len(pool), "warnings": warnings}


# ---------------------------------------------------------------------------
# 3. Button callbacks (every one re-checks that the user owns the report)
# ---------------------------------------------------------------------------
def _notice(kind, text):
    st.session_state.fm_notice = (kind, text)


def _user_owns_match(database, user_id, match):
    for item_id in (match.lost_item_id, match.found_item_id):
        item = database.get_item(item_id)
        if item is not None and item.user_id == user_id:
            return True
    return False


def set_review(match_id, status):
    try:
        import database
        match = database.get_match(match_id)
        if match is None or not _user_owns_match(database, st.session_state.user_id, match):
            _notice("error", "That match could not be updated.")
            return
        database.set_match_review_status(match_id, status)
    except Exception as error:
        _notice("error", f"Your choice could not be saved: {error}")


def ask_recover(match_id):
    st.session_state.fm_confirm_recover = match_id


def cancel_recover():
    st.session_state.pop("fm_confirm_recover", None)


def confirm_recover(my_item_id):
    """The user marks THEIR OWN report as Recovered. Nothing else is changed."""
    st.session_state.pop("fm_confirm_recover", None)
    try:
        import database
        item = database.get_item(my_item_id)
        if item is None or item.user_id != st.session_state.user_id or item.status != "Open":
            _notice("error", "Your report could not be updated.")
            return
        database.update_item_status(my_item_id, "Recovered")
        st.session_state.pop("fm_results", None)
        _notice("success", "Your report is now marked as Recovered. Glad it worked out!")
    except Exception as error:
        _notice("error", f"Your report could not be updated: {error}")


def clear_results():
    st.session_state.pop("fm_results", None)
    st.session_state.pop("fm_confirm_recover", None)


# ---------------------------------------------------------------------------
# 4. Display pieces
# ---------------------------------------------------------------------------
def show_image(item):
    path = (config.BASE_DIR / item.image_path) if item.image_path else None
    if path is not None and path.is_file():
        try:
            st.image(str(path), width=240)
            return
        except Exception:
            pass
    st.markdown('<div class="fm-noimg">No photo uploaded</div>', unsafe_allow_html=True)


def item_panel(title, item):
    st.markdown(f'<div class="fm-tag">{title}</div>', unsafe_allow_html=True)
    show_image(item)
    reference = make_reference(REFERENCE_PREFIX[item.report_type], item.item_id)
    st.markdown(
        f'<div class="fm-name">{esc(item.item_name)}</div>'
        f'<span class="fm-chip">{esc(item.category)}</span>'
        f'<div class="fm-desc">{esc(shorten(item.description))}</div>'
        f'<div class="fm-meta">📍 {esc(item.location_name)}<br>'
        f'📅 {item.report_type} on {item.item_date.strftime("%d %b %Y")}<br>'
        f'🔖 {reference}</div>',
        unsafe_allow_html=True,
    )


def score_panel(row):
    colour = LABEL_COLOURS.get(row["label"], "#64748B")
    st.markdown(
        f'<div class="fm-score"><div class="fm-ring" style="background: conic-gradient({colour} {row["percent"]}%, #0D1117 0)">'
        f'<div class="fm-ring-inner">{row["percent"]}%</div></div>'
        f'<span class="fm-badge" style="color:{colour};background:{colour}22;border:1px solid {colour}66">{esc(row["label"])}</span>'
        '<div class="fm-score-note">A similarity score, not proof of ownership. Please check the details yourself.</div></div>',
        unsafe_allow_html=True,
    )


def signal_bars(row):
    location_label = "Location (distance)" if row["location_method"] == "distance" else "Location (place names)"
    names = [("text", "Text: name, description, category"), ("image", "Photos (basic colour and layout)"),
             ("location", location_label), ("date", "Dates")]
    html = ""
    for key, label in names:
        value = row["signals"].get(key)
        if value is None:
            html += (f'<div class="pg-bar-label"><span>{label}</span><span style="color:#64748B">Not compared</span></div>'
                     '<div class="pg-bar-track"></div>')
        else:
            pct = round(value * 100)
            weight = round(row["used_weights"].get(key, 0) * 100)
            html += (f'<div class="pg-bar-label"><span>{label}</span><span>{pct}% (counts {weight}%)</span></div>'
                     f'<div class="pg-bar-track"><div class="pg-bar-fill" style="width:{pct}%"></div></div>')
    return html


def explanation_html(row):
    html = '<div class="fm-tag" style="margin-top:14px">Why these items may match</div>'
    if row["reasons"]:
        html += '<ul class="fm-list">' + "".join(f"<li>✅ {esc(r)}</li>" for r in row["reasons"]) + "</ul>"
    else:
        html += '<ul class="fm-list"><li>No strong similarities were found.</li></ul>'
    warnings = row["cautions"] + row["notes"]
    if warnings:
        html += '<ul class="fm-list fm-warn">' + "".join(f"<li>⚠️ {esc(w)}</li>" for w in warnings) + "</ul>"
    return html


def contact_html(other):
    import database
    owner = database.get_user_by_id(other.user_id)
    name = esc(owner.name) if owner else "Not provided"
    email = esc(owner.email) if owner else "Not provided"
    phone = esc(other.contact_phone) if other.contact_phone else "Not provided"
    extra = ""
    if other.report_type == "Found" and other.custody_status:
        extra = f"<div>The finder says the item is: <b>{esc(other.custody_status)}</b></div>"
    return (
        '<div class="fm-contact"><div><b>Contact details shared by the other reporter</b></div>'
        f'<div>Name: {name}</div><div>Email: {email}</div><div>Phone: {phone}</div>{extra}'
        '<div class="fm-safe">Before handing over or collecting anything, ask for details only the real owner would '
        'know, and meet in a public place.</div></div>'
    )


def render_actions(index, row, mode, my_item, other):
    """Interest buttons. Contact details appear only after the user says 'Interested'."""
    match_id = row["match_id"]
    if match_id is None:
        st.caption(f"Scores below {threshold_percent()}% are shown for reference only and are not saved as matches.")
        return

    try:
        import database
        match = database.get_match(match_id)
        if (
            match is None
            or my_item.user_id != st.session_state.user_id
            or other.user_id == st.session_state.user_id
            or {match.lost_item_id, match.found_item_id}
            != {my_item.item_id, other.item_id}
        ):
            st.caption("This saved match is not available to your account.")
            return
        status = match.review_status if match else "Suggested"
    except Exception:
        status = "Suggested"

    if status == "Not relevant":
        st.caption("You marked this suggestion as not relevant.")
        st.button("Undo", key=f"fm_undo_{match_id}", on_click=set_review, args=(match_id, "Suggested"))
        return

    if status == "Interested":
        st.success("You said this could be a match. The other reporter's contact details are shown below.")
        st.markdown(contact_html(other), unsafe_allow_html=True)
        st.write("")
        if st.session_state.get("fm_confirm_recover") == match_id:
            st.warning("Mark your own report as Recovered? Only do this after you have really got the item back "
                       "or handed it over. Matching for this report will stop.")
            c1, c2, _ = st.columns([1, 1, 2])
            c1.button("Yes, mark as Recovered", key=f"fm_yes_{match_id}", type="primary",
                      use_container_width=True, on_click=confirm_recover, args=(my_item.item_id,))
            c2.button("Cancel", key=f"fm_cancel_{match_id}", use_container_width=True, on_click=cancel_recover)
        else:
            c1, c2, _ = st.columns([1.3, 1, 1.7])
            c1.button("Mark my report as Recovered", key=f"fm_rec_{match_id}", type="primary",
                      use_container_width=True, on_click=ask_recover, args=(match_id,))
            c2.button("Undo interest", key=f"fm_uninterest_{match_id}", use_container_width=True,
                      on_click=set_review, args=(match_id, "Suggested"))
        return

    yes_label = "👍  This could be mine" if mode == "Lost" else "👍  This could be the owner"
    c1, c2, _ = st.columns([1.2, 1, 1.8])
    c1.button(yes_label, key=f"fm_yes_interest_{match_id}", type="primary", use_container_width=True,
              on_click=set_review, args=(match_id, "Interested"))
    c2.button("Not relevant", key=f"fm_no_{match_id}", use_container_width=True,
              on_click=set_review, args=(match_id, "Not relevant"))


def render_result_card(index, row, mode, my_item):
    import database
    other = database.get_item(row["candidate_id"])
    if other is None:
        return
    with st.container(key=f"sec_fm_result_{index}"):
        col_mine, col_score, col_other = st.columns([1, 0.85, 1], gap="medium")
        with col_mine:
            item_panel("Your report", my_item)
        with col_score:
            score_panel(row)
        with col_other:
            item_panel("Possible match" + (" (found)" if mode == "Lost" else " (lost)"), other)
        st.markdown(f'<div class="pg-card-title" style="margin-top:14px">How the score was built</div>'
                    f'{signal_bars(row)}{explanation_html(row)}', unsafe_allow_html=True)
        render_actions(index, row, mode, my_item, other)


def render_results():
    data = st.session_state.get("fm_results")
    if not data:
        return
    try:
        import database
        my_item = database.get_item(data["source_id"])
    except Exception as error:
        st.error("Your report could not be loaded.")
        st.caption(f"Details: {error}")
        return
    if my_item is None:
        clear_results()
        return
    if my_item.user_id != st.session_state.user_id:
        clear_results()
        st.info("Please run a new search for your account.")
        return

    mode, rows = data["mode"], data["rows"]
    section_title("Matching results")
    st.caption(f"Compared “{my_item.item_name}” with {data['compared']} open "
               f"{'found' if mode == 'Lost' else 'lost'} report(s) from other users "
               f"({data['total_candidates']} before filters).")
    for warning in data["warnings"]:
        st.warning(warning)

    show_low = st.checkbox(f"Also show low matches (below {threshold_percent()}%)", key="fm_show_low")
    visible = [r for r in rows if show_low or r["percent"] >= threshold_percent()]

    if not visible:
        st.markdown(
            empty_state("🔍", "No matching items found yet",
                        "No matching items found yet. Don't worry! New reports may help identify your item later."),
            unsafe_allow_html=True)
        st.write("")
        col, _ = st.columns([1, 3])
        col.button("🔄  Search again", key="fm_search_again", type="primary",
                   use_container_width=True, on_click=clear_results)
        return

    for index, row in enumerate(visible):
        render_result_card(index, row, mode, my_item)


# ---------------------------------------------------------------------------
# 5. The page
# ---------------------------------------------------------------------------
def render_page():
    if not require_login():
        return
    inject_form_css()
    st.markdown(FM_CSS, unsafe_allow_html=True)

    user_id = st.session_state.user_id
    page_header("Find Matching Items",
                "Let AI compare lost and found reports to discover the most likely matches and help "
                "reunite people with their belongings.")

    notice = st.session_state.pop("fm_notice", None)
    if notice:
        (st.success if notice[0] == "success" else st.error)(notice[1])

    try:
        import database
        own_items = database.get_items(user_id=user_id, status="Open")
    except Exception as error:
        st.error("Your reports could not be loaded from the database. Please try again.")
        st.caption(f"Details: {error}")
        return

    # --- Search and filter section ---
    with st.container(key="sec_fm_search"):
        st.markdown('<div class="pg-card-title">Search and filter</div>', unsafe_allow_html=True)
        choice = st.radio("Start from one of my reports", ["Lost Item", "Found Item"],
                          horizontal=True, key="fm_mode")
        mode = "Lost" if choice == "Lost Item" else "Found"
        my_items = [item for item in own_items if item.report_type == mode]

        if not my_items:
            st.markdown(
                empty_state("🗂️", f"You have no open {mode.lower()} reports",
                            f"Report a {mode.lower()} item first, then come back to find matches."),
                unsafe_allow_html=True)
            target = "Report Lost Item" if mode == "Lost" else "Report Found Item"
            col, _ = st.columns([1, 2])
            col.button(f"Go to {target}", key="fm_go_report", type="primary",
                       use_container_width=True, on_click=go_to, args=(target,))
            return

        labels = {item.item_id: f"{item.item_name} ({make_reference(REFERENCE_PREFIX[mode], item.item_id)}), "
                                f"{item.location_name}" for item in my_items}
        source_id = st.selectbox("Choose your report", list(labels), format_func=labels.get, key=f"fm_source_{mode}")

        col1, col2, col3 = st.columns(3, gap="medium")
        search = col1.text_input("Search by item name", placeholder="e.g. wallet", key="fm_search")
        category = col2.selectbox("Filter by category", [ALL_CATEGORIES] + config.ITEM_CATEGORIES, key="fm_category")
        location = col3.text_input("Filter by location", placeholder="e.g. library", key="fm_location")
        find_clicked = st.button("Find Matches", key="fm_find", type="primary", use_container_width=True)

    if find_clicked:
        try:
            st.session_state.fm_results = run_search(user_id, source_id, mode, search, category, location)
            st.session_state.pop("fm_confirm_recover", None)
            if any(row["match_id"] is not None for row in st.session_state.fm_results["rows"]):
                st.rerun()
        except PermissionError as error:
            st.error(str(error))
        except ValueError as error:
            st.error(str(error))
        except Exception as error:
            st.error("The search could not be completed. Please try again.")
            st.caption(f"Details: {error}")

    render_results()


# ---------------------------------------------------------------------------
# If Streamlit's own page menu opens this file directly, send the user to
# app.py, which draws the sidebar and the shared design.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.session_state.page = "Find Matches"
    st.switch_page("app.py")