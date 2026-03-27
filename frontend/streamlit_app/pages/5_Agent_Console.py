from __future__ import annotations

import streamlit as st

from components.ui import inject_theme
from state.client import get, post


st.set_page_config(page_title="Agent Console", layout="wide")
inject_theme()
st.title("Agent Console")
st.subheader("Provider")
st.json(get("/api/agents/provider"))

with st.form("agent_profile"):
    agent_id = st.text_input("Agent id", value="agent_demo")
    agent_name = st.text_input("Agent name", value="Strategist")
    model_name = st.text_input("Model", value="heuristic-v1")
    system_prompt = st.text_area("System prompt", value="Play structured Avalon with concise public reasoning.")
    style = st.text_input("Style", value="calm_analyst")
    aggressiveness = st.slider("Aggressiveness", 0.0, 1.0, 0.4)
    deception = st.slider("Deception tendency", 0.0, 1.0, 0.3)
    if st.form_submit_button("Save agent"):
        post(
            "/api/agents",
            {
                "id": agent_id,
                "agent_name": agent_name,
                "model_name": model_name,
                "system_prompt": system_prompt,
                "persona_json": {"style": style, "aggressiveness": aggressiveness, "deception": deception},
                "voice_config_json": {},
            },
        )
        st.success("Agent saved")

st.subheader("Profiles")
st.json(get("/api/agents"))

agent_to_inspect = st.text_input("Inspect agent logs", value="agent_demo")
game_filter = st.text_input("Game filter", value=st.session_state.get("game_id", ""))
if st.button("Load logs"):
    suffix = f"?game_id={game_filter}" if game_filter else ""
    st.json(get(f"/api/agents/{agent_to_inspect}/logs{suffix}"))
