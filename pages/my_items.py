"""
pages/my_items.py - My Items page for FindIt AI.

Lets a signed-in user view, search, filter, edit and delete the lost and found
reports they created themselves.

Everything comes from the existing database.py (SQLAlchemy) and the shared
helpers in utils/. Nothing here talks to another user's data:
  * the list is loaded with database.get_items(user_id=<signed-in user>)
  * the details / edit screens only open items found in that list
  * database.update_item() and database.delete_item() re-check the owner

app.py shows this page by calling render_page().
"""

from datetime import date
from pathlib import Path

import streamlit as st

import config
from utils.helpers import delete_saved_file, make_reference, save_uploaded_image, validate_image
from utils.ui import (
    empty_state, esc, go_to, inject_form_css, page_header, require_login,
    section_title, stat_card,
)
from utils.validators import (
    check_choice, check_date_not_future, check_email, check_phone, check_text,
)

# ---------------------------------------------------------------------------
# 0. Constants
# ---------------------------------------------------------------------------
REFERENCE_PREFIX = {"Lost": "LOST", "Found": "FOUND"}
TYPE_ICON = {"Lost": "🔎", "Found": "📦"}
# The database stores "Recovered"; the page shows it as "Returned".
STATUS_LABEL = {"Open": "Open", "Matched": "Matched", "Recovered": "Returned"}
STATUS_CLASS = {"Open": "mi-open", "Matched": "mi-matched", "Recovered": "mi-recovered"}

VIEW_OPTIONS = ["All Items", "Lost Items", "Found Items",
                "Open Reports", "Matched Items", "Returned Items"]
ALL_CATEGORIES = "All Categories"
SORT_OPTIONS = ["Newest first", "Oldest first"]

MY_ITEMS_CSS = """
<style>
[class*="st-key-mi_card_"] {
    background: #151B2B; border: 1px solid #232C45; border-radius: 18px;
    padding: 18px; margin-bottom: 16px; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}
.mi-badge {
    display: inline-block; font-size: 0.74rem; font-weight: 700; border-radius: 999px;
    padding: 3px 11px; margin: 0 6px 8px 0; border: 1px solid transparent;
}
.mi-lost { color: #93C5FD; background: rgba(59, 130, 246, 0.14); border-color: rgba(59, 130, 246, 0.35); }
.mi-found { color: #86EFAC; background: rgba(34, 197, 94, 0.14); border-color: rgba(34, 197, 94, 0.35); }
.mi-open { color: #FCD34D; background: rgba(245, 158, 11, 0.14); border-color: rgba(245, 158, 11, 0.35); }
.mi-matched { color: #C4B5FD; background: rgba(139, 92, 246, 0.16); border-color: rgba(139, 92, 246, 0.40); }
.mi-recovered { color: #86EFAC; background: rgba(34, 197, 94, 0.14); border-color: rgba(34, 197, 94, 0.35); }
.mi-title { font-size: 1.15rem; font-weight: 700; color: #FFFFFF; margin: 0 0 6px 0; }
.mi-desc { color: #CBD5E1; font-size: 0.92rem; line-height: 1.55; margin: 8px 0; }
.mi-meta { color: #94A3B8; font-size: 0.83rem; line-height: 1.75; }
.mi-match { margin-top: 8px; font-size: 0.84rem; color: #C4B5FD; font-weight: 600; }
.mi-thumb-empty {
    height: 130px; border-radius: 14px; background: #0D1117; border: 1px dashed #232C45;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    color: #94A3B8; font-size: 0.8rem;
}
.mi-thumb-empty .big { font-size: 2rem; margin-bottom: 4px; }
.mi-full-desc { color: #E2E8F0; line-height: 1.7; font-size: 0.95rem; white-space: pre-wrap; }
</style>
"""


# ---------------------------------------------------------------------------
# 1. Small helpers
# ---------------------------------------------------------------------------
def reference_for(item):
    return make_reference(REFERENCE_PREFIX.get(item.report_type, "ITEM"), item.item_id)


def format_date(value):
    return value.strftime("%d %b %Y") if value else "-"


def short_text(text, limit=110):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def score_percent(score):
    """Scores may be stored as 0-1 or 0-100; always show a 0-100 percentage."""
    try:
        value = float(score or 0)
    except (TypeError, ValueError):
        return 0
    if value <= 1:
        value *= 100
    return int(round(min(max(value, 0), 100)))


def find_image_file(image_path):
    """
    Turn the image_path stored in the database into a real file on disk.
    Works whether the stored path is absolute or relative. Returns None when
    the photo is missing, so the page never crashes on a deleted file.
    """
    if not image_path:
        return None
    stored = Path(str(image_path))
    base_dir = Path(getattr(config, "BASE_DIR", Path(__file__).resolve().parent.parent))
    candidates = [stored] if stored.is_absolute() else [base_dir / stored, Path.cwd() / stored]
    for folder_name in ("LOST_UPLOAD_DIR", "FOUND_UPLOAD_DIR"):
        folder = getattr(config, folder_name, None)
        if folder:
            candidates.append(Path(folder) / stored.name)
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def show_photo(item, width):
    """Show the item's photo, or a placeholder when there is none / it is missing."""
    image_file = find_image_file(item.image_path)
    if image_file is not None:
        try:
            st.image(str(image_file), width=width)
            return
        except Exception:
            pass
    note = "Photo not available" if item.image_path else "No photo uploaded"
    st.markdown(
        f'<div class="mi-thumb-empty"><div class="big">🖼️</div>{note}</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 2. Statistics, filtering and sorting (plain functions, no Streamlit calls)
# ---------------------------------------------------------------------------
def compute_stats(items):
    return {
        "total": len(items),
        "lost": sum(1 for i in items if i.report_type == "Lost"),
        "found": sum(1 for i in items if i.report_type == "Found"),
        "active": sum(1 for i in items if i.status == "Open"),
        "matched": sum(1 for i in items if i.status == "Matched"),
        "returned": sum(1 for i in items if i.status == "Recovered"),
    }


def apply_filters(items, search, view, category, sort):
    result = list(items)

    search = (search or "").strip().lower()
    if search:
        result = [i for i in result if search in (i.item_name or "").lower()]

    if view == "Lost Items":
        result = [i for i in result if i.report_type == "Lost"]
    elif view == "Found Items":
        result = [i for i in result if i.report_type == "Found"]
    elif view == "Open Reports":
        result = [i for i in result if i.status == "Open"]
    elif view == "Matched Items":
        result = [i for i in result if i.status == "Matched"]
    elif view == "Returned Items":
        result = [i for i in result if i.status == "Recovered"]

    if category and category != ALL_CATEGORIES:
        result = [i for i in result if i.category == category]

    result.sort(key=lambda i: (i.created_at is not None, i.created_at, i.item_id),
                reverse=(sort != "Oldest first"))
    return result


# ---------------------------------------------------------------------------
# 3. Button callbacks (they only change session state)
# ---------------------------------------------------------------------------
def open_details(item_id):
    st.session_state.mi_view = "details"
    st.session_state.mi_item_id = item_id
    st.session_state.mi_confirm_delete = None


def open_edit(item_id):
    st.session_state.mi_view = "edit"
    st.session_state.mi_item_id = item_id
    st.session_state.mi_confirm_delete = None


def back_to_list():
    st.session_state.mi_view = "list"
    st.session_state.mi_item_id = None


def ask_delete(item_id):
    st.session_state.mi_confirm_delete = item_id


def cancel_delete():
    st.session_state.mi_confirm_delete = None


def confirm_delete(item_id):
    """Delete one of the signed-in user's own reports, then its photo file."""
    user_id = st.session_state.get("user_id")
    st.session_state.mi_confirm_delete = None
    try:
        import database

        item = database.get_item(item_id)
        if item is None or item.user_id != user_id:
            st.session_state.mi_flash = ("error", "That item could not be deleted.")
            return
        image_path = item.image_path
        name = item.item_name

        if not database.delete_item(item_id, user_id=user_id):
            st.session_state.mi_flash = ("error", "That item could not be deleted.")
            return

        # The record is gone, so removing the photo is now safe.
        try:
            delete_saved_file(image_path)
        except Exception:
            pass
        st.session_state.mi_flash = ("success", f'"{name}" was deleted.')
    except Exception as error:
        st.session_state.mi_flash = ("error", f"The item could not be deleted. Details: {error}")


# ---------------------------------------------------------------------------
# 4. List screen
# ---------------------------------------------------------------------------
def render_stats(items, matched_count):
    stats = compute_stats(items)
    stats["matched"] = matched_count if matched_count is not None else "—"
    cards = [
        ("🗂️", stats["total"], "Total Items Reported", "tint-purple"),
        ("🔎", stats["lost"], "Lost Items", "tint-blue"),
        ("📦", stats["found"], "Found Items", "tint-green"),
        ("🟡", stats["active"], "Active Reports", "tint-blue"),
        ("✨", stats["matched"], "Matched Items", "tint-purple"),
        ("✅", stats["returned"], "Returned Items", "tint-green"),
    ]
    for start in (0, 3):
        columns = st.columns(3, gap="medium")
        for column, (icon, value, label, tint) in zip(columns, cards[start:start + 3]):
            with column:
                st.markdown(stat_card(icon, value, label, tint), unsafe_allow_html=True)
        st.write("")


def render_filters():
    """Draw the search and filter widgets and return their current values."""
    col1, col2, col3 = st.columns([2, 1.2, 1], gap="medium")
    search = col1.text_input("Search by item name", placeholder="e.g. wallet, phone, keys",
                             key="mi_search")
    category = col2.selectbox("Category", [ALL_CATEGORIES] + list(config.ITEM_CATEGORIES),
                              key="mi_category")
    sort = col3.selectbox("Sort by", SORT_OPTIONS, key="mi_sort")
    view = st.radio("Show", VIEW_OPTIONS, horizontal=True, key="mi_filter_view")
    return search, view, category, sort


def match_line(item, summary):
    info = summary.get(item.item_id)
    if info and info["count"]:
        plural = "match" if info["count"] == 1 else "matches"
        return (f'<div class="mi-match">✨ {info["count"]} possible {plural} '
                f'(best: {score_percent(info["best"])}%)</div>')
    if item.status == "Matched":
        return '<div class="mi-match">✨ Marked as matched</div>'
    return '<div class="mi-meta" style="margin-top:8px">No matches found yet</div>'


def item_card_html(item, summary):
    type_class = "mi-lost" if item.report_type == "Lost" else "mi-found"
    status_text = STATUS_LABEL.get(item.status, item.status)
    verb = "Lost" if item.report_type == "Lost" else "Found"
    return (
        f'<span class="mi-badge {type_class}">{TYPE_ICON.get(item.report_type, "")} {esc(item.report_type)}</span>'
        f'<span class="mi-badge {STATUS_CLASS.get(item.status, "mi-open")}">{esc(status_text)}</span>'
        f'<div class="mi-title">{esc(item.item_name)}</div>'
        f'<span class="pg-chip">{esc(item.category)}</span>'
        f'<div class="mi-desc">{esc(short_text(item.description))}</div>'
        f'<div class="mi-meta">📍 {esc(item.location_name)}<br>'
        f'📅 {verb} on {format_date(item.item_date)} &nbsp;·&nbsp; '
        f'Reported {format_date(item.created_at)}<br>'
        f'🏷️ {esc(reference_for(item))}</div>'
        f'{match_line(item, summary)}'
    )


def render_item_card(item, summary):
    with st.container(key=f"mi_card_{item.item_id}"):
        image_col, text_col = st.columns([1, 2.4], gap="medium")
        with image_col:
            show_photo(item, width=180)
        with text_col:
            st.markdown(item_card_html(item, summary), unsafe_allow_html=True)

        if st.session_state.get("mi_confirm_delete") == item.item_id:
            st.warning(f'Delete "{item.item_name}"? This permanently removes the report, '
                       "its photo and its saved matches.")
            yes_col, no_col, _ = st.columns([1, 1, 2])
            yes_col.button("Yes, delete", key=f"mi_yes_{item.item_id}", type="primary",
                           use_container_width=True, on_click=confirm_delete, args=(item.item_id,))
            no_col.button("Cancel", key=f"mi_no_{item.item_id}", type="secondary",
                          use_container_width=True, on_click=cancel_delete)
        else:
            view_col, edit_col, delete_col = st.columns(3, gap="small")
            view_col.button("👁️  View Details", key=f"mi_view_{item.item_id}", type="primary",
                            use_container_width=True, on_click=open_details, args=(item.item_id,))
            edit_col.button("✏️  Edit", key=f"mi_edit_{item.item_id}", type="secondary",
                            use_container_width=True, on_click=open_edit, args=(item.item_id,))
            delete_col.button("🗑️  Delete", key=f"mi_del_{item.item_id}", type="secondary",
                              use_container_width=True, on_click=ask_delete, args=(item.item_id,))


def render_empty_state():
    st.markdown(
        empty_state("🗂️", "No items yet",
                    "You haven't reported any items yet. Start by reporting a lost or found item!"),
        unsafe_allow_html=True,
    )
    st.write("")
    col1, col2, _ = st.columns([1, 1, 1.5])
    col1.button("🔎  Report Lost Item", key="mi_empty_lost", type="primary",
                use_container_width=True, on_click=go_to, args=("Report Lost Item",))
    col2.button("📦  Report Found Item", key="mi_empty_found", type="secondary",
                use_container_width=True, on_click=go_to, args=("Report Found Item",))


def render_list(database, items, user_id):
    if not items:
        render_empty_state()
        return

    try:
        matched_count = database.get_match_count_for_user(user_id)
    except Exception as error:
        st.error("Your match count could not be loaded right now.")
        st.caption(f"Details: {error}")
        matched_count = None

    render_stats(items, matched_count)

    section_title("Search and filter")
    search, view, category, sort = render_filters()
    visible = apply_filters(items, search, view, category, sort)

    try:
        summary = database.get_match_summary_for_user(user_id)
    except Exception:
        summary = {}

    section_title(f"Your items ({len(visible)})")
    if not visible:
        st.markdown(
            empty_state("🔍", "No items match your filters",
                        "Try a different search word, category or filter."),
            unsafe_allow_html=True,
        )
        return
    for item in visible:
        render_item_card(item, summary)


# ---------------------------------------------------------------------------
# 5. Details screen
# ---------------------------------------------------------------------------
def fact_row(label, value):
    return f'<div class="pg-fact"><span>{esc(label)}</span><span>{esc(value)}</span></div>'


def render_matches(database, item):
    section_title("Matching information")
    try:
        matches = database.get_match_details_for_item(item.item_id)
    except Exception:
        st.caption("Matching information could not be loaded right now.")
        return
    if not matches:
        st.markdown(
            empty_state("✨", "No matches yet",
                        "No possible matches have been found for this item so far. "
                        "Open Find Matches to search again."),
            unsafe_allow_html=True,
        )
        return

    rows = ""
    for m in matches:
        other_ref = make_reference(REFERENCE_PREFIX.get(m["other_type"], "ITEM"), m["other_item_id"])
        detail = (f'{esc(m["other_type"])} · {esc(m["other_location"])} · {format_date(m["other_date"])}'
                  f' · Text {score_percent(m["text_score"])}%'
                  f' · Image {score_percent(m["image_score"])}%'
                  f' · Location {score_percent(m["location_score"])}%')
        rows += (
            '<div class="pg-row"><div class="pg-icon tint-purple">✨</div>'
            f'<div class="pg-row-text"><b>{esc(m["other_name"])}</b> ({other_ref})<br>'
            f'<span style="color:#94A3B8;font-size:0.82rem">{detail}</span></div>'
            f'<div class="pg-row-time" style="font-size:1rem;color:#FFFFFF;font-weight:700">'
            f'{score_percent(m["final_score"])}%</div></div>'
        )
    st.markdown(f'<div class="pg-card">{rows}</div>', unsafe_allow_html=True)


def render_details(database, item):
    st.button("⬅️  Back to My Items", key="mi_back", type="secondary", on_click=back_to_list)
    st.write("")

    type_class = "mi-lost" if item.report_type == "Lost" else "mi-found"
    status_text = STATUS_LABEL.get(item.status, item.status)
    st.markdown(
        f'<span class="mi-badge {type_class}">{TYPE_ICON.get(item.report_type, "")} {esc(item.report_type)}</span>'
        f'<span class="mi-badge {STATUS_CLASS.get(item.status, "mi-open")}">{esc(status_text)}</span>'
        f'<div class="pg-title" style="font-size:1.7rem">{esc(item.item_name)}</div>'
        f'<div class="pg-sub" style="margin-bottom:18px">{esc(reference_for(item))}</div>',
        unsafe_allow_html=True,
    )

    image_col, facts_col = st.columns([1, 1.4], gap="large")
    with image_col:
        show_photo(item, width=340)
    with facts_col:
        verb = "Lost" if item.report_type == "Lost" else "Found"
        facts = (
            fact_row("Category", item.category)
            + fact_row("Type", item.report_type)
            + fact_row("Status", status_text)
            + fact_row(f"{verb} location", item.location_name)
            + fact_row(f"{verb} date", format_date(item.item_date))
            + fact_row("Reported on", format_date(item.created_at))
        )
        if item.report_type == "Found":
            if item.location_details:
                facts += fact_row("Location details", item.location_details)
            if item.custody_status:
                facts += fact_row("Item is now", item.custody_status)
        st.markdown(f'<div class="pg-card">{facts}</div>', unsafe_allow_html=True)

    section_title("Description")
    st.markdown(f'<div class="pg-card"><div class="mi-full-desc">{esc(item.description)}</div></div>',
                unsafe_allow_html=True)

    section_title("Your contact details")
    contact = (
        fact_row("Name", item.contact_name or "-")
        + fact_row("Email", item.contact_email or "-")
        + fact_row("Phone", item.contact_phone or "-")
    )
    st.markdown(f'<div class="pg-card">{contact}</div>', unsafe_allow_html=True)

    render_matches(database, item)

    st.write("")
    col1, col2, _ = st.columns([1, 1, 2])
    col1.button("✏️  Edit this item", key="mi_details_edit", type="primary",
                use_container_width=True, on_click=open_edit, args=(item.item_id,))
    col2.button("⬅️  Back", key="mi_details_back", type="secondary",
                use_container_width=True, on_click=back_to_list)


# ---------------------------------------------------------------------------
# 6. Edit screen
# ---------------------------------------------------------------------------
def collect_edit_errors(item, values, uploaded_file):
    """Same checks as the report pages. An empty list means everything is valid."""
    name_label = "Lost location" if item.report_type == "Lost" else "Found location"
    date_label = "Lost date" if item.report_type == "Lost" else "Found date"
    checks = [
        check_text(values["name"], "Item name", 2, 150),
        check_choice(values["category"], "Item category", config.ITEM_CATEGORIES),
        check_text(values["description"], "Item description", 10, 2000),
        check_text(values["location"], name_label, 2, 200),
        check_date_not_future(values["item_date"], date_label),
        check_text(values["contact_name"], "Contact name", 2, 100),
        check_email(values["contact_email"]),
        check_phone(values["contact_phone"]),
        check_choice(values["status"], "Status", config.ITEM_STATUSES),
        validate_image(uploaded_file),
    ]
    if item.report_type == "Found":
        if (values["location_details"] or "").strip():
            checks.append(check_text(values["location_details"], "Additional location details", 0, 500))
        checks.append(check_choice(values["custody_status"], "Current item status",
                                   config.FOUND_CUSTODY_OPTIONS))
    return [message for message in checks if message]


def save_edit(database, item, user_id, values, uploaded_file):
    """
    Save the changes. A new photo is stored first and the old photo is removed
    only after the database update worked. Returns True on success.
    """
    upload_dir = config.LOST_UPLOAD_DIR if item.report_type == "Lost" else config.FOUND_UPLOAD_DIR
    prefix = "lost" if item.report_type == "Lost" else "found"
    old_image = item.image_path
    new_image = None

    try:
        changes = {
            "item_name": values["name"],
            "category": values["category"],
            "description": values["description"],
            "location_name": values["location"],
            "item_date": values["item_date"],
            "contact_name": values["contact_name"],
            "contact_email": values["contact_email"],
            "contact_phone": values["contact_phone"],
            "status": values["status"],
        }
        if item.report_type == "Found":
            changes["location_details"] = values["location_details"]
            changes["custody_status"] = values["custody_status"]

        if uploaded_file is not None:
            new_image = save_uploaded_image(uploaded_file, upload_dir, prefix)
            changes["image_path"] = new_image

        if not database.update_item(item.item_id, user_id, **changes):
            raise PermissionError("This item could not be updated.")
    except ValueError as error:
        delete_saved_file(new_image)
        st.error(str(error))
        return False
    except Exception as error:
        delete_saved_file(new_image)
        st.error("Your changes could not be saved. Nothing was changed.")
        st.caption(f"Details: {error}")
        return False

    if new_image and old_image:
        try:
            delete_saved_file(old_image)
        except Exception:
            pass
    return True


def render_edit(database, item, user_id):
    st.button("⬅️  Back to My Items", key="mi_edit_back", type="secondary", on_click=back_to_list)
    st.write("")
    section_title(f"Edit: {item.item_name}")

    is_found = item.report_type == "Found"
    categories = list(config.ITEM_CATEGORIES)
    if item.category not in categories:
        categories.append(item.category)
    statuses = list(config.ITEM_STATUSES)
    custody_options = list(config.FOUND_CUSTODY_OPTIONS)
    custody_index = custody_options.index(item.custody_status) if item.custody_status in custody_options else None

    def k(name):
        return f"mi_edit_{name}_{item.item_id}"

    with st.form(f"mi_edit_form_{item.item_id}"):
        col1, col2 = st.columns(2, gap="medium")
        name = col1.text_input("Item Name", value=item.item_name, max_chars=150, key=k("name"))
        category = col2.selectbox("Item Category", categories,
                                  index=categories.index(item.category), key=k("category"))
        description = st.text_area("Item Description", value=item.description, height=150,
                                   max_chars=2000, key=k("description"))
        col3, col4 = st.columns(2, gap="medium")
        location = col3.text_input("Found Location" if is_found else "Lost Location",
                                   value=item.location_name, max_chars=200, key=k("location"))
        item_date = col4.date_input("Found Date" if is_found else "Lost Date",
                                    value=item.item_date, max_value=date.today(), key=k("date"))

        location_details = ""
        custody_status = None
        if is_found:
            location_details = st.text_area("Additional Location Details (optional)",
                                            value=item.location_details or "", height=90,
                                            max_chars=500, key=k("location_details"))
            custody_status = st.selectbox("Current Item Status", custody_options,
                                          index=custody_index, placeholder="Where is the item now?",
                                          key=k("custody"))

        col5, col6 = st.columns(2, gap="medium")
        contact_name = col5.text_input("Finder Name" if is_found else "Contact Name",
                                       value=item.contact_name or "", max_chars=100, key=k("contact_name"))
        contact_email = col6.text_input("Contact Email", value=item.contact_email or "",
                                        max_chars=255, key=k("contact_email"))
        col7, col8 = st.columns(2, gap="medium")
        contact_phone = col7.text_input("Contact Phone Number", value=item.contact_phone or "",
                                        max_chars=30, key=k("contact_phone"))
        status = col8.selectbox("Report Status", statuses,
                                index=statuses.index(item.status) if item.status in statuses else 0,
                                format_func=lambda s: STATUS_LABEL.get(s, s), key=k("status"))

        st.markdown('<div class="pg-card-title" style="margin-top:12px">Item photo</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="pg-help">Your current photo is kept unless you upload a new one.</div>',
                    unsafe_allow_html=True)
        show_photo(item, width=220)
        uploaded_file = st.file_uploader("Replace Item Image (optional)", type=["jpg", "jpeg", "png"],
                                         key=k("image"))

        save_col, cancel_col, _ = st.columns([1, 1, 2])
        save_clicked = save_col.form_submit_button("💾  Save Changes", type="primary",
                                                   use_container_width=True)
        cancel_clicked = cancel_col.form_submit_button("Cancel", type="secondary",
                                                       use_container_width=True)

    if cancel_clicked:
        back_to_list()
        st.rerun()

    if save_clicked:
        values = {
            "name": name, "category": category, "description": description,
            "location": location, "item_date": item_date,
            "location_details": location_details, "custody_status": custody_status,
            "contact_name": contact_name, "contact_email": contact_email,
            "contact_phone": contact_phone, "status": status,
        }
        errors = collect_edit_errors(item, values, uploaded_file)
        if errors:
            st.error("Please fix the following before saving:\n\n" + "\n".join(f"- {m}" for m in errors))
            return
        if save_edit(database, item, user_id, values, uploaded_file):
            st.session_state.mi_flash = ("success", f'"{name.strip()}" was updated.')
            back_to_list()
            st.rerun()


# ---------------------------------------------------------------------------
# 7. The page
# ---------------------------------------------------------------------------
def show_flash():
    flash = st.session_state.pop("mi_flash", None)
    if not flash:
        return
    kind, message = flash
    (st.success if kind == "success" else st.error)(message)


def render_page():
    if not require_login():
        return
    inject_form_css()
    st.markdown(MY_ITEMS_CSS, unsafe_allow_html=True)

    st.session_state.setdefault("mi_view", "list")
    st.session_state.setdefault("mi_item_id", None)
    st.session_state.setdefault("mi_confirm_delete", None)

    user_id = st.session_state.user_id
    page_header("My Items", "Manage your reported lost and found items in one place.")
    show_flash()

    try:
        import database
        items = database.get_items(user_id=user_id)   # only this user's reports
    except Exception as error:
        st.error("Your items could not be loaded right now. Please try again.")
        st.caption(f"Details: {error}")
        return

    view = st.session_state.mi_view
    if view in ("details", "edit"):
        # Only items from the user's own list can be opened.
        item = next((i for i in items if i.item_id == st.session_state.mi_item_id), None)
        if item is None:
            back_to_list()
            st.warning("That item is no longer available.")
            render_list(database, items, user_id)
        elif view == "details":
            render_details(database, item)
        else:
            render_edit(database, item, user_id)
        return

    render_list(database, items, user_id)


# ---------------------------------------------------------------------------
# If Streamlit's own page menu opens this file directly, send the user to
# app.py, which draws the sidebar and the shared design.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.session_state.page = "My Items"
    st.switch_page("app.py")