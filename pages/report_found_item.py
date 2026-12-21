"""
pages/5_Report_Found_Item.py - Report Found Item page for FindIt AI.

Works like the Report Lost Item page and reuses the same shared helpers:
    utils/validators.py   field checks
    utils/helpers.py      safe image saving, reference IDs
    utils/ui.py           design, login check, navigation

When the user clicks "Submit Found Item":
  1. every field is validated
  2. the page checks that the same report was not already saved by this user
  3. the photo (if any) is saved in uploads/found_items/ under a random name
  4. database.add_item() stores the report in the existing `items` table with
     report_type "Found", status "Open" and the signed-in user's id
  5. the new database id becomes the unique reference, e.g. FOUND-00012

app.py shows this page by calling render_page() (see the connection steps).
"""

from datetime import date

import streamlit as st

import config
from utils.helpers import delete_saved_file, make_reference, save_uploaded_image, validate_image
from utils.ui import esc, go_to, inject_form_css, page_header, require_login, section_title, time_ago
from utils.validators import (
    check_choice, check_date_not_future, check_email, check_phone, check_text,
)

REPORT_TYPE = "Found"
REFERENCE_PREFIX = "FOUND"
RECENT_LIMIT = 5


# ---------------------------------------------------------------------------
# 1. Validation (no Streamlit calls, easy to read and test)
# ---------------------------------------------------------------------------
def collect_errors(values, uploaded_file):
    """Return a list of error messages. An empty list means everything is valid."""
    checks = [
        check_text(values["name"], "Item name", 2, 150),
        check_choice(values["category"], "Item category", config.ITEM_CATEGORIES),
        check_text(values["description"], "Item description", 10, 2000),
        check_text(values["location"], "Found location", 2, 200),
        check_date_not_future(values["found_date"], "Found date"),
        check_text(values["location_details"], "Additional location details", 0, 500)
        if values["location_details"].strip() else None,          # optional field
        check_text(values["finder_name"], "Finder name", 2, 100),
        check_email(values["contact_email"]),
        check_phone(values["contact_phone"]),
        check_choice(values["custody_status"], "Current item status", config.FOUND_CUSTODY_OPTIONS),
        validate_image(uploaded_file),
    ]
    return [message for message in checks if message]


# ---------------------------------------------------------------------------
# 2. Duplicate protection
# ---------------------------------------------------------------------------
def _same(a, b):
    return " ".join((a or "").lower().split()) == " ".join((b or "").lower().split())


def find_duplicate(database, user_id, values):
    """
    Return an existing Found report by this user with the same name, description,
    location and date (otherwise None). Stops double clicks and re-submits.
    """
    for item in database.get_items(report_type=REPORT_TYPE, user_id=user_id):
        if (
            _same(item.item_name, values["name"])
            and _same(item.description, values["description"])
            and _same(item.location_name, values["location"])
            and item.item_date == values["found_date"]
        ):
            return item
    return None


# ---------------------------------------------------------------------------
# 3. Saving
# ---------------------------------------------------------------------------
def save_report(database, user_id, values, uploaded_file):
    """
    Save the image and the database record. Returns the saved item.
    If the database save fails, the image that was just written is deleted.
    """
    image_path = None
    try:
        if uploaded_file is not None:
            image_path = save_uploaded_image(uploaded_file, config.FOUND_UPLOAD_DIR, "found")

        item = database.add_item(
            user_id=user_id,
            item_name=values["name"],
            description=values["description"],
            category=values["category"],
            report_type=REPORT_TYPE,
            location_name=values["location"],
            item_date=values["found_date"],
            image_path=image_path,
            contact_name=values["finder_name"],
            contact_email=values["contact_email"],
            contact_phone=values["contact_phone"],
            location_details=values["location_details"],
            custody_status=values["custody_status"],
        )

        # Make sure the record can really be read back before we report success
        if item is None or item.item_id is None or database.get_item(item.item_id) is None:
            raise RuntimeError("The report could not be confirmed in the database.")
        return item
    except Exception:
        delete_saved_file(image_path)
        raise


def handle_submit(user_id, values, uploaded_file):
    errors = collect_errors(values, uploaded_file)
    if errors:
        st.error("Please fix the following before submitting:\n\n" + "\n".join(f"- {m}" for m in errors))
        return

    try:
        import database

        duplicate = find_duplicate(database, user_id, values)
        if duplicate is not None:
            reference = make_reference(REFERENCE_PREFIX, duplicate.item_id)
            st.warning(f"You have already reported this item ({reference}). "
                       "Nothing new was saved.")
            return

        item = save_report(database, user_id, values, uploaded_file)
    except ValueError as error:
        st.error(str(error))
        return
    except Exception as error:
        st.error("Your report could not be saved. Please try again. Nothing was submitted.")
        st.caption(f"Details: {error}")
        return

    # Success: remember the message, then rebuild the page with an empty form
    st.session_state.found_success = {
        "reference": make_reference(REFERENCE_PREFIX, item.item_id),
        "name": values["name"].strip(),
    }
    st.session_state.found_form_version += 1
    st.rerun()


# ---------------------------------------------------------------------------
# 4. Page pieces
# ---------------------------------------------------------------------------
def show_success_message():
    info = st.session_state.pop("found_success", None)
    if not info:
        return
    st.success(
        f"Thank you! Your found item report has been saved. Reference ID: {info['reference']} "
        f"({info['name']}). It is now available for matching."
    )
    col1, col2, _ = st.columns([1, 1, 2])
    with col1:
        st.button("📊  Dashboard", key="found_after_dashboard", type="primary",
                  use_container_width=True, on_click=go_to, args=("Dashboard",))
    with col2:
        st.button("🗂️  My Items", key="found_after_my_items", type="secondary",
                  use_container_width=True, on_click=go_to, args=("My Items",))


def render_recent_reports(user_id):
    """Shows the user's latest found reports, read back from the database."""
    try:
        import database
        reports = database.get_items(report_type=REPORT_TYPE, user_id=user_id)[:RECENT_LIMIT]
    except Exception:
        st.caption("Your recent reports could not be loaded right now.")
        return
    if not reports:
        return

    rows = ""
    for item in reports:
        reference = make_reference(REFERENCE_PREFIX, item.item_id)
        details = (f"{esc(item.location_name)}, {item.item_date.strftime('%d %b %Y')}, "
                   f"{esc(item.custody_status or item.status)}")
        rows += (
            '<div class="pg-row"><div class="pg-icon tint-green">📦</div>'
            f'<div class="pg-row-text"><b>{esc(item.item_name)}</b> ({reference})<br>'
            f'<span style="color:#94A3B8;font-size:0.82rem">{details}</span></div>'
            f'<div class="pg-row-time">{time_ago(item.created_at)}</div></div>'
        )
    section_title("Your recent found reports")
    st.markdown(f'<div class="pg-card">{rows}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 5. The page
# ---------------------------------------------------------------------------
def render_page():
    if not require_login():
        return
    inject_form_css()

    user_id = st.session_state.user_id
    page_header("Report a Found Item",
                "Found something that belongs to someone else? Report it here and help "
                "reunite people with their belongings.")
    show_success_message()

    # Every widget key contains this number. After a successful save the number
    # goes up, which gives a completely empty form (including the image box).
    version = st.session_state.setdefault("found_form_version", 0)

    def key(name):
        return f"found_{name}_{version}"

    # --- A. Item information ---
    with st.container(key="sec_found_item"):
        st.markdown('<div class="pg-card-title">Item information</div>', unsafe_allow_html=True)
        col1, col2 = st.columns(2, gap="medium")
        name = col1.text_input("Item Name", placeholder="e.g. Bag, Wallet",
                               max_chars=150, key=key("name"))
        category = col2.selectbox("Item Category", config.ITEM_CATEGORIES, index=None,
                                  placeholder="Select a category", key=key("category"))
        description = st.text_area(
            "Item Description",
            placeholder="Colour, brand, size, model, identifying marks, stickers, scratches "
                        "and anything else that makes it unique.",
            height=150, max_chars=2000, key=key("description"))

    # --- B. Found location ---
    with st.container(key="sec_found_location"):
        st.markdown('<div class="pg-card-title">Where and when it was found</div>', unsafe_allow_html=True)
        col3, col4 = st.columns(2, gap="medium")
        location = col3.text_input("Found Location",
                                   placeholder="e.g. College Campus, Bus Station, Library, Shopping Mall",
                                   max_chars=200, key=key("location"))
        found_date = col4.date_input("Found Date", value=date.today(), max_value=date.today(),
                                     key=key("date"))
        location_details = st.text_area(
            "Additional Location Details (optional)",
            placeholder="The exact place, for example: second floor, near the vending machine.",
            height=90, max_chars=500, key=key("location_details"))

    # --- C. Item photo ---
    with st.container(key="sec_found_photo"):
        st.markdown('<div class="pg-card-title">Item photo</div>', unsafe_allow_html=True)
        uploaded_file = st.file_uploader("Upload Item Image", type=["jpg", "jpeg", "png"],
                                         key=key("image"))
        st.markdown(
            f'<div class="pg-help">JPG, JPEG or PNG, up to {config.MAX_UPLOAD_SIZE_MB} MB. '
            'A clear photo helps the AI compare images.</div>',
            unsafe_allow_html=True)
        if uploaded_file is not None:
            image_error = validate_image(uploaded_file)
            if image_error:
                st.warning(image_error)
            else:
                st.image(uploaded_file.getvalue(), caption="Preview", width=280)

    # --- D. Finder information (pre-filled from the account, can be changed) ---
    with st.container(key="sec_found_finder"):
        st.markdown('<div class="pg-card-title">Finder information</div>', unsafe_allow_html=True)
        st.markdown('<div class="pg-help">Used to put the owner in touch with you.</div>',
                    unsafe_allow_html=True)
        col5, col6 = st.columns(2, gap="medium")
        finder_name = col5.text_input("Finder Name", value=st.session_state.get("user_name") or "",
                                      placeholder="Your full name", max_chars=100, key=key("finder_name"))
        contact_email = col6.text_input("Contact Email", value=st.session_state.get("user_email") or "",
                                        placeholder="you@example.com", max_chars=255, key=key("contact_email"))
        col7, col8 = st.columns(2, gap="medium")
        contact_phone = col7.text_input("Contact Phone Number", placeholder="+91 98765 43210",
                                        max_chars=30, key=key("contact_phone"))
        custody_status = col8.selectbox("Current Item Status", config.FOUND_CUSTODY_OPTIONS, index=None,
                                        placeholder="Where is the item now?", key=key("custody"))

    st.markdown('<div class="pg-help">All fields are required except the photo and the additional '
                'location details.</div>', unsafe_allow_html=True)
    if st.button("Submit Found Item", key=key("submit"), type="primary", use_container_width=True):
        values = {
            "name": name, "category": category, "description": description,
            "location": location, "found_date": found_date, "location_details": location_details,
            "finder_name": finder_name, "contact_email": contact_email,
            "contact_phone": contact_phone, "custody_status": custody_status,
        }
        handle_submit(user_id, values, uploaded_file)

    render_recent_reports(user_id)


# ---------------------------------------------------------------------------
# If Streamlit's own page menu opens this file directly, send the user to
# app.py, which draws the sidebar and the shared design.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.session_state.page = "Report Found Item"
    st.switch_page("app.py")