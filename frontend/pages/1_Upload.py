import os
import sys
import time

import httpx
import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from auth_utils import api_headers, require_auth, sidebar_user

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

# Status → progress fraction (0–1). Negative = error state.
_STATUS_PROGRESS: dict[str, float] = {
    "uploaded":          0.10,
    "classifying":       0.30,
    "parsing":           0.55,
    "parsed":            0.70,
    "validated":         0.85,
    "annotated":         1.00,
    "needs_password":    0.10,
    "parse_failed":     -1.0,
    "validation_failed": -1.0,
    "annotation_failed": 0.85,   # partial — still useful
    "finalized":         1.00,
}

_IN_PROGRESS = {"uploaded", "classifying", "parsing", "parsed", "validated"}


# ─── Helper functions ─────────────────────────────────────────────────────────

def _save_password(file_id: str, password: str) -> None:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.post(
                f"{BACKEND_URL}/api/v1/uploads/{file_id}/password",
                json={"password": password},
                headers=api_headers(),
            )
        r.raise_for_status()
        st.success("Password saved.")
        st.rerun()
    except Exception as e:
        st.error(f"Failed to save password: {e}")


def _delete_password(file_id: str) -> None:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.delete(
                f"{BACKEND_URL}/api/v1/uploads/{file_id}/password",
                headers=api_headers(),
            )
        r.raise_for_status()
        st.success("Password removed.")
        st.rerun()
    except Exception as e:
        st.error(f"Failed to remove password: {e}")


def _retry_parse(file_id: str) -> None:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.post(
                f"{BACKEND_URL}/api/v1/uploads/{file_id}/retry",
                headers=api_headers(),
            )
        r.raise_for_status()
        st.rerun()
    except Exception as e:
        st.error(f"Failed to retry: {e}")


def _status_badge(status: str) -> str:
    colours = {
        "uploaded": "blue", "classifying": "blue", "parsing": "blue",
        "parsed": "blue", "validated": "blue",
        "annotated": "green", "finalized": "green",
        "needs_password": "orange", "annotation_failed": "orange",
        "parse_failed": "red", "validation_failed": "red",
    }
    c = colours.get(status, "gray")
    return f":{c}[{status.upper()}]"


def _render_password_setter(file_id: str) -> None:
    """Inline expander shown immediately after a fresh PDF upload."""
    with st.expander("🔑 Set PDF password (optional)"):
        st.caption(
            "Some bank PDFs are password-protected. "
            "Store the password here so it can be unlocked automatically during parsing."
        )
        pwd = st.text_input(
            "Password",
            type="password",
            key=f"pwd_new_{file_id}",
            placeholder="Enter PDF password",
        )
        if st.button("Save Password", key=f"save_new_{file_id}"):
            if pwd:
                _save_password(file_id, pwd)
            else:
                st.warning("Password cannot be empty.")


def _render_password_manager(pdf_uploads: list[dict]) -> None:
    """Password management section for previously uploaded PDFs."""
    with st.expander("🔑 Manage PDF Passwords", expanded=False):
        st.caption("Set or remove stored passwords for password-protected PDF statements.")

        options = {u["original_filename"]: u["id"] for u in pdf_uploads}
        selected_name = st.selectbox("Select PDF", list(options.keys()), key="pwd_mgr_select")
        selected_id = options[selected_name]

        try:
            with httpx.Client(timeout=5) as client:
                r = client.get(
                    f"{BACKEND_URL}/api/v1/uploads/{selected_id}/password/status",
                    headers=api_headers(),
                )
            r.raise_for_status()
            currently_set = r.json().get("has_password", False)
        except Exception:
            currently_set = False

        if currently_set:
            st.success("🔒 Password is currently stored for this file.")
        else:
            st.info("🔓 No password stored for this file.")

        col_a, col_b = st.columns(2)
        with col_a:
            new_pwd = st.text_input(
                "New password", type="password",
                key=f"pwd_mgr_input_{selected_id}",
                placeholder="Enter PDF password",
            )
            if st.button("Save", key=f"pwd_mgr_save_{selected_id}", type="primary"):
                if new_pwd:
                    _save_password(selected_id, new_pwd)
                else:
                    st.warning("Password cannot be empty.")
        with col_b:
            if currently_set:
                st.write("")
                st.write("")
                if st.button("Remove Password", key=f"pwd_mgr_del_{selected_id}"):
                    _delete_password(selected_id)


# ─── Page ─────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Upload Statements", page_icon="📤", layout="wide")
require_auth()
sidebar_user()
st.title("📤 Upload Statements")
st.markdown(
    "Upload bank statements, credit card statements, or investment reports. "
    "Supported formats: **PDF, CSV, XLS, XLSX**."
)

# ─── Upload Form ──────────────────────────────────────────────────────────────
with st.form("upload_form", clear_on_submit=True):
    files = st.file_uploader(
        "Select files",
        type=["pdf", "csv", "xls", "xlsx"],
        accept_multiple_files=True,
        help="You can upload multiple files at once.",
    )
    submitted = st.form_submit_button("Upload", type="primary")

if submitted and files:
    st.subheader("Upload Results")

    multipart_files = [
        ("files", (f.name, f.getvalue(), f.type or "application/octet-stream"))
        for f in files
    ]

    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(
                f"{BACKEND_URL}/api/v1/uploads/",
                files=multipart_files,
                headers=api_headers(),
            )
        response.raise_for_status()
        results = response.json()
    except httpx.HTTPStatusError as e:
        st.error(f"Upload failed: {e.response.status_code} — {e.response.text}")
        results = []
    except httpx.RequestError as e:
        st.error(f"Cannot reach backend: {e}")
        results = []

    for result in results:
        is_dup = result["duplicate"]
        icon = "⚠️" if is_dup else "✅"
        color = "orange" if is_dup else "green"

        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([3, 1, 1, 4])
            col1.markdown(f"**{result['original_filename']}**")
            col2.markdown(":orange[DUPLICATE]" if is_dup else f":{color}[{result['status'].upper()}]")
            col3.markdown(f"`{result['file_type'] or 'unknown'}`")
            col4.markdown(f"{icon} {result['message']}")
            st.caption(f"Hash: `{result['file_hash'][:16]}…`")

            if not is_dup and result.get("file_type") == "pdf":
                _render_password_setter(result["id"])

elif submitted:
    st.warning("No files selected.")

# ─── Previously Uploaded Files ────────────────────────────────────────────────
st.divider()

col_hdr, col_refresh = st.columns([6, 1])
col_hdr.subheader("Previously Uploaded Files")
if col_refresh.button("↻ Refresh", use_container_width=True):
    st.rerun()

try:
    with httpx.Client(timeout=10) as client:
        resp = client.get(f"{BACKEND_URL}/api/v1/uploads/", headers=api_headers())
    resp.raise_for_status()
    uploads = resp.json()
except Exception as e:
    st.error(f"Could not load upload history: {e}")
    uploads = []

if not uploads:
    st.info("No files uploaded yet.")
else:
    # ── Per-file progress cards ────────────────────────────────────────────
    for u in uploads:
        status = u.get("status", "uploaded")
        progress = _STATUS_PROGRESS.get(status, 0.0)
        is_error = progress < 0
        is_done = status in ("annotated", "finalized")

        with st.container(border=True):
            c1, c2, c3 = st.columns([5, 2, 2])
            c1.markdown(f"**{u['original_filename']}**")
            c2.markdown(_status_badge(status))
            src = u.get("detected_source") or u.get("file_type") or "—"
            c3.markdown(f"`{src}`")

            if status == "needs_password":
                st.warning("Password required. Set it in the password manager below, then retry.")
                if st.button("↻ Retry", key=f"retry_{u['id']}", type="primary"):
                    _retry_parse(u["id"])
            elif is_error:
                st.error(f"Failed: {u.get('error_message') or status}")
                if st.button("Retry", key=f"retry_{u['id']}", type="secondary"):
                    _retry_parse(u["id"])
            elif is_done:
                st.progress(1.0, text="Complete ✓")
            else:
                label_map = {
                    "uploaded": "Queued…",
                    "classifying": "Classifying…",
                    "parsing": "Parsing…",
                    "parsed": "Validating…",
                    "validated": "Annotating…",
                }
                st.progress(progress, text=label_map.get(status, status))

    # ── Password manager ───────────────────────────────────────────────────
    pdf_uploads = [u for u in uploads if u.get("file_type") == "pdf"]
    if pdf_uploads:
        st.divider()
        _render_password_manager(pdf_uploads)

    # ── Auto-refresh while any file is in-progress ─────────────────────────
    any_active = any(u.get("status") in _IN_PROGRESS for u in uploads)
    if any_active:
        st.info("⏳ Processing in progress — page refreshes automatically every 4 s")
        time.sleep(4)
        st.rerun()
