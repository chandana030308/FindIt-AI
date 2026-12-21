"""
utils/ui.py - Shared design and small helpers for the FindIt AI pages.

Every page in pages/ imports from here, so the colours, cards and the
"please sign in" check are written only once.
"""

import html
from datetime import datetime, timezone

import streamlit as st

# ---------------------------------------------------------------------------
# Shared CSS (same palette as app.py and pages/login.py)
#   Background #0D1117   Panels #151B2B   Purple #8B5CF6   Blue #3B82F6
#   Green #22C55E        Text #FFFFFF     Secondary text #94A3B8
# ---------------------------------------------------------------------------
PAGE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

/* ---------- Page header ---------- */
.pg-hero {
    border-radius: 24px; padding: 30px 32px; margin-bottom: 24px; border: 1px solid #232C45;
    background:
        radial-gradient(circle at 0% 0%, rgba(139, 92, 246, 0.28), rgba(139, 92, 246, 0) 55%),
        radial-gradient(circle at 100% 100%, rgba(59, 130, 246, 0.20), rgba(59, 130, 246, 0) 50%),
        #151B2B;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35), 0 0 50px rgba(139, 92, 246, 0.10);
}
.pg-title { font-size: 2.1rem; font-weight: 800; color: #FFFFFF; letter-spacing: -0.02em; line-height: 1.2; margin: 0; }
.pg-sub { color: #94A3B8; font-size: 1rem; line-height: 1.6; margin-top: 8px; }
.pg-section { font-size: 1.15rem; font-weight: 700; color: #FFFFFF; margin: 30px 0 14px 0; }

/* ---------- Cards ---------- */
.pg-card {
    background: #151B2B; border: 1px solid #232C45; border-radius: 18px; padding: 22px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}
.pg-card-title { font-size: 1.05rem; font-weight: 700; color: #FFFFFF; margin-bottom: 14px; }
.pg-icon {
    width: 44px; height: 44px; border-radius: 13px; display: flex; align-items: center; justify-content: center;
    font-size: 21px; flex-shrink: 0;
}
.tint-purple { background: rgba(139, 92, 246, 0.18); }
.tint-blue { background: rgba(59, 130, 246, 0.18); }
.tint-green { background: rgba(34, 197, 94, 0.18); }
.pg-stat-value { font-size: 2.1rem; font-weight: 800; color: #FFFFFF; line-height: 1.1; margin-top: 14px; }
.pg-stat-label { color: #94A3B8; font-weight: 500; font-size: 0.92rem; margin-top: 4px; }

/* ---------- Activity list ---------- */
.pg-row { display: flex; align-items: center; gap: 14px; padding: 12px 0; border-bottom: 1px solid #1F2840; }
.pg-row:last-child { border-bottom: none; }
.pg-row .pg-icon { width: 38px; height: 38px; font-size: 17px; border-radius: 11px; }
.pg-row-text { color: #E2E8F0; font-size: 0.93rem; line-height: 1.45; flex: 1; }
.pg-row-time { color: #94A3B8; font-size: 0.78rem; white-space: nowrap; }

/* ---------- Progress bars and small facts ---------- */
.pg-bar-label { display: flex; justify-content: space-between; color: #E2E8F0; font-size: 0.88rem; margin: 12px 0 6px 0; }
.pg-bar-track { height: 8px; border-radius: 999px; background: #0D1117; overflow: hidden; }
.pg-bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #8B5CF6, #3B82F6); }
.pg-fact { display: flex; justify-content: space-between; padding: 9px 0; border-bottom: 1px solid #1F2840; font-size: 0.92rem; }
.pg-fact:last-of-type { border-bottom: none; }
.pg-fact span:first-child { color: #94A3B8; }
.pg-fact span:last-child { color: #FFFFFF; font-weight: 600; }
.pg-chip {
    display: inline-block; font-size: 0.78rem; font-weight: 600; color: #C4B5FD; margin: 0 6px 6px 0;
    background: rgba(139, 92, 246, 0.14); border: 1px solid rgba(139, 92, 246, 0.30); border-radius: 999px; padding: 4px 12px;
}
.pg-note { color: #94A3B8; font-size: 0.82rem; line-height: 1.6; margin-top: 14px; }
.pg-muted-title { color: #94A3B8; font-size: 0.8rem; font-weight: 600; margin: 18px 0 8px 0; }

/* ---------- Empty states ---------- */
.pg-empty { text-align: center; padding: 34px 16px; }
.pg-empty .big { font-size: 2.4rem; margin-bottom: 8px; }
.pg-empty h3 { color: #FFFFFF; margin: 0 0 6px 0; font-size: 1.1rem; }
.pg-empty p { color: #94A3B8; max-width: 420px; margin: 0 auto; line-height: 1.6; font-size: 0.92rem; }

/* ---------- Responsive ---------- */
@media (max-width: 768px) {
    .pg-hero { padding: 22px 20px; }
    .pg-title { font-size: 1.6rem; }
    .pg-stat-value { font-size: 1.7rem; }
}
</style>
"""


FORM_CSS = """
<style>
.st-key-sec_lost_details,
.st-key-sec_lost_photo,
.st-key-sec_lost_contact {
    background: #151B2B; border: 1px solid #232C45; border-radius: 18px;
    padding: 22px; margin-bottom: 16px;
}
.pg-help { color: #94A3B8; font-size: 0.86rem; line-height: 1.55; margin: 4px 0 12px; }
.stApp .stTextInput label p,
.stApp .stTextArea label p,
.stApp .stSelectbox label p,
.stApp .stDateInput label p,
.stApp .stFileUploader label p { color: #FFFFFF !important; }
.stApp div[data-baseweb="input"],
.stApp div[data-baseweb="textarea"],
.stApp div[data-baseweb="select"] > div {
    background: #0D1117 !important; border: 1px solid #232C45 !important; border-radius: 12px !important;
}
.stApp div[data-baseweb="input"]:focus-within,
.stApp div[data-baseweb="textarea"]:focus-within,
.stApp div[data-baseweb="select"] > div:focus-within {
    border-color: #8B5CF6 !important; box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.22) !important;
}
.stApp .stTextInput input,
.stApp .stTextArea textarea,
.stApp .stDateInput input {
    color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
}
.stApp [data-testid="stFileUploaderDropzone"] {
    background: #0D1117; border: 1px dashed #3B82F6; border-radius: 12px;
}
@media (max-width: 768px) {
    .st-key-sec_lost_details,
    .st-key-sec_lost_photo,
    .st-key-sec_lost_contact { padding: 16px; }
}
</style>
"""


# ---------------------------------------------------------------------------
# Session and navigation helpers
# ---------------------------------------------------------------------------
def inject_page_css():
    st.markdown(PAGE_CSS, unsafe_allow_html=True)


def inject_form_css():
    st.markdown(FORM_CSS, unsafe_allow_html=True)


def go_to(page_name):
    """Navigation callback: same session key as go_to() in app.py."""
    st.session_state.page = page_name


def is_logged_in():
    return bool(st.session_state.get("logged_in")) and st.session_state.get("user_id") is not None


def require_login():
    """
    Call at the top of every page. Returns True when a user is signed in.
    Otherwise it shows a friendly message with a Sign In button and returns False.
    """
    inject_page_css()
    if is_logged_in():
        return True
    st.markdown(
        empty_state("🔐", "Please sign in to continue",
                    "This page is only available to signed-in users. Sign in or create a free account."),
        unsafe_allow_html=True,
    )
    col, _ = st.columns([1, 2])
    with col:
        st.button("Go to Login / Register", key="require_login_button", type="primary",
                  use_container_width=True, on_click=go_to, args=("Login / Register",))
    return False


# ---------------------------------------------------------------------------
# Small text / HTML helpers (all return one-line strings, safe for st.markdown)
# ---------------------------------------------------------------------------
def esc(value):
    """Escape user text before placing it inside HTML."""
    return html.escape(str(value if value is not None else ""))


def to_naive_utc(moment):
    """Turn a datetime (aware or naive) into a naive UTC datetime. None stays None."""
    if moment is None:
        return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment


def time_ago(moment):
    """'just now', '5 min ago', '3 h ago', '2 days ago' or a date."""
    moment = to_naive_utc(moment)
    if moment is None:
        return ""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    seconds = (now - moment).total_seconds()
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)} h ago"
    if seconds < 7 * 86400:
        days = int(seconds // 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"
    return moment.strftime("%d %b %Y")


def page_header(title_html, subtitle):
    """Large header panel. title_html may contain already-escaped text."""
    st.markdown(
        f'<div class="pg-hero"><div class="pg-title">{title_html}</div>'
        f'<div class="pg-sub">{esc(subtitle)}</div></div>',
        unsafe_allow_html=True,
    )


def section_title(text):
    st.markdown(f'<div class="pg-section">{esc(text)}</div>', unsafe_allow_html=True)


def stat_card(icon, value, label, tint):
    return (
        f'<div class="pg-card"><div class="pg-icon {tint}">{icon}</div>'
        f'<div class="pg-stat-value">{value}</div><div class="pg-stat-label">{esc(label)}</div></div>'
    )


def empty_state(icon, title, text):
    return (
        f'<div class="pg-card pg-empty"><div class="big">{icon}</div>'
        f'<h3>{esc(title)}</h3><p>{esc(text)}</p></div>'
    )