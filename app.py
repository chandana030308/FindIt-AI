"""
FindIt AI - Lost and Found Matching System
Homepage (app.py)

Run with:  streamlit run app.py
"""

from pathlib import Path

import streamlit as st
from pages.dashboard import render_page as render_dashboard
from pages.login import render_login_page
from pages.report_found_item import render_page as render_found_item_page
from pages.report_lost_item import render_page as render_lost_item_page
from modules.notifications import render_notifications

# ---------------------------------------------------------------------------
# 1. PAGE CONFIGURATION (must be the first Streamlit command)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="FindIt AI - Lost and Found Matching System",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 2. APP DATA (navigation items, sample statistics, placeholder messages)
# ---------------------------------------------------------------------------
# (page name, icon)
PAGES = [
    ("Dashboard", "📊"),
    ("Report Lost Item", "🔎"),
    ("Report Found Item", "📦"),
    ("Find Matches", "✨"),
    ("My Items", "🗂️"),
]

# Short description shown on pages that are not built yet
PAGE_INFO = {
    "Dashboard": "Your personal overview: recent reports, match alerts and activity.",
    "Report Lost Item": "A form where you describe what you lost, upload a photo and mark where you lost it.",
    "Report Found Item": "A form where you describe what you found, upload a photo and mark where you found it.",
    "Find Matches": "AI-ranked list of possible matches for your reported items.",
    "My Items": "All the items you reported, with their status and match history.",
    "Login / Register": "Create an account or sign in to manage your reports.",
}

FEATURES = [
    ("📝", "Text Matching",
     "Understands item descriptions, even when two people describe the same item in different words.",
     ["Descriptions", "Colours", "Brands"]),
    ("🖼️", "Image Matching",
     "Compares the photos people upload to spot items that look alike.",
     ["Photos", "Shape", "Colour"]),
    ("📍", "Location Matching",
     "Finds items that were reported close to where yours went missing.",
     ["Nearby", "Campus", "Area"]),
]

# ---------------------------------------------------------------------------
# 3. SESSION STATE (used for navigation)
# ---------------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = "Home"


def go_to(page_name):
    """Callback used by every navigation button."""
    st.session_state.page = page_name


def logout_user(next_page="Home"):
    """Clear the current user's authentication state and choose the next page."""
    st.session_state.logged_in = False
    st.session_state.user_id = None
    st.session_state.user_name = None
    st.session_state.user_email = None
    for key in (
        "remembered_email",
        "prefill_email",
        "login_email",
        "login_password",
        "login_remember",
        "reg_name",
        "reg_email",
        "reg_password",
        "reg_confirm",
        "register_success",
        "reset_register_form",
    ):
        st.session_state.pop(key, None)
    st.session_state.page = next_page


# ---------------------------------------------------------------------------
# 4. CUSTOM CSS
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --bg: #0D1117;
    --sidebar: #151B2B;
    --card: #131A2A;
    --border: #232C45;
    --primary: #8B5CF6;
    --secondary: #3B82F6;
    --success: #22C55E;
    --text: #F3F4F6;
    --muted: #9CA3AF;
}

/* ---------- Base ---------- */
html, body, [class*="css"], .stApp, button, input, textarea {
    font-family: 'Inter', sans-serif !important;
}
.stApp { background-color: var(--bg); color: var(--text); }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.5rem; padding-bottom: 3rem; max-width: 1200px; }

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] {
    background-color: var(--sidebar);
    border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] { display: none; }
.brand { display: flex; align-items: center; gap: 12px; padding: 6px 4px 18px 4px; }
.brand-logo {
    width: 44px; height: 44px; border-radius: 14px;
    background: linear-gradient(135deg, #8B5CF6, #3B82F6);
    display: flex; align-items: center; justify-content: center;
    font-size: 22px; box-shadow: 0 8px 20px rgba(139, 92, 246, 0.35);
}
.brand-name { font-size: 1.3rem; font-weight: 800; color: #fff; line-height: 1.1; }
.brand-sub { font-size: 0.75rem; color: var(--muted); }
/* Sidebar navigation buttons */
section[data-testid="stSidebar"] .stButton > button {
    width: 100%; justify-content: flex-start; text-align: left;
    padding: 0.6rem 0.9rem; border-radius: 12px; font-weight: 500;
}
section[data-testid="stSidebar"] .stButton > button[kind="secondary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
    background: transparent; border: 1px solid transparent; color: #C9D1E0; box-shadow: none;
}
section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover,
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {
    background: rgba(139, 92, 246, 0.10); border: 1px solid rgba(139, 92, 246, 0.25); color: #fff;
}
/* Active page in the sidebar */
section[data-testid="stSidebar"] .stButton > button[kind="primary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
    background: rgba(139, 92, 246, 0.18); border: 1px solid rgba(139, 92, 246, 0.5);
    color: #fff; box-shadow: none;
}

/* ---------- Main area buttons ---------- */
.stButton > button {
    border-radius: 12px; font-weight: 600; padding: 0.7rem 1.4rem;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.st-key-top_login button,
.st-key-top_account_menu [data-testid="stPopoverButton"] {
    background: #3B82F6; color: #fff; border: 1px solid #3B82F6; border-radius: 12px;
    box-shadow: 0 6px 16px rgba(59, 130, 246, 0.22);
}
.st-key-top_login button:hover,
.st-key-top_account_menu [data-testid="stPopoverButton"]:hover {
    background: #2563EB; border-color: #2563EB; color: #fff;
    transform: translateY(-2px); box-shadow: 0 10px 22px rgba(59, 130, 246, 0.32);
}
[data-testid="stPopoverBody"] {
    background: #151B2B; border: 1px solid #232C45; border-radius: 14px; padding: 0.45rem;
}
[data-testid="stPopoverBody"] .stButton > button {
    width: 100%; justify-content: flex-start; text-align: left; border-radius: 10px;
    background: transparent; color: #E5E7EB; border: 1px solid transparent;
    padding: 0.55rem 0.75rem; box-shadow: none;
}
[data-testid="stPopoverBody"] .stButton > button:hover {
    background: rgba(139, 92, 246, 0.14); border-color: rgba(139, 92, 246, 0.35);
    color: #fff; transform: none;
}
.stButton > button[kind="primary"],
[data-testid="stBaseButton-primary"] {
    background: linear-gradient(135deg, #8B5CF6, #6D3FE0);
    color: #fff; border: none; box-shadow: 0 10px 24px rgba(139, 92, 246, 0.35);
}
.stButton > button[kind="primary"]:hover,
[data-testid="stBaseButton-primary"]:hover {
    transform: translateY(-2px); box-shadow: 0 14px 30px rgba(139, 92, 246, 0.5); color: #fff;
}
.stButton > button[kind="secondary"],
[data-testid="stBaseButton-secondary"] {
    background: rgba(59, 130, 246, 0.08); color: #fff; border: 1px solid rgba(59, 130, 246, 0.55);
}
.stButton > button[kind="secondary"]:hover,
[data-testid="stBaseButton-secondary"]:hover {
    background: rgba(59, 130, 246, 0.18); border-color: #3B82F6; transform: translateY(-2px); color: #fff;
}

/* ---------- Hero ---------- */
.hero-title { font-size: 3.4rem; font-weight: 800; line-height: 1.1; letter-spacing: -0.02em; margin: 0 0 18px 0; color: #fff; }
.gradient-text {
    background: linear-gradient(90deg, #A78BFA, #8B5CF6 45%, #3B82F6);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent; color: transparent;
}
.hero-text { font-size: 1.08rem; line-height: 1.7; color: var(--muted); max-width: 560px; margin-bottom: 26px; }

/* ---------- Section headings ---------- */
.section-title { text-align: center; font-size: 2rem; font-weight: 700; color: #fff; margin: 56px 0 8px 0; }
.section-sub { text-align: center; color: var(--muted); margin-bottom: 28px; font-size: 1rem; }

/* ---------- Cards ---------- */
.card {
    background: var(--card); border: 1px solid var(--border); border-radius: 18px;
    padding: 24px; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35); height: 100%;
}
.stat-icon {
    width: 46px; height: 46px; border-radius: 14px; display: flex; align-items: center;
    justify-content: center; font-size: 22px; margin-bottom: 14px;
}
.purple { background: rgba(139, 92, 246, 0.18); }
.blue { background: rgba(59, 130, 246, 0.18); }
.green { background: rgba(34, 197, 94, 0.18); }
.card h3 { margin: 0 0 8px 0; font-size: 1.2rem; font-weight: 700; color: #fff; }
.card p { margin: 0; color: var(--muted); line-height: 1.65; font-size: 0.95rem; }

.feature-card { border-top: 3px solid var(--primary); }
.chips { margin-top: 16px; }
.chip {
    display: inline-block; font-size: 0.75rem; font-weight: 600; color: #C4B5FD;
    background: rgba(139, 92, 246, 0.14); border-radius: 999px; padding: 4px 11px; margin: 0 6px 6px 0;
}

/* ---------- Placeholder pages ---------- */
.coming-soon { text-align: center; padding: 60px 24px; }
.coming-soon .big { font-size: 3rem; margin-bottom: 8px; }
.coming-soon h2 { color: #fff; margin: 0 0 10px 0; }
.coming-soon p { color: var(--muted); max-width: 480px; margin: 0 auto 8px auto; }

/* ---------- Footer ---------- */
.footer { text-align: center; color: var(--muted); font-size: 0.85rem; margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--border); }

/* ---------- Responsive ---------- */
@media (max-width: 768px) {
    .block-container { padding-left: 1rem; padding-right: 1rem; }
    .hero-title { font-size: 2.3rem; }
    .section-title { font-size: 1.6rem; }
    .card { margin-bottom: 12px; }
}
</style>
"""


def load_background_effects():
    """Load only the ambient animation rules from the shared stylesheet."""
    css_path = Path(__file__).resolve().parent / "assets" / "style.css"
    css = css_path.read_text(encoding="utf-8")
    marker = "/* ---------- 12. Ambient background animation ---------- */"
    _, separator, effects_css = css.partition(marker)
    if not separator:
        raise RuntimeError(f"Background animation section not found in {css_path}")
    return marker + effects_css


# Hero illustration: a magnifying glass finding a lost bag, with a map pin and a match badge
HERO_SVG = """
<svg viewBox="0 0 480 420" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;">
<defs>
<linearGradient id="fg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B5CF6"/><stop offset="1" stop-color="#3B82F6"/></linearGradient>
<radialGradient id="fglow" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#8B5CF6" stop-opacity="0.38"/><stop offset="1" stop-color="#8B5CF6" stop-opacity="0"/></radialGradient>
<pattern id="fdots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.2" fill="#2A3350"/></pattern>
</defs>
<rect x="10" y="10" width="460" height="400" rx="28" fill="#111827" stroke="#232C45"/>
<rect x="10" y="10" width="460" height="400" rx="28" fill="url(#fdots)"/>
<circle cx="240" cy="205" r="175" fill="url(#fglow)"/>
<path d="M95 330 C 150 250, 230 350, 330 175" fill="none" stroke="#3B82F6" stroke-width="3" stroke-dasharray="8 8" stroke-linecap="round" opacity="0.85"/>
<circle cx="95" cy="330" r="7" fill="#3B82F6"/>
<rect x="195" y="162" width="82" height="66" rx="16" fill="#8B5CF6"/>
<path d="M214 162 v-10 a22 22 0 0 1 44 0 v10" fill="none" stroke="#C4B5FD" stroke-width="6" stroke-linecap="round"/>
<rect x="210" y="190" width="52" height="24" rx="8" fill="#6D3FE0"/>
<circle cx="236" cy="202" r="4" fill="#C4B5FD"/>
<circle cx="236" cy="192" r="86" fill="rgba(139,92,246,0.07)" stroke="url(#fg1)" stroke-width="14"/>
<line x1="298" y1="254" x2="362" y2="318" stroke="url(#fg1)" stroke-width="20" stroke-linecap="round"/>
<path d="M375 70 a26 26 0 0 1 26 26 c0 20 -26 48 -26 48 s-26 -28 -26 -48 a26 26 0 0 1 26 -26z" fill="#3B82F6"/>
<circle cx="375" cy="96" r="9" fill="#0D1117"/>
<rect x="46" y="74" width="48" height="80" rx="11" fill="#151B2B" stroke="#8B5CF6" stroke-width="3"/>
<rect x="54" y="86" width="32" height="48" rx="4" fill="#232C45"/>
<circle cx="70" cy="144" r="3.5" fill="#8B5CF6"/>
<rect x="196" y="324" width="236" height="62" rx="16" fill="#0D1117" stroke="#22C55E" stroke-width="2"/>
<circle cx="230" cy="355" r="15" fill="#22C55E"/>
<path d="M222 355 l6 6 l11 -12" fill="none" stroke="#0D1117" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
<text x="256" y="350" fill="#FFFFFF" font-family="Inter, sans-serif" font-size="15" font-weight="700">Match found</text>
<text x="256" y="370" fill="#9CA3AF" font-family="Inter, sans-serif" font-size="12">94% similar, 0.4 km away</text>
</svg>
"""


# ---------------------------------------------------------------------------
# 5. HELPER FUNCTIONS FOR REUSABLE UI PIECES
# ---------------------------------------------------------------------------
def feature_card(icon, title, text, chips):
    """Return the HTML for one AI feature card."""
    chip_html = "".join(f'<span class="chip">{c}</span>' for c in chips)
    return (
        f'<div class="card feature-card">'
        f'<div class="stat-icon purple">{icon}</div>'
        f'<h3>{title}</h3><p>{text}</p>'
        f'<div class="chips">{chip_html}</div>'
        f'</div>'
    )


def section_heading(title, subtitle):
    st.markdown(
        f'<div class="section-title">{title}</div><div class="section-sub">{subtitle}</div>',
        unsafe_allow_html=True,
    )


def action_buttons(key_prefix):
    """Render the two report buttons used in the hero."""
    col1, col2, _ = st.columns([1, 1, 0.6])
    with col1:
        st.button("🔎  Report Lost Item", key=f"{key_prefix}_lost", type="primary",
                  use_container_width=True, on_click=go_to, args=("Report Lost Item",))
    with col2:
        st.button("📦  Report Found Item", key=f"{key_prefix}_found", type="secondary",
                  use_container_width=True, on_click=go_to, args=("Report Found Item",))


# ---------------------------------------------------------------------------
# 6. SIDEBAR
# ---------------------------------------------------------------------------
def render_sidebar():
    with st.sidebar:
        st.markdown(
            '<div class="brand"><div class="brand-logo">🔍</div>'
            '<div><div class="brand-name">FindIt AI</div>'
            '<div class="brand-sub">Lost and Found Matching</div></div></div>',
            unsafe_allow_html=True,
        )
        for name, icon in PAGES:
            is_active = st.session_state.page == name
            st.button(
                f"{icon}  {name}",
                key=f"nav_{name}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
                on_click=go_to,
                args=(name,),
            )
        st.markdown("---")
        st.button(
            "🚪  Logout",
            key="nav_logout",
            type="secondary",
            use_container_width=True,
            on_click=logout_user,
        )
# ---------------------------------------------------------------------------
# 7. HOMEPAGE SECTIONS
# ---------------------------------------------------------------------------
def render_hero():
    left, right = st.columns([1.1, 0.9], gap="large")
    with left:
        st.markdown(
            '<div class="hero-title">Lost Something? <span class="gradient-text">Let AI Find It.</span></div>'
            '<div class="hero-text">FindIt AI reads item descriptions, compares photos and checks where things '
            'were lost and found. It then suggests the most likely matches, so people can get their '
            'belongings back faster.</div>',
            unsafe_allow_html=True,
        )
        action_buttons("hero")
    with right:
        st.markdown(HERO_SVG, unsafe_allow_html=True)


def render_features():
    section_heading("Smart AI matching", "Three ways FindIt AI connects lost and found items")
    columns = st.columns(3, gap="medium")
    for col, (icon, title, text, chips) in zip(columns, FEATURES):
        with col:
            st.markdown(feature_card(icon, title, text, chips), unsafe_allow_html=True)


def render_footer():
    st.markdown(
        '<div class="footer">FindIt AI - Lost and Found Matching System</div>',
        unsafe_allow_html=True,
    )


def render_home():
    brand_column, login_column = st.columns([4, 1])
    with brand_column:
        st.markdown(
            '<div class="brand"><div class="brand-logo">🔍</div>'
            '<div class="brand-name">FindIt</div></div>',
            unsafe_allow_html=True,
        )
    with login_column:
        st.button(
            "Login / Register",
            key="top_login",
            type="primary",
            use_container_width=True,
            on_click=go_to,
            args=("Login / Register",),
        )

    render_hero()
    render_features()
    render_footer()


# ---------------------------------------------------------------------------
# 8. PLACEHOLDER PAGE (for pages that will be built later)
# ---------------------------------------------------------------------------
def render_placeholder(page_name):
    description = PAGE_INFO.get(page_name, "This page is being prepared.")
    icon = dict(PAGES).get(page_name, "🚧")
    st.markdown(
        f'<div class="card coming-soon"><div class="big">{icon}</div>'
        f'<h2>{page_name}</h2>'
        f'<p>This page is coming soon.</p>'
        f'<p>{description}</p></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    col, _ = st.columns([1, 3])
    with col:
        st.button("⬅️  Back to Home", key="back_home", type="primary",
                  use_container_width=True, on_click=go_to, args=("Home",))


# ---------------------------------------------------------------------------
# 9. MAIN APP
# ---------------------------------------------------------------------------
def main():
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    st.markdown(f"<style>{load_background_effects()}</style>", unsafe_allow_html=True)

    current_page = st.session_state.get("page", "Home")
    logged_in = bool(
        st.session_state.get("logged_in", False)
        and st.session_state.get("user_id") is not None
    )

    if not logged_in:
        st.markdown(
            """
            <style>
            section[data-testid="stSidebar"],
            button[data-testid="stSidebarCollapsedControl"],
            button[data-testid="stSidebarCollapseButton"] {
                display: none !important;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
        if current_page == "Login / Register":
            render_login_page()
        else:
            if current_page != "Home":
                st.session_state.page = "Home"
            render_home()
        return

    if current_page in ("Home", "Login / Register"):
        st.session_state.page = "Dashboard"
        current_page = "Dashboard"

    render_sidebar()
    render_notifications(st.session_state.user_id)

    if current_page == "Dashboard":
        render_dashboard()

    elif current_page == "Report Lost Item":
        render_lost_item_page()

    elif current_page == "Report Found Item":
        render_found_item_page()

    elif current_page == "Find Matches":
        try:
            from pages.find_matches import render_page as render_find_matches_page
        except ImportError as error:
            st.error("Find Matches could not load because a required module is unavailable.")
            st.caption(f"Details: {error}")
        else:
            render_find_matches_page()

    elif current_page == "My Items":
        from pages.my_items import render_page as render_my_items_page
        render_my_items_page()

    else:
        st.session_state.page = "Dashboard"
        st.rerun()

main()