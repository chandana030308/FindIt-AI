"""
pages/login.py - Sign In / Create Account page for FindIt AI.

This file does NOT start a new app and does NOT call st.set_page_config().
app.py imports render_login_page() and calls it when the
"Login / Register" page is selected:

    from pages.login import render_login_page
    ...
    elif current_page == "Login / Register":
        render_login_page()

It uses the existing functions in database.py (nothing is duplicated):
    authenticate_user(email, password) -> User or None
    create_user(name, email, password) -> User (raises ValueError for bad input)
"""

import re

import streamlit as st

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DEFAULT_MIN_PASSWORD_LENGTH = 6
AFTER_LOGIN_PAGE = "Dashboard"           # page name used by app.py navigation

REGISTER_FIELD_KEYS = ("reg_name", "reg_email", "reg_password", "reg_confirm")

# ---------------------------------------------------------------------------
# CSS (same palette as the homepage in app.py)
# ---------------------------------------------------------------------------
LOGIN_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

/* ---------- Tabs ---------- */
.stApp .stTabs [data-baseweb="tab-list"] {
    gap: 4px; padding: 5px; border-radius: 14px; background: #0D1117;
    border: 1px solid #232C45; margin-bottom: 16px;
}
.stApp .stTabs [data-baseweb="tab"] {
    flex: 1; height: 42px; border-radius: 10px; background: transparent; color: #94A3B8; font-weight: 600;
}
.stApp .stTabs [aria-selected="true"] {
    color: #FFFFFF; background: linear-gradient(135deg, #8B5CF6, #6D3FE0);
    box-shadow: 0 6px 16px rgba(139, 92, 246, 0.40);
}
.stApp .stTabs [data-baseweb="tab-highlight"],
.stApp .stTabs [data-baseweb="tab-border"] { display: none; }

/* ---------- Centered login layout ---------- */
.st-key-login_layout {
    width: 100%; max-width: 500px; min-height: calc(100vh - 5rem);
    margin: 0 auto; display: flex; flex-direction: column; justify-content: center;
}

/* ---------- Login card (the form) ---------- */
.stApp [data-testid="stForm"], .lg-card {
    background: #151B2B; border: 1px solid #232C45; border-radius: 24px; padding: 2rem 2rem 1.6rem 2rem;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.40), 0 0 50px rgba(139, 92, 246, 0.14);
}
.lg-card { text-align: center; }
.lg-form-title { font-size: 1.7rem; font-weight: 700; color: #FFFFFF; margin-bottom: 4px; }
.lg-form-sub { color: #94A3B8; font-size: 0.95rem; margin-bottom: 14px; }

/* ---------- Inputs ---------- */
.stApp .stTextInput label p, .stApp .stCheckbox label p { color: #FFFFFF !important; font-size: 0.9rem; }
.stApp .stCheckbox label p { color: #94A3B8 !important; }
.stApp div[data-baseweb="input"] {
    background: #0D1117 !important; border: 1px solid #232C45 !important; border-radius: 12px !important;
}
.stApp div[data-baseweb="base-input"] { background: transparent !important; }
.stApp div[data-baseweb="input"]:focus-within {
    border-color: #8B5CF6 !important; box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.25) !important;
}
.stApp .stTextInput input {
    color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; padding: 0.7rem 0.9rem !important;
}
.stApp .stTextInput input::placeholder { color: #64748B !important; -webkit-text-fill-color: #64748B !important; }
.stApp div[data-baseweb="input"] button { background: transparent !important; color: #94A3B8 !important; }

/* ---------- Submit buttons (same look as the homepage primary buttons) ---------- */
.stApp [data-testid="stFormSubmitButton"] button {
    width: 100%; border: none; border-radius: 12px; padding: 0.75rem 1.4rem; font-weight: 600;
    color: #FFFFFF; background: linear-gradient(135deg, #8B5CF6, #6D3FE0);
    box-shadow: 0 10px 24px rgba(139, 92, 246, 0.35); transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.stApp [data-testid="stFormSubmitButton"] button:hover {
    color: #FFFFFF; transform: translateY(-2px); box-shadow: 0 14px 30px rgba(139, 92, 246, 0.50);
}
.stApp [data-testid="stFormSubmitButton"] button p { color: #FFFFFF !important; }

/* ---------- Messages ---------- */
.stApp [data-testid="stAlert"] { border-radius: 12px; }

/* ---------- Responsive ---------- */
@media (max-width: 768px) {
    .st-key-login_layout {
        max-width: 100%; min-height: calc(100vh - 3rem); padding: 0 1rem; box-sizing: border-box;
    }
    .stApp [data-testid="stForm"], .lg-card { padding: 1.4rem; }
}
</style>
"""


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def _go_to(page_name):
    """Navigation callback (same session key used by go_to() in app.py)."""
    st.session_state.page = page_name


def _sign_out():
    st.session_state.logged_in = False
    st.session_state.user_id = None
    st.session_state.user_name = None
    st.session_state.user_email = None


def _init_session_state():
    st.session_state.setdefault("logged_in", False)
    st.session_state.setdefault("user_id", None)
    st.session_state.setdefault("user_name", None)
    st.session_state.setdefault("user_email", None)


def _min_password_length():
    """Use MIN_PASSWORD_LENGTH from config.py when it exists."""
    try:
        import config
        return int(getattr(config, "MIN_PASSWORD_LENGTH", DEFAULT_MIN_PASSWORD_LENGTH))
    except Exception:
        return DEFAULT_MIN_PASSWORD_LENGTH


def _get_database():
    """
    Import the existing database.py and confirm that the two functions we need
    exist. Shows a clear message and returns None if something is wrong.
    """
    try:
        import database
    except Exception as error:
        st.error(
            "The database could not be loaded. Check that database.py is in the "
            "project folder and that SQLAlchemy is installed (pip install sqlalchemy)."
        )
        st.caption(f"Details: {error}")
        return None

    missing = [name for name in ("authenticate_user", "create_user")
               if not callable(getattr(database, name, None))]
    if missing:
        st.error(f"database.py is missing these functions: {', '.join(missing)}.")
        return None
    return database


# ---------------------------------------------------------------------------
# Form handlers
# ---------------------------------------------------------------------------
def _handle_sign_in(email, password, remember_me):
    email = email.strip().lower()

    if not email or not password:
        st.warning("Please enter your email address and password.")
        return
    if not EMAIL_PATTERN.match(email):
        st.warning("Please enter a valid email address.")
        return

    database = _get_database()
    if database is None:
        return

    try:
        user = database.authenticate_user(email, password)
    except Exception as error:
        st.error("Something went wrong while signing you in. Please try again.")
        st.caption(f"Details: {error}")
        return

    if user is None:
        st.error("Incorrect email or password. Please try again.")
        return

    # Success: store the user in session state and go to the Dashboard
    st.session_state.logged_in = True
    st.session_state.user_id = user.user_id
    st.session_state.user_name = user.name
    st.session_state.user_email = user.email

    if remember_me:
        st.session_state.remembered_email = user.email
    else:
        st.session_state.pop("remembered_email", None)

    st.session_state.page = AFTER_LOGIN_PAGE
    st.rerun()


def _handle_register(name, email, password, confirm):
    name = name.strip()
    email = email.strip().lower()
    min_length = _min_password_length()

    if not name or not email or not password or not confirm:
        st.warning("Please fill in all the fields.")
        return
    if len(name) < 2:
        st.warning("Please enter your full name.")
        return
    if not EMAIL_PATTERN.match(email):
        st.warning("Please enter a valid email address.")
        return
    if len(password) < min_length:
        st.warning(f"Your password must be at least {min_length} characters long.")
        return
    if password != confirm:
        st.error("The two passwords do not match.")
        return

    database = _get_database()
    if database is None:
        return

    try:
        database.create_user(name, email, password)
    except ValueError as error:
        # database.py raises ValueError for problems like "email already exists"
        st.error(str(error))
        return
    except Exception as error:
        st.error("Something went wrong while creating your account. Please try again.")
        st.caption(f"Details: {error}")
        return

    # Success: clear the form, pre-fill the Sign In email and show a message
    st.session_state.reset_register_form = True
    st.session_state.prefill_email = email
    st.session_state.register_success = True
    st.rerun()


# ---------------------------------------------------------------------------
# UI pieces
# ---------------------------------------------------------------------------
def _render_sign_in_form():
    with st.form("sign_in_form", clear_on_submit=False):
        st.markdown(
            '<div class="lg-form-title">Sign In</div>'
            '<div class="lg-form-sub">Welcome back, please enter your details.</div>',
            unsafe_allow_html=True,
        )
        email = st.text_input("Email address", placeholder="you@example.com", key="login_email")
        # type="password" gives the built-in eye icon to show / hide the password
        password = st.text_input("Password", type="password", placeholder="Enter your password",
                                 key="login_password")
        remember_me = st.checkbox("Remember me", value="remembered_email" in st.session_state,
                                  key="login_remember")
        submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

    if submitted:
        _handle_sign_in(email, password, remember_me)


def _render_register_form():
    with st.form("register_form", clear_on_submit=False):
        st.markdown(
            '<div class="lg-form-title">Create Account</div>'
            '<div class="lg-form-sub">Join FindIt AI in less than a minute.</div>',
            unsafe_allow_html=True,
        )
        name = st.text_input("Full name", placeholder="Your full name", key="reg_name")
        email = st.text_input("Email address", placeholder="you@example.com", key="reg_email")
        password = st.text_input("Password", type="password",
                                 placeholder=f"At least {_min_password_length()} characters", key="reg_password")
        confirm = st.text_input("Confirm password", type="password",
                                placeholder="Repeat your password", key="reg_confirm")
        submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)

    if submitted:
        _handle_register(name, email, password, confirm)


def _render_signed_in_card():
    name = st.session_state.user_name or "there"
    st.markdown(
        f'<div class="lg-card"><div class="lg-form-title">Hello, {name}!</div>'
        f'<div class="lg-form-sub">You are signed in as {st.session_state.user_email}.</div></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    col1, col2 = st.columns(2)
    with col1:
        st.button("Go to Dashboard", key="login_go_dashboard", type="primary",
                  use_container_width=True, on_click=_go_to, args=(AFTER_LOGIN_PAGE,))
    with col2:
        st.button("Sign out", key="login_sign_out", type="secondary",
                  use_container_width=True, on_click=_sign_out)


# ---------------------------------------------------------------------------
# Main function: call this from app.py
# ---------------------------------------------------------------------------
def render_login_page():
    _init_session_state()
    st.markdown(LOGIN_CSS, unsafe_allow_html=True)

    # These must run BEFORE the input widgets are created
    if st.session_state.pop("reset_register_form", False):
        for key in REGISTER_FIELD_KEYS:
            st.session_state[key] = ""
    if "prefill_email" in st.session_state:
        st.session_state["login_email"] = st.session_state.pop("prefill_email")
    elif "login_email" not in st.session_state and "remembered_email" in st.session_state:
        st.session_state["login_email"] = st.session_state["remembered_email"]

    with st.container(key="login_layout"):
        if st.session_state.pop("register_success", False):
            st.success("Your account has been created. Open the Sign In tab to log in.")

        if st.session_state.logged_in:
            _render_signed_in_card()
        else:
            sign_in_tab, register_tab = st.tabs(["Sign In", "Create Account"])
            with sign_in_tab:
                _render_sign_in_form()
            with register_tab:
                _render_register_form()


# ---------------------------------------------------------------------------
# Safety net: Streamlit lists every file inside "pages/" as a separate page.
# If someone opens this file directly, explain how to use it instead of
# showing an empty screen.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.info("This is the login module for FindIt AI. Please start the app with "
            "`streamlit run app.py` and use the Login / Register link in the sidebar.")