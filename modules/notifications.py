"""Authenticated match notifications and contact details."""

from html import escape
from pathlib import Path
from urllib.parse import quote

import streamlit as st

import config
import database

NOTIFICATION_CSS = """
<style>
.match-notification {
    background: #151B2B;
    border: 1px solid #232C45;
    border-left: 4px solid #8B5CF6;
    border-radius: 16px;
    padding: 18px 20px;
    margin: 10px 0 16px;
}
.match-notification.unread { border-left-color: #3B82F6; }
.match-notification-title { color: #F3F4F6; font-weight: 700; }
.match-notification-meta { color: #9CA3AF; font-size: 0.84rem; margin-top: 6px; }
.match-notification h4 { color: #F3F4F6; margin: 0 0 8px; }
.match-notification-description { color: #CBD5E1; line-height: 1.6; white-space: pre-wrap; }
.match-person-details {
    background: rgba(139, 92, 246, 0.08);
    border: 1px solid rgba(139, 92, 246, 0.28);
    border-radius: 14px;
    padding: 14px 16px;
    margin: 12px 0;
}
</style>
"""


def _show_matched_item(item):
    image_path = item.get("image_path")
    if image_path:
        stored_path = Path(str(image_path))
        full_path = stored_path if stored_path.is_absolute() else config.BASE_DIR / stored_path
        try:
            if full_path.is_file():
                st.image(str(full_path), width=240)
            else:
                st.caption("Matched item photo is not available.")
        except OSError:
            st.caption("Matched item photo is not available.")
    else:
        st.caption("No photo was provided for the matched item.")

    date_text = item["item_date"].strftime("%d %b %Y") if item.get("item_date") else "Not provided"
    location = escape(item.get("location_name") or "Not provided")
    location_details = item.get("location_details")
    location_text = f"{location}<br>{escape(location_details)}" if location_details else location
    st.markdown(
        f'<div class="match-notification">'
        f'<div class="match-notification-title">{escape(item["item_name"])}</div>'
        f'<div class="match-notification-meta">'
        f'{escape(item["report_type"])} · {escape(item.get("category") or "Category not provided")}<br>'
        f'📍 {location_text}<br>📅 {date_text}</div>'
        f'<div class="match-notification-description">{escape(item.get("description") or "")}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _render_matched_person(person):
    name = person.get("name") or "Not provided"
    email = person.get("email")
    phone = person.get("phone")

    st.markdown("#### Matched Person Details")
    st.markdown(
        '<div class="match-person-details">'
        f'<b>Name:</b> {escape(name)}<br>'
        f'<b>Email:</b> {escape(email or "Not provided")}<br>'
        f'<b>Phone:</b> {escape(phone or "Not provided")}'
        '</div>',
        unsafe_allow_html=True,
    )

    contact_columns = st.columns(2)
    if email:
        with contact_columns[0]:
            st.markdown(
                f'[✉️ Email matched person](mailto:{quote(email, safe="@.+-_")})'
            )
    if phone:
        with contact_columns[1]:
            st.markdown(
                f'[📞 Call matched person](tel:{quote(phone, safe="+-()")})'
            )


def render_notifications(user_id):
    """Render the signed-in user's notifications and authorized contact details."""
    try:
        unread_count = database.get_unread_notification_count(user_id)
        notifications = database.get_notifications_for_user(user_id)
    except Exception as error:
        st.error("Your match notifications could not be loaded.")
        st.caption(f"Details: {error}")
        return

    st.markdown(NOTIFICATION_CSS, unsafe_allow_html=True)
    with st.expander(f"🔔 Notifications · {unread_count} unread", expanded=unread_count > 0):
        if not notifications:
            st.caption("No match notifications yet.")
            return

        for notification in notifications:
            read_label = "Read" if notification["is_read"] else "Unread"
            score = round(float(notification["final_score"] or 0.0) * 100)
            created_at = notification["created_at"]
            created_text = created_at.strftime("%d %b %Y, %H:%M") if created_at else ""
            unread_class = "" if notification["is_read"] else " unread"

            st.markdown(
                f'<div class="match-notification{unread_class}">'
                f'<div class="match-notification-title">{escape(notification["message"])}</div>'
                f'<div class="match-notification-meta">'
                f'Match #{notification["match_id"]} · {score}% similarity · '
                f'Status: {escape(notification["match_status"])} · {read_label}'
                f'{f" · {created_text}" if created_text else ""}'
                f'<br>Your report: {escape(notification["recipient_item"]["item_name"])}'
                f'</div></div>',
                unsafe_allow_html=True,
            )

            item_column, person_column = st.columns([1.2, 1], gap="medium")
            with item_column:
                st.markdown("#### Matching Item")
                _show_matched_item(notification["matched_item"])
            with person_column:
                _render_matched_person(notification["matched_person"])

            if not notification["is_read"]:
                if st.button(
                    "Mark as read",
                    key=f"notification_read_{notification['notification_id']}",
                    type="secondary",
                ):
                    try:
                        updated = database.mark_notification_read(
                            user_id, notification["notification_id"]
                        )
                    except Exception as error:
                        st.error("This notification could not be marked as read.")
                        st.caption(f"Details: {error}")
                    else:
                        if updated:
                            st.rerun()
                        st.error("This notification is no longer available to your account.")

