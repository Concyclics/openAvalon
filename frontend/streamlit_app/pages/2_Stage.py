from __future__ import annotations

import streamlit as st

from components.ui import inject_theme
from state.client import get


st.set_page_config(page_title="Stage", layout="wide")
inject_theme()
st.title("Main Stage")

game_id = st.text_input("Game id", value=st.session_state.get("game_id", ""))
if game_id:
    game = get(f"/api/games/{game_id}")
    top = st.columns(6)
    top[0].metric("Round", game["round_number"])
    top[1].metric("Phase", game["phase"])
    top[2].metric("Leader", game.get("leader_player_id") or "-")
    top[3].metric("Team size", game["required_team_size"])
    top[4].metric("Success", game["quest_score"]["success"])
    top[5].metric("Fail", game["quest_score"]["fail"])

    left, center, right = st.columns([1.2, 1.4, 1.1])
    with left:
        st.subheader("Transcript")
        for item in game["transcript"][-20:]:
            st.write(f"{item['player_id']}: {item['speech']}")
    with center:
        st.subheader("Players")
        for player in game["players"]:
            markers = []
            if player["is_leader"]:
                markers.append("Leader")
            if player["on_team"]:
                markers.append("On Team")
            if player["vote"]:
                markers.append(player["vote"])
            st.markdown(f"**{player['display_name']}** ({player['player_type']}) - {', '.join(markers) or 'Idle'}")
    with right:
        st.subheader("History")
        st.write("Proposals")
        st.json(game["proposal_history"])
        st.write("Votes")
        st.json(game["vote_history"][-10:])
        st.write("Quests")
        st.json(game["quest_history"])

