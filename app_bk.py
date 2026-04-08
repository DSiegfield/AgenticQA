import streamlit as st
import subprocess
from pathlib import Path

# Configurações de layout
st.set_page_config(page_title="Container Manager Pro", layout="wide")

# --- ESTADO DA SESSÃO (Para persistir dados entre abas) ---
if 'sandbox_runtime' not in st.session_state:
    st.session_state.sandbox_runtime = "Podman"
if 'robustness' not in st.session_state:
    st.session_state.robustness = 85

# --- TITULO ---
st.title("🛠️ Container Control Center")

# --- DEFINIÇÃO DAS ABAS ---
tab_exec, tab_config = st.tabs(["🚀 Execução", "⚙️ Configurações do Sandbox"])

# --- ABA 2: CONFIGURAÇÕES (Definida primeiro para clareza de lógica) ---
with tab_config:
    st.header("Parâmetros do Sistema")
    with st.form("config_form"):
        col1, col2 = st.columns(2)

        with col1:
            runtime = st.selectbox(
                "SANDBOX_RUNTIME",
                ["Podman", "Docker"],
                index=0 if st.session_state.sandbox_runtime == "Podman" else 1
            )
            timeout = st.number_input("SANDBOX_TIMEOUT (segundos)", value=60, step=1)

        with col2:
            iterations = st.number_input("MAX_ITERATIONS", value=5, step=1)
            # Threshold de 0 a 100 conforme solicitado
            robustness = st.slider("ROBUSTNESS_THRESHOLD (%)", 0, 100, st.session_state.robustness)

        save_config = st.form_submit_button("Salvar Configurações")

        if save_config:
            st.session_state.sandbox_runtime = runtime
            st.session_state.robustness = robustness
            st.success("Configurações atualizadas com sucesso!")

# --- ABA 1: EXECUÇÃO (O seu Form original melhorado) ---
with tab_exec:
    st.info(f"Engine Ativo: **{st.session_state.sandbox_runtime}** | Robustez: **{st.session_state.robustness}%**")


    # Função para buscar imagens baseada no engine da Aba de Configurações
    def get_images(engine):
        try:
            cmd = [engine.lower(), "images", "--format", "{{.Repository}}:{{.Tag}}"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            imgs = [i for i in result.stdout.strip().split("\n") if i]
            return imgs if imgs else ["Nenhuma imagem encontrada"]
        except:
            return ["Erro ao conectar com o engine"]


    with st.form("execution_form"):
        path_input = st.text_input("Path Target:", placeholder="/home/projeto/data")

        # Busca as imagens dinamicamente usando o estado global
        current_images = get_images(st.session_state.sandbox_runtime)
        selected_image = st.selectbox("Selecione a Imagem:", current_images)

        submit_exec = st.form_submit_button("Iniciar Container")

    if submit_exec:
        path = Path(path_input)
        if not path_input or not path.exists():
            st.error("❌ Erro: O path informado é inválido ou não existe.")
        elif "Erro" in selected_image:
            st.error("❌ Erro: Não foi possível selecionar uma imagem válida.")
        else:
            st.success(f"Enviando para o {st.session_state.sandbox_runtime}...")
            # Exemplo de feedback visual do que seria executado
            st.code(
                f"{st.session_state.sandbox_runtime.lower()} run -v {path}:/data --timeout {timeout} {selected_image}")