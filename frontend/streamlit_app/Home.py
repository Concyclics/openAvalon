from __future__ import annotations

import streamlit as st

from components.ui import inject_theme


st.set_page_config(page_title="openAvalon", layout="wide")
inject_theme()

st.title("openAvalon")
st.caption("Realtime AI Avalon prototype")

st.markdown(
    """
    这是一个可玩的 AI Avalon 原型台：

    - `Lobby` 建房、配座位、开局
    - `Stage` 观战主舞台
    - `Player View` 查看私有身份与执行动作
    - `God View` 查看真实身份、怀疑图和时间线
    - `Agent Console` 调试 Agent 配置
    """
)

