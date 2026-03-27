from __future__ import annotations

import streamlit as st

from components.ui import inject_theme
from state.client import get, post


st.set_page_config(page_title="Experiments", layout="wide")
inject_theme()
st.title("Experiments")

with st.form("run_experiment"):
    requested_games = st.number_input("Games", min_value=1, max_value=200, value=20)
    player_count = st.selectbox("Player count", options=[5, 6], index=0)
    seed_start = st.number_input("Seed start", min_value=1, value=1)
    seed_count = st.number_input("Seed count", min_value=1, max_value=20, value=3)
    if st.form_submit_button("Run experiment"):
        run = post(
            "/api/experiments/runs",
            {
                "requested_games": int(requested_games),
                "player_count": int(player_count),
                "seed_start": int(seed_start),
                "seed_count": int(seed_count),
            },
        )
        st.session_state["run_id"] = run["id"]
        st.json(run)

run_id = st.text_input("Run id", value=st.session_state.get("run_id", ""))
if run_id:
    st.json(get(f"/api/experiments/{run_id}"))
