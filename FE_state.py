import streamlit as st

from models.global_settings import LLMConfig, GlobalSettings


def init_state() -> GlobalSettings:
    if "app_config" not in st.session_state:
        st.session_state.app_config = GlobalSettings(
            # agents={
            #     "developer": LLMConfig(model="qwen2.5-coder:7b"),
            #     "refactors": LLMConfig(model="qwen2.5-coder:7b"),
            #     "hacker": LLMConfig(model="deepseek-r1:7b", temperature=0.7),
            #     "judge": LLMConfig(model="phi3.5:latest", temperature=0.0)
            # }
        )

    return st.session_state.app_config
