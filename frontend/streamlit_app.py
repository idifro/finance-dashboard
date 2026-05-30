import streamlit as st

st.set_page_config(
    page_title="Personal Finance Dashboard",
    page_icon="₹",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("Personal Finance Dashboard")
st.markdown(
    """
    Welcome to your **local-first personal finance intelligence system**.

    Use the sidebar to navigate:

    | Page | Purpose |
    |------|---------|
    | **Upload** | Import bank, credit card, and investment statements |
    | **Review** | Verify and correct auto-categorized transactions |
    | **Dashboard** | Spending trends, category breakdowns, budget tracking |
    | **Goals** | Emergency fund, SIP targets, piggy bank goals |
    | **Investments** | Mutual fund and SIP tracking |
    | **Chat** | Ask questions about your finances |

    ---
    **Principle:** *Code for truth. LLMs for interpretation.*
    """
)
