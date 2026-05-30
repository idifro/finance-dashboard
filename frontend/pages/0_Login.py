import os

import httpx
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Login — Personal Finance", page_icon="🔐", layout="centered")

# Already logged in → skip to upload
if st.session_state.get("token"):
    st.switch_page("pages/1_Upload.py")

st.title("🔐 Personal Finance Dashboard")
st.markdown("Sign in to manage your finances.")

tab_login, tab_register = st.tabs(["Login", "Create Account"])

# ─── Login ────────────────────────────────────────────────────────────────────

with tab_login:
    with st.form("login_form"):
        username = st.text_input("Username or Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

    if submitted:
        if not username or not password:
            st.error("Please enter your username/email and password.")
        else:
            try:
                with httpx.Client(timeout=10) as client:
                    r = client.post(
                        f"{BACKEND_URL}/api/v1/auth/login",
                        json={"username": username, "password": password},
                    )
                if r.status_code == 401:
                    st.error("Invalid username or password.")
                elif r.status_code == 403:
                    st.error("Your account is disabled. Contact the administrator.")
                else:
                    r.raise_for_status()
                    data = r.json()
                    st.session_state["token"] = data["access_token"]
                    st.session_state["user_id"] = data["user_id"]
                    st.session_state["username"] = data["username"]
                    st.session_state["email"] = data["email"]
                    st.switch_page("pages/1_Upload.py")
            except httpx.RequestError as e:
                st.error(f"Cannot reach backend: {e}")
            except httpx.HTTPStatusError as e:
                st.error(f"Login failed: {e.response.text}")

# ─── Register ─────────────────────────────────────────────────────────────────

with tab_register:
    with st.form("register_form"):
        reg_email = st.text_input("Email")
        reg_username = st.text_input("Username")
        reg_password = st.text_input("Password", type="password", key="reg_pwd")
        reg_confirm = st.text_input("Confirm Password", type="password", key="reg_confirm")
        reg_submitted = st.form_submit_button(
            "Create Account", type="primary", use_container_width=True
        )

    if reg_submitted:
        if not reg_email or not reg_username or not reg_password:
            st.error("All fields are required.")
        elif reg_password != reg_confirm:
            st.error("Passwords do not match.")
        elif len(reg_password) < 8:
            st.error("Password must be at least 8 characters.")
        else:
            try:
                with httpx.Client(timeout=10) as client:
                    r = client.post(
                        f"{BACKEND_URL}/api/v1/auth/register",
                        json={
                            "email": reg_email,
                            "username": reg_username,
                            "password": reg_password,
                        },
                    )
                if r.status_code == 400:
                    st.error("Email or username already registered.")
                else:
                    r.raise_for_status()
                    data = r.json()
                    st.session_state["token"] = data["access_token"]
                    st.session_state["user_id"] = data["user_id"]
                    st.session_state["username"] = data["username"]
                    st.session_state["email"] = data["email"]
                    st.success("Account created!")
                    st.switch_page("pages/1_Upload.py")
            except httpx.RequestError as e:
                st.error(f"Cannot reach backend: {e}")
            except httpx.HTTPStatusError as e:
                st.error(f"Registration failed: {e.response.text}")
