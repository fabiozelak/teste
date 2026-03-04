from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd

from calibration import StereoCalibrationResult


@dataclass
class PoseSequence:
    dataframe: pd.DataFrame
    fps: float
    total_frames: int


def _extract_2d_landmarks(
    video_path: Path, min_visibility: float = 0.5
) -> tuple[list[dict[int, tuple[float, float]]], float]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Não foi possível abrir o vídeo: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 1e-6:
        fps = 30.0

    mp_pose = mp.solutions.pose
    frames: list[dict[int, tuple[float, float]]] = []

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=2,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6,
    ) as pose:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb)
            h, w, _ = frame.shape
            landmarks: dict[int, tuple[float, float]] = {}

            if result.pose_landmarks:
                for idx, lm in enumerate(result.pose_landmarks.landmark):
                    if lm.visibility < min_visibility:
                        continue
                    landmarks[idx] = (lm.x * w, lm.y * h)

            frames.append(landmarks)

    cap.release()
    return frames, float(fps)


def _undistort_points(
    point_xy: tuple[float, float],
    camera_matrix: np.ndarray,
    dist_coeffs: np.ndarray,
) -> np.ndarray:
    pts = np.array([[point_xy]], dtype=np.float32)
    und = cv2.undistortPoints(pts, camera_matrix, dist_coeffs)
    return und.reshape(2, 1)


def _triangulate(
    left_points: dict[int, tuple[float, float]],
    right_points: dict[int, tuple[float, float]],
    calib: StereoCalibrationResult,
) -> dict[int, np.ndarray]:
    # Como os pontos são normalizados via undistortPoints, usamos projeções sem intrínseca.
    proj_l = np.hstack((np.eye(3), np.zeros((3, 1))))
    proj_r = np.hstack((calib.rotation, calib.translation))

    points_3d: dict[int, np.ndarray] = {}
    common_ids = set(left_points.keys()).intersection(right_points.keys())

    for idx in common_ids:
        p_l = _undistort_points(left_points[idx], calib.camera_matrix_left, calib.dist_coeffs_left)
        p_r = _undistort_points(right_points[idx], calib.camera_matrix_right, calib.dist_coeffs_right)
        x_h = cv2.triangulatePoints(proj_l, proj_r, p_l, p_r)
        if abs(float(x_h[3])) < 1e-9:
            continue
        xyz = (x_h[:3] / x_h[3]).flatten()
        if np.any(np.isnan(xyz)) or np.any(np.isinf(xyz)):
            continue
        points_3d[idx] = xyz

    return points_3d


def analyze_stereo_jump(
    left_video: Path,
    right_video: Path,
    calib: StereoCalibrationResult,
    min_visibility: float = 0.5,
) -> PoseSequence:
    left_frames, fps_l = _extract_2d_landmarks(left_video, min_visibility=min_visibility)
    right_frames, fps_r = _extract_2d_landmarks(right_video, min_visibility=min_visibility)
    total_frames = min(len(left_frames), len(right_frames))
    if total_frames == 0:
        raise ValueError("Nenhum frame foi extraído dos vídeos.")

    fps = min(fps_l, fps_r)
    rows: list[dict[str, float | int]] = []

    for frame_idx in range(total_frames):
        points_3d = _triangulate(left_frames[frame_idx], right_frames[frame_idx], calib)
        for lm_id, xyz in points_3d.items():
            rows.append(
                {
                    "frame": frame_idx,
                    "time_s": frame_idx / fps,
                    "landmark": lm_id,
                    "x": float(xyz[0]),
                    "y": float(xyz[1]),
                    "z": float(xyz[2]),
                }
            )

    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError("Não foi possível extrair pose 3D consistente dos vídeos.")

    return PoseSequence(dataframe=df, fps=fps, total_frames=total_frames)
