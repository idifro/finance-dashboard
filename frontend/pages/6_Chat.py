import os
import sys

import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from auth_utils import require_auth, sidebar_user

st.set_page_config(page_title="Finance Chat", page_icon="💬", layout="wide")
require_auth()
sidebar_user()
st.title("💬 Finance Chat")
st.info("Coming soon — Chat with your financial data.")
