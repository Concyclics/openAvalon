from __future__ import annotations

import streamlit as st

from components.ui import inject_theme
from state.client import get, post


st.set_page_config(page_title="Player View", layout="wide")
inject_theme()
st.title("Player View")

game_id = st.text_input("Game id", value=st.session_state.get("game_id", ""))
player_id = st.text_input("Player id", value=st.session_state.get("player_id", "host_1"))
if game_id and player_id:
    view = get(f"/api/games/{game_id}/player/{player_id}")
    st.session_state["player_id"] = player_id
    top = st.columns(4)
    top[0].metric("Role", view.get("role") or "-")
    top[1].metric("Alignment", view.get("alignment") or "-")
    top[2].metric("Phase", view["game"]["phase"])
    top[3].metric("Round", view["game"]["round_number"])
    st.write("Private hints:", view["private_hints"])
    st.write("Latest memory:", view["latest_memory"])

    st.subheader("Allowed actions")
    st.write(view["game"]["allowed_actions"])

    if "propose_team" in view["game"]["allowed_actions"]:
        team = st.multiselect("Select quest team", options=[player["player_id"] for player in view["game"]["players"]], default=view["game"]["proposal_team"])
        if st.button("Submit proposal"):
            post(f"/api/games/{game_id}/proposal", {"player_id": player_id, "team": team})
            st.rerun()

    if "speak" in view["game"]["allowed_actions"]:
        speech = st.text_area("Speech", value="I want more discussion before trusting this team.")
        if st.button("Send speech"):
            post(f"/api/games/{game_id}/speech", {"player_id": player_id, "speech": speech})
            st.rerun()

    if "vote" in view["game"]["allowed_actions"]:
        vote = st.radio("Vote", options=["approve", "reject"], horizontal=True)
        if st.button("Submit vote"):
            post(f"/api/games/{game_id}/vote", {"player_id": player_id, "vote": vote})
            st.rerun()

    if "quest_action" in view["game"]["allowed_actions"]:
        options = ["success", "fail"] if view.get("alignment") == "evil" else ["success"]
        action = st.radio("Quest action", options=options, horizontal=True)
        if st.button("Submit quest action"):
            post(f"/api/games/{game_id}/quest", {"player_id": player_id, "action": action})
            st.rerun()

    if "assassinate" in view["game"]["allowed_actions"]:
        target = st.selectbox("Assassination target", options=[player["player_id"] for player in view["game"]["players"] if player["player_id"] != player_id])
        if st.button("Confirm assassination"):
            post(f"/api/games/{game_id}/assassination", {"player_id": player_id, "target_player_id": target})
            st.rerun()

