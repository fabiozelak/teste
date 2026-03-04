from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from calibration import calibrate_stereo_from_folders
from comparison import compare_sequences
from pose_analysis import analyze_stereo_jump

st.set_page_config(page_title="Análise de Salto - Patinação", layout="wide")
st.title("Análise de salto com MediaPipe + Stereo")
st.write(
    "Faça upload dos vídeos das duas câmeras para o salto atual e para o movimento de referência. "
    "Também envie imagens de calibração (chessboard) para cada câmera."
)

with st.sidebar:
    st.header("Parâmetros")
    board_cols = st.number_input("Chessboard colunas internas", min_value=3, max_value=20, value=9)
    board_rows = st.number_input("Chessboard linhas internas", min_value=3, max_value=20, value=6)
    square_size = st.number_input(
        "Tamanho do quadrado (m)", min_value=0.001, max_value=0.5, value=0.024
    )
    min_calib_pairs = st.number_input(
        "Mínimo de pares válidos na calibração", min_value=3, max_value=40, value=8
    )
    min_visibility = st.slider("Visibilidade mínima do landmark", 0.0, 1.0, 0.5, 0.05)
    landmark_id = st.number_input("Landmark para comparação", min_value=0, max_value=32, value=24)
    axis = st.selectbox("Eixo comparado", ["x", "y", "z"], index=1)

col1, col2 = st.columns(2)
with col1:
    st.subheader("Vídeo candidato")
    cand_left = st.file_uploader("Câmera esquerda (candidato)", type=["mp4", "mov"], key="cand_l")
    cand_right = st.file_uploader("Câmera direita (candidato)", type=["mp4", "mov"], key="cand_r")

with col2:
    st.subheader("Vídeo referência")
    ref_left = st.file_uploader("Câmera esquerda (referência)", type=["mp4", "mov"], key="ref_l")
    ref_right = st.file_uploader("Câmera direita (referência)", type=["mp4", "mov"], key="ref_r")

st.subheader("Imagens de calibração (chessboard)")
calib_left_imgs = st.file_uploader(
    "Imagens câmera esquerda", type=["png", "jpg", "jpeg", "bmp", "tiff"], accept_multiple_files=True
)
calib_right_imgs = st.file_uploader(
    "Imagens câmera direita", type=["png", "jpg", "jpeg", "bmp", "tiff"], accept_multiple_files=True
)


def _save_files_to_dir(files: list, folder: Path) -> None:
    for file_obj in files:
        (folder / file_obj.name).write_bytes(file_obj.getbuffer())


if st.button("Processar análise"):
    required_videos = [cand_left, cand_right, ref_left, ref_right]
    if any(video is None for video in required_videos):
        st.error("Envie os 4 vídeos (candidato e referência, esquerda e direita).")
        st.stop()

    if not calib_left_imgs or not calib_right_imgs:
        st.error("Envie imagens de calibração para as duas câmeras.")
        st.stop()

    if len(calib_left_imgs) != len(calib_right_imgs):
        st.warning(
            "Quantidade de imagens de calibração esquerda/direita é diferente. "
            "Os pares serão formados por ordem até o menor conjunto."
        )

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            calib_l_dir = tmp_path / "calib_left"
            calib_r_dir = tmp_path / "calib_right"
            calib_l_dir.mkdir()
            calib_r_dir.mkdir()

            _save_files_to_dir(calib_left_imgs, calib_l_dir)
            _save_files_to_dir(calib_right_imgs, calib_r_dir)

            cand_l_path = tmp_path / "cand_left.mp4"
            cand_r_path = tmp_path / "cand_right.mp4"
            ref_l_path = tmp_path / "ref_left.mp4"
            ref_r_path = tmp_path / "ref_right.mp4"

            cand_l_path.write_bytes(cand_left.getbuffer())
            cand_r_path.write_bytes(cand_right.getbuffer())
            ref_l_path.write_bytes(ref_left.getbuffer())
            ref_r_path.write_bytes(ref_right.getbuffer())

            with st.spinner("Calibrando câmeras..."):
                calib = calibrate_stereo_from_folders(
                    calib_l_dir,
                    calib_r_dir,
                    board_size=(int(board_cols), int(board_rows)),
                    square_size=float(square_size),
                    min_valid_pairs=int(min_calib_pairs),
                )

            with st.spinner("Extraindo pose 3D com MediaPipe..."):
                candidate = analyze_stereo_jump(
                    cand_l_path, cand_r_path, calib, min_visibility=float(min_visibility)
                )
                reference = analyze_stereo_jump(
                    ref_l_path, ref_r_path, calib, min_visibility=float(min_visibility)
                )

            comparison = compare_sequences(
                candidate.dataframe,
                reference.dataframe,
                int(landmark_id),
                axis,
            )

        st.success(f"Análise concluída. Score médio (DTW MAE): {comparison.score:.4f}")
        st.caption(
            f"Frames processados (mínimo entre câmeras): candidato={candidate.total_frames}, "
            f"referência={reference.total_frames}"
        )

        plot_df = pd.DataFrame(
            {
                "amostra": range(len(comparison.aligned_candidate)),
                "Candidato": comparison.aligned_candidate,
                "Referência": comparison.aligned_reference,
            }
        ).melt(id_vars="amostra", var_name="sequência", value_name="valor")

        fig = px.line(
            plot_df,
            x="amostra",
            y="valor",
            color="sequência",
            title=f"Comparação do landmark {landmark_id} no eixo {axis}",
        )
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Comparação visual (lado a lado)")
        vcol1, vcol2 = st.columns(2)
        with vcol1:
            st.caption("Candidato - câmera esquerda")
            st.video(cand_left)
        with vcol2:
            st.caption("Referência - câmera esquerda")
            st.video(ref_left)
    except ValueError as exc:
        st.error(f"Erro de validação/processamento: {exc}")
    except Exception as exc:
        st.error(f"Erro inesperado durante análise: {exc}")
