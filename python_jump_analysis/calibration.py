from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np


@dataclass
class StereoCalibrationResult:
    camera_matrix_left: np.ndarray
    dist_coeffs_left: np.ndarray
    camera_matrix_right: np.ndarray
    dist_coeffs_right: np.ndarray
    rotation: np.ndarray
    translation: np.ndarray
    essential: np.ndarray
    fundamental: np.ndarray


def _list_image_files(folder: Path) -> list[Path]:
    valid_suffixes = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
    return sorted(
        path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in valid_suffixes
    )


def _collect_points(
    left_images: Iterable[Path],
    right_images: Iterable[Path],
    board_size: tuple[int, int],
    square_size: float,
) -> tuple[list[np.ndarray], list[np.ndarray], list[np.ndarray], tuple[int, int], int]:
    if board_size[0] < 3 or board_size[1] < 3:
        raise ValueError("board_size precisa ter pelo menos 3x3 cantos internos.")

    objp = np.zeros((board_size[0] * board_size[1], 3), np.float32)
    objp[:, :2] = np.mgrid[0 : board_size[0], 0 : board_size[1]].T.reshape(-1, 2)
    objp *= square_size

    objpoints: list[np.ndarray] = []
    imgpoints_left: list[np.ndarray] = []
    imgpoints_right: list[np.ndarray] = []
    image_size: tuple[int, int] | None = None

    attempted_pairs = 0
    for left_path, right_path in zip(left_images, right_images):
        attempted_pairs += 1
        left = cv2.imread(str(left_path))
        right = cv2.imread(str(right_path))
        if left is None or right is None:
            continue

        if left.shape[:2] != right.shape[:2]:
            continue

        gray_left = cv2.cvtColor(left, cv2.COLOR_BGR2GRAY)
        gray_right = cv2.cvtColor(right, cv2.COLOR_BGR2GRAY)

        ret_l, corners_l = cv2.findChessboardCorners(gray_left, board_size, None)
        ret_r, corners_r = cv2.findChessboardCorners(gray_right, board_size, None)

        if not (ret_l and ret_r):
            continue

        crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
        corners_l = cv2.cornerSubPix(gray_left, corners_l, (11, 11), (-1, -1), crit)
        corners_r = cv2.cornerSubPix(gray_right, corners_r, (11, 11), (-1, -1), crit)

        objpoints.append(objp)
        imgpoints_left.append(corners_l)
        imgpoints_right.append(corners_r)
        image_size = gray_left.shape[::-1]

    if image_size is None or not objpoints:
        raise ValueError(
            "Nenhum par de imagem com padrão chessboard detectado. "
            f"Pares tentados: {attempted_pairs}."
        )

    return objpoints, imgpoints_left, imgpoints_right, image_size, attempted_pairs


def calibrate_stereo_from_folders(
    left_folder: Path,
    right_folder: Path,
    board_size: tuple[int, int] = (9, 6),
    square_size: float = 0.024,
    min_valid_pairs: int = 8,
) -> StereoCalibrationResult:
    if square_size <= 0:
        raise ValueError("square_size precisa ser maior que zero.")

    left_images = _list_image_files(left_folder)
    right_images = _list_image_files(right_folder)

    if not left_images or not right_images:
        raise ValueError("Pastas de calibração vazias ou sem imagens válidas.")

    objpoints, imgpoints_left, imgpoints_right, image_size, attempted_pairs = _collect_points(
        left_images, right_images, board_size, square_size
    )

    if len(objpoints) < min_valid_pairs:
        raise ValueError(
            f"Calibração insuficiente: {len(objpoints)} pares válidos de {attempted_pairs} tentados. "
            f"Recomendado no mínimo {min_valid_pairs} pares válidos."
        )

    _, mtx_l, dist_l, _, _ = cv2.calibrateCamera(
        objpoints, imgpoints_left, image_size, None, None
    )
    _, mtx_r, dist_r, _, _ = cv2.calibrateCamera(
        objpoints, imgpoints_right, image_size, None, None
    )

    flags = cv2.CALIB_FIX_INTRINSIC
    crit = (cv2.TERM_CRITERIA_MAX_ITER + cv2.TERM_CRITERIA_EPS, 100, 1e-5)

    _, _, _, _, _, rotation, translation, essential, fundamental = cv2.stereoCalibrate(
        objpoints,
        imgpoints_left,
        imgpoints_right,
        mtx_l,
        dist_l,
        mtx_r,
        dist_r,
        image_size,
        criteria=crit,
        flags=flags,
    )

    return StereoCalibrationResult(
        camera_matrix_left=mtx_l,
        dist_coeffs_left=dist_l,
        camera_matrix_right=mtx_r,
        dist_coeffs_right=dist_r,
        rotation=rotation,
        translation=translation,
        essential=essential,
        fundamental=fundamental,
    )
