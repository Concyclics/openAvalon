from __future__ import annotations

import streamlit as st


def inject_theme() -> None:
    st.markdown(
        """
        <style>
        .stApp { background: radial-gradient(circle at top, #12203f 0%, #08101f 55%, #05070d 100%); color: #e6edf7; }
        [data-testid="stSidebar"] { background: rgba(10, 16, 30, 0.85); }
        .card { padding: 1rem; border: 1px solid rgba(181, 195, 222, 0.2); border-radius: 16px; background: rgba(13, 21, 39, 0.7); box-shadow: 0 8px 30px rgba(0,0,0,.25); }
        .good { border-left: 4px solid #7ab8ff; }
        .evil { border-left: 4px solid #cf5252; }
        .muted { color: #a7b2c8; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def card(title: str, body: str, css_class: str = "") -> None:
    st.markdown(f"<div class='card {css_class}'><h4>{title}</h4><div>{body}</div></div>", unsafe_allow_html=True)

