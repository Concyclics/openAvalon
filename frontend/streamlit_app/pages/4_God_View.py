from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from components.ui import inject_theme
from state.client import get


st.set_page_config(page_title="God View", layout="wide")
inject_theme()
st.title("God View")

game_id = st.text_input("Game id", value=st.session_state.get("game_id", ""))
if game_id:
    god = get(f"/api/games/{game_id}/god")
    left, center, right = st.columns([1, 1.4, 1])
    with left:
        st.subheader("Roles")
        st.json(god["roles"])
    with center:
        st.subheader("Suspicion Matrix")
        frame = pd.DataFrame(god["suspicion_matrix"])
        if not frame.empty:
            fig = px.scatter(frame, x="source", y="target", size=frame["score"].abs() + 0.1, color="score", color_continuous_scale="RdBu_r")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No suspicion updates yet.")
    with right:
        st.subheader("Agent Summaries")
        st.json(god["agent_summaries"])
        st.subheader("Latest Model Calls")
        st.json(god.get("latest_invocations", []))

    st.subheader("Timeline")
    st.dataframe(pd.DataFrame(god["timeline"]))
