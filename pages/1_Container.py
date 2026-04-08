from typing import Literal
import streamlit as st
from pathlib import Path
import subprocess

from FE_state import init_state
from models.models import GlobalSettings


st.set_page_config(page_title="Container Control", layout="wide")

conf = init_state()

st.title("🚀 Container Config")
st.title("🛠️ Container Control Center")


# -----------------------------
# 🔧 FUNÇÃO PARA BUSCAR IMAGENS
# -----------------------------
@st.cache_data(show_spinner=False)
def get_images(engine: Literal["Podman", "Docker"]):
    try:
        cmd = [engine.lower(), "images", "--format", "{{.Repository}}:{{.Tag}}"]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)

        imgs = [i for i in result.stdout.strip().split("\n") if i]
        return imgs if imgs else ["⚠️ Nenhuma imagem encontrada"]

    except Exception:
        return ["❌ Erro ao conectar com o engine"]


# -----------------------------
# 🔄 ENGINE (FORA DO FORM)
# -----------------------------
def on_engine_change():
    st.session_state.images = get_images(st.session_state.runtime)


runtime = st.selectbox(
    "SANDBOX_RUNTIME",
    ["Podman", "Docker"],
    index=0 if conf.sandbox.engine == "Podman" else 1,
    key="runtime",
    on_change=on_engine_change
)


# Inicializa imagens se não existir
if "images" not in st.session_state:
    st.session_state.images = get_images(runtime)

current_images = st.session_state.images


# -----------------------------
# 📦 FORM PRINCIPAL
# -----------------------------
with st.form("execution_form"):

    path_input = st.text_input(
        "Path Target:",
        placeholder="/home/projeto/data"
    )

    timeout = st.number_input(
        "SANDBOX_TIMEOUT (segundos)",
        value=int(conf.sandbox.timeout),
        step=1
    )

    selected_image = st.selectbox(
        "Selecione a Imagem:",
        current_images
    )

    submit_exec = st.form_submit_button("Save Config")


# -----------------------------
# 🚀 SUBMIT
# -----------------------------
if submit_exec:

    path = Path(path_input)

    if not path_input or not path.exists():
        st.error("❌ Erro: O path informado é inválido ou não existe.")

    elif "Erro" in selected_image:
        st.error("❌ Erro: Não foi possível selecionar uma imagem válida.")

    else:
        # Atualiza config global
        conf.sandbox.engine = runtime
        conf.sandbox.timeout = int(timeout)
        conf.sandbox.source_code_path = path
        conf.sandbox.image = selected_image

        st.success("✅ Configurações atualizadas com sucesso!")

        # Preview do comando
        st.code(
            f"{runtime.lower()} run -v {path}:/data "
            f"--timeout {timeout} {selected_image}"
        )