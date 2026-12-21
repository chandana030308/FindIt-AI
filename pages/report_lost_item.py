"""
pages/4_Report_Lost_Item.py - Report Lost Item page for FindIt AI.

What happens when the user clicks "Submit Lost Item":
  1. every field is validated (utils/validators.py, utils/helpers.py)
  2. the photo (if any) is saved in uploads/lost_items/ under a random name
  3. database.add_item() stores the report in the existing `items` table with
     report_type "Lost", status "Open" and the signed-in user's id
  4. the new database id becomes the unique reference, e.g. LOST-00012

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

REPORT_TYPE = "Lost"
REFERENCE_PREFIX = "LOST"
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
        check_text(values["location"], "Lost location", 2, 200),
        check_date_not_future(values["lost_date"], "Lost date"),
        check_text(values["contact_name"], "Contact name", 2, 100),
        check_email(values["contact_email"]),
        check_phone(values["contact_phone"]),
        validate_image(uploaded_file),
    ]
    return [message for message in checks if message]


# ---------------------------------------------------------------------------
# 2. Saving
# ---------------------------------------------------------------------------
def save_report(user_id, values, uploaded_file):
    """
    Save the image and the database record. Returns the saved item.
    If the database save fails, the image that was just written is deleted.
    """
    import database

    image_path = None
    try:
        if uploaded_file is not None:
            image_path = save_uploaded_image(uploaded_file, config.LOST_UPLOAD_DIR, "lost")

        item = database.add_item(
            user_id=user_id,
            item_name=values["name"],
            description=values["description"],
            category=values["category"],
            report_type=REPORT_TYPE,
            location_name=values["location"],
            item_date=values["lost_date"],
            image_path=image_path,
            contact_name=values["contact_name"],
            contact_email=values["contact_email"],
            contact_phone=values["contact_phone"],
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
        item = save_report(user_id, values, uploaded_file)
    except ValueError as error:
        st.error(str(error))
        return
    except Exception as error:
        st.error("Your report could not be saved. Please try again. Nothing was submitted.")
        st.caption(f"Details: {error}")
        return

    # Success: remember the message, then rebuild the page with an empty form
    st.session_state.lost_success = {
        "reference": make_reference(REFERENCE_PREFIX, item.item_id),
        "name": values["name"].strip(),
    }
    st.session_state.lost_form_version += 1
    st.rerun()


# ---------------------------------------------------------------------------
# 3. Page pieces
# ---------------------------------------------------------------------------
def show_success_message():
    info = st.session_state.pop("lost_success", None)
    if not info:
        return
    st.success(
        f"Your lost item report has been saved. Reference ID: {info['reference']} "
        f"({info['name']}). It is now open for matching."
    )
    col1, col2, _ = st.columns([1, 1, 2])
    with col1:
        st.button("✨  Find Matches", key="lost_after_matches", type="primary",
                  use_container_width=True, on_click=go_to, args=("Find Matches",))
    with col2:
        st.button("📊  Dashboard", key="lost_after_dashboard", type="secondary",
                  use_container_width=True, on_click=go_to, args=("Dashboard",))


def render_recent_reports(user_id):
    """Shows the user's latest lost reports, read back from the database."""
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
        details = f"{esc(item.location_name)}, {item.item_date.strftime('%d %b %Y')}, {esc(item.status)}"
        rows += (
            '<div class="pg-row"><div class="pg-icon tint-blue">🔎</div>'
            f'<div class="pg-row-text"><b>{esc(item.item_name)}</b> ({reference})<br>'
            f'<span style="color:#94A3B8;font-size:0.82rem">{details}</span></div>'
            f'<div class="pg-row-time">{time_ago(item.created_at)}</div></div>'
        )
    section_title("Your recent lost reports")
    st.markdown(f'<div class="pg-card">{rows}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 4. The page
# ---------------------------------------------------------------------------
def render_page():
    if not require_login():
        return
    inject_form_css()

    user_id = st.session_state.user_id
    page_header("Report a lost item",
                "Tell us what you lost. The more detail you give, the better our AI can find a match.")
    show_success_message()

    # Every widget key contains this number. After a successful save the number
    # goes up, which gives a completely empty form (including the image box).
    version = st.session_state.setdefault("lost_form_version", 0)

    def key(name):
        return f"lost_{name}_{version}"

    # --- Item details ---
    with st.container(key="sec_lost_details"):
        st.markdown('<div class="pg-card-title">Item details</div>', unsafe_allow_html=True)
        col1, col2 = st.columns(2, gap="medium")
        name = col1.text_input("Item Name", placeholder="e.g. Bag, Wallet, Laptop",
                               max_chars=150, key=key("name"))
        category = col2.selectbox("Item Category", config.ITEM_CATEGORIES, index=None,
                                  placeholder="Select a category", key=key("category"))
        description = st.text_area(
            "Item Description",
            placeholder="Colour, brand, size, model, identifying marks, stickers, scratches, "
                        "what was inside, and anything else that makes it unique.",
            height=150, max_chars=2000, key=key("description"))
        col3, col4 = st.columns(2, gap="medium")
        location = col3.text_input("Lost Location",
                                   placeholder="e.g. College Campus, Bus Station, Library, Shopping Mall",
                                   max_chars=200, key=key("location"))
        lost_date = col4.date_input("Lost Date", value=date.today(), max_value=date.today(),
                                    key=key("date"))

    # --- Photo ---
    with st.container(key="sec_lost_photo"):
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

    # --- Contact details (pre-filled from the account, can be changed) ---
    with st.container(key="sec_lost_contact"):
        st.markdown('<div class="pg-card-title">Contact details</div>', unsafe_allow_html=True)
        st.markdown('<div class="pg-help">Used to reach you if someone finds your item.</div>',
                    unsafe_allow_html=True)
        col5, col6 = st.columns(2, gap="medium")
        contact_name = col5.text_input("Contact Name", value=st.session_state.get("user_name") or "",
                                       placeholder="Your full name", max_chars=100, key=key("contact_name"))
        contact_email = col6.text_input("Contact Email", value=st.session_state.get("user_email") or "",
                                        placeholder="you@example.com", max_chars=255, key=key("contact_email"))
        contact_phone = st.text_input("Contact Phone Number", placeholder="+91 98765 43210",
                                      max_chars=30, key=key("contact_phone"))

    st.markdown('<div class="pg-help">All fields are required except the photo.</div>',
                unsafe_allow_html=True)
    if st.button("Submit Lost Item", key=key("submit"), type="primary", use_container_width=True):
        values = {
            "name": name, "category": category, "description": description,
            "location": location, "lost_date": lost_date,
            "contact_name": contact_name, "contact_email": contact_email,
            "contact_phone": contact_phone,
        }
        handle_submit(user_id, values, uploaded_file)

    render_recent_reports(user_id)


# ---------------------------------------------------------------------------
# If Streamlit's own page menu opens this file directly, send the user to
# app.py, which draws the sidebar and the shared design.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.session_state.page = "Report Lost Item"
    st.switch_page("app.py")