import streamlit as st

st.set_page_config(
    page_title="Personal Finance Dashboard",
    page_icon="₹",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Redirect to login if not authenticated, or to uploads if already logged in
if not st.session_state.get("token"):
    st.switch_page("pages/0_Login.py")
else:
    st.switch_page("pages/1_Upload.py")
