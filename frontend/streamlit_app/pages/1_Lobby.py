from __future__ import annotations

import streamlit as st

from components.ui import inject_theme
from state.client import get, post


st.set_page_config(page_title="Lobby", layout="wide")
inject_theme()
st.title("Lobby")

with st.form("create_room"):
    room_name = st.text_input("Room name", value="Avalon Arena")
    host_id = st.text_input("Host id", value="host_1")
    player_count = st.selectbox("Player count", options=[5, 6], index=0)
    submitted = st.form_submit_button("Create room")
    if submitted:
        room = post("/api/rooms", {"name": room_name, "host_id": host_id, "config": {"player_count": player_count}})
        st.session_state["room_id"] = room["id"]
        st.success(f"Created {room['id']}")

room_id = st.text_input("Room id", value=st.session_state.get("room_id", ""))
if room_id:
    room = get(f"/api/rooms/{room_id}")
    st.subheader(f"{room['name']} · {room['status']}")
    left, middle, right = st.columns([1, 1.2, 1])
    with left:
        st.markdown("### Config")
        st.json(room["config"])
    with middle:
        st.markdown("### Seats")
        for seat in room["seats"]:
            st.write(f"Seat {seat['seat_index']}: {seat['display_name']} ({seat['player_type']}) ready={seat['ready']}")
    with right:
        st.markdown("### Join room")
        with st.form("join_room"):
            player_id = st.text_input("Player id", value=f"player_{len(room['seats']) + 1}")
            display_name = st.text_input("Display name", value=player_id)
            player_type = st.selectbox("Type", options=["human", "agent", "observer"])
            seat_index = st.number_input("Seat index", min_value=0, max_value=max(room["config"]["player_count"] - 1, 0), value=min(len(room["seats"]), room["config"]["player_count"] - 1))
            if st.form_submit_button("Join"):
                updated = post(
                    f"/api/rooms/{room_id}/join",
                    {"player_id": player_id, "display_name": display_name, "player_type": player_type, "seat_index": int(seat_index)},
                )
                st.session_state["room_id"] = updated["id"]
                st.rerun()

    st.markdown("### Ready")
    ready_cols = st.columns(max(1, len(room["seats"])))
    for idx, seat in enumerate(room["seats"]):
        with ready_cols[idx]:
            if st.button(f"Toggle {seat['player_id']}", key=f"ready_{seat['player_id']}"):
                post(f"/api/rooms/{room_id}/ready", {"player_id": seat["player_id"], "ready": not seat["ready"]})
                st.rerun()

    if st.button("Start game"):
        result = post(f"/api/rooms/{room_id}/start", {"requested_by": room["host_id"]})
        st.session_state["game_id"] = result["game_id"]
        st.success(f"Game started: {result['game_id']}")

