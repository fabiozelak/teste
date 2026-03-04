from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist


@dataclass
class ComparisonResult:
    score: float
    aligned_candidate: np.ndarray
    aligned_reference: np.ndarray


def _validate_signal(signal: np.ndarray, name: str) -> np.ndarray:
    if signal.ndim != 1:
        raise ValueError(f"Sinal {name} deve ser 1D.")
    if signal.size == 0:
        raise ValueError(f"Sinal {name} está vazio.")
    if np.any(np.isnan(signal)) or np.any(np.isinf(signal)):
        raise ValueError(f"Sinal {name} possui valores inválidos (NaN/Inf).")
    return signal.astype(float)


def _dtw_alignment(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    a = _validate_signal(a, "candidato")
    b = _validate_signal(b, "referência")

    dist = cdist(a[:, None], b[:, None], metric="euclidean")
    n, m = dist.shape

    dtw = np.full((n + 1, m + 1), np.inf)
    dtw[0, 0] = 0.0

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = dist[i - 1, j - 1]
            dtw[i, j] = cost + min(dtw[i - 1, j], dtw[i, j - 1], dtw[i - 1, j - 1])

    i, j = n, m
    path: list[tuple[int, int]] = []

    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        moves = np.array([dtw[i - 1, j], dtw[i, j - 1], dtw[i - 1, j - 1]])
        arg = int(np.argmin(moves))
        if arg == 0:
            i -= 1
        elif arg == 1:
            j -= 1
        else:
            i -= 1
            j -= 1

    while i > 0:
        path.append((i - 1, 0))
        i -= 1
    while j > 0:
        path.append((0, j - 1))
        j -= 1

    path.reverse()
    aligned_a = np.array([a[i_idx] for i_idx, _ in path], dtype=float)
    aligned_b = np.array([b[j_idx] for _, j_idx in path], dtype=float)

    score = float(np.mean(np.abs(aligned_a - aligned_b)))
    return aligned_a, aligned_b, score


def compare_sequences(
    candidate_df: pd.DataFrame,
    reference_df: pd.DataFrame,
    landmark_id: int = 24,
    axis: str = "y",
) -> ComparisonResult:
    if axis not in {"x", "y", "z"}:
        raise ValueError("axis deve ser um entre x, y ou z.")

    cand = candidate_df[candidate_df["landmark"] == landmark_id].sort_values("frame")
    ref = reference_df[reference_df["landmark"] == landmark_id].sort_values("frame")

    if cand.empty or ref.empty:
        raise ValueError(
            f"Landmark {landmark_id} não encontrado em uma das sequências para comparação."
        )

    aligned_c, aligned_r, score = _dtw_alignment(
        cand[axis].to_numpy(dtype=float),
        ref[axis].to_numpy(dtype=float),
    )
    return ComparisonResult(score=score, aligned_candidate=aligned_c, aligned_reference=aligned_r)
