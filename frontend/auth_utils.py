"""Shared auth utilities for all Streamlit pages."""

import streamlit as st


def require_auth() -> None:
    """Redirect to login if no valid session token. Call after set_page_config."""
    if not st.session_state.get("token"):
        st.switch_page("pages/0_Login.py")


def api_headers() -> dict[str, str]:
    """Return Authorization header dict for httpx calls."""
    token = st.session_state.get("token", "")
    return {"Authorization": f"Bearer {token}"}


def sidebar_user() -> None:
    """Render user info + logout button in the sidebar."""
    with st.sidebar:
        username = st.session_state.get("username", "User")
        email = st.session_state.get("email", "")
        st.markdown(f"**{username}**")
        if email:
            st.caption(email)
        st.divider()
        if st.button("Logout", use_container_width=True):
            for key in ("token", "user_id", "username", "email"):
                st.session_state.pop(key, None)
            st.switch_page("pages/0_Login.py")
