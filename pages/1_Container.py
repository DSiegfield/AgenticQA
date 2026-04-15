from typing import Literal
import streamlit as st
from pathlib import Path
import subprocess

from FE_state import init_state
from utils.auto_image import (
    detect_project_type,
    build_project_image_stream
)

# ─────────────────────────────────────────────
# INIT
# ─────────────────────────────────────────────

st.set_page_config(page_title="Container Control", layout="wide")
state = init_state()

st.title("🚀 Container Config")
st.title("🛠️ Container Control Center")

# ─────────────────────────────────────────────
# 🔧 GET IMAGES
# ─────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def get_images(engine: Literal["Podman", "Docker"]):
    try:
        cmd = [engine.lower(), "images", "--format", "{{.Repository}}:{{.Tag}}"]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)

        imgs = [i for i in result.stdout.strip().split("\n") if i]
        return imgs if imgs else ["⚠️ Nenhuma imagem encontrada"]

    except Exception:
        return ["❌ Erro ao conectar com o engine"]


def on_engine_change():
    st.session_state.images = get_images(st.session_state.runtime)


# ─────────────────────────────────────────────
# ENGINE SELECT
# ─────────────────────────────────────────────

runtime = st.selectbox(
    "SANDBOX_RUNTIME",
    ["Podman", "Docker"],
    key="runtime",
    on_change=on_engine_change
)

if "images" not in st.session_state:
    st.session_state.images = get_images(runtime)

current_images = st.session_state.images


# ─────────────────────────────────────────────
# FORM
# ─────────────────────────────────────────────

with st.form("execution_form"):

    path_input = st.text_input(
        "Path Target:",
        placeholder="/home/projeto"
    )

    timeout = st.number_input(
        "SANDBOX_TIMEOUT (seconds)",
        value=int(state.sandbox.timeout),
        step=1
    )

    auto_build = st.checkbox(
        "🔧 Auto-build image from project",
        value=True
    )

    selected_image = st.selectbox(
        "Or select existing image:",
        current_images
    )

    submit_exec = st.form_submit_button("Save Config")


# ─────────────────────────────────────────────
# SUBMIT
# ─────────────────────────────────────────────

if submit_exec:

    path = Path(path_input)

    if not path_input or not path.exists():
        st.error("❌ Path inválido ou não existe.")
        st.stop()

    engine = runtime.lower()

    # ─────────────────────────────
    # 🔥 AUTO BUILD FLOW
    # ─────────────────────────────

    if auto_build:

        project_type = detect_project_type(path)

        if not project_type:
            st.error("❌ Tipo de projeto não suportado")
            st.stop()

        st.info(f"📦 Detected project type: {project_type}")

        # 🔥 STREAMING OUTPUT UI
        log_placeholder = st.empty()
        log_text = ""

        MAX_LOG = 20000  # prevent UI overload

        with st.spinner("🔧 Building container image..."):

            image_tag = None

            for chunk in build_project_image_stream(path, engine):

                # Se o generator devolver o resultado final
                if isinstance(chunk, tuple):
                    image_tag = chunk[1]
                    continue

                log_text += chunk
                log_text = log_text[-MAX_LOG:]

                log_placeholder.code(log_text, language="bash")

            # fallback se não veio tuple
            if not image_tag:
                # tenta extrair da última linha
                if "arena-auto:" in log_text:
                    image_tag = log_text.split("arena-auto:")[-1].strip()

        if not image_tag:
            st.error("❌ Falha ao construir imagem.")
            st.stop()

        st.success(f"✅ Image ready: {image_tag}")

        image = image_tag

    # ─────────────────────────────
    # 📦 MANUAL IMAGE
    # ─────────────────────────────

    else:

        if "Erro" in selected_image:
            st.error("❌ Imagem inválida.")
            st.stop()

        image = selected_image

    # ─────────────────────────────
    # 💾 SAVE CONFIG
    # ─────────────────────────────

    state.sandbox.engine = runtime
    state.sandbox.timeout = int(timeout)
    state.sandbox.source_code_path = path
    state.sandbox.image = image

    st.success("✅ Configurações atualizadas com sucesso!")

    # Preview command
    st.code(
        f"{engine} run -v {path}:/app -w /app {image}",
        language="bash"
    )