"""Unit tests for head pose geometry, multi-face classification, and detector runtime."""

import cv2
import numpy as np
import pytest

from kove_guard.config import AppConfig
from kove_guard.detector import (
    MODEL_POINTS_3D,
    FaceGazeDetector,
    FaceObservation,
    RawDetection,
    classify_faces,
    estimate_head_pose,
    estimate_pose_from_5pt,
    estimate_yaw_from_keypoints,
    merge_detections_nms,
)


def _project_synthetic_pose(yaw_deg: float, pitch_deg: float, width: int = 640, height: int = 480) -> np.ndarray:
    """Project canonical 3D facial points rotated by yaw & pitch into 2D image coordinates."""
    yaw = np.radians(yaw_deg)
    pitch = np.radians(pitch_deg)
    # Build rotation matrix matching estimate_head_pose forward normal:
    # forward = rmat @ [0, 0, -1]
    ry = np.array(
        [
            [np.cos(yaw), 0.0, -np.sin(yaw)],
            [0.0, 1.0, 0.0],
            [np.sin(yaw), 0.0, np.cos(yaw)],
        ],
        dtype=np.float64,
    )
    rx = np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, np.cos(pitch), -np.sin(pitch)],
            [0.0, np.sin(pitch), np.cos(pitch)],
        ],
        dtype=np.float64,
    )
    rmat = ry @ rx
    rvec, _ = cv2.Rodrigues(rmat)
    tvec = np.array([[0.0], [0.0], [600.0]], dtype=np.float64)
    focal = float(max(width, height))
    camera_matrix = np.array(
        [[focal, 0.0, width / 2.0], [0.0, focal, height / 2.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    pts_2d, _ = cv2.projectPoints(MODEL_POINTS_3D, rvec, tvec, camera_matrix, np.zeros((4, 1)))
    return pts_2d.reshape(-1, 2)


@pytest.mark.parametrize(
    "expected_yaw,expected_pitch",
    [
        (0.0, 0.0),
        (35.0, 0.0),
        (-40.0, 0.0),
        (0.0, 28.0),
    ],
)
def test_estimate_head_pose_recovers_synthetic_angles(expected_yaw: float, expected_pitch: float) -> None:
    pts_2d = _project_synthetic_pose(expected_yaw, expected_pitch)
    yaw_deg, pitch_deg = estimate_head_pose(pts_2d, 640, 480)
    assert abs(yaw_deg - expected_yaw) <= 4.0
    assert abs(pitch_deg - expected_pitch) <= 4.0


def test_classify_faces_selects_primary_and_flags_peeker() -> None:
    owner = FaceObservation(
        bbox=(0.30, 0.25, 0.70, 0.85),
        area=0.24,
        center_x=0.50,
        center_y=0.55,
        yaw_deg=2.0,
        pitch_deg=1.0,
        iris_gaze_offset=0.05,
        is_looking_at_screen=True,
    )
    peeker_left = FaceObservation(
        bbox=(0.05, 0.20, 0.22, 0.50),
        area=0.051,
        center_x=0.135,
        center_y=0.35,
        yaw_deg=12.0,
        pitch_deg=4.0,
        iris_gaze_offset=0.08,
        is_looking_at_screen=True,
    )
    analysis = classify_faces([peeker_left, owner])
    assert analysis.primary_index == 1
    assert owner.is_primary is True
    assert peeker_left.is_primary is False
    assert analysis.secondary_looking is True
    assert analysis.threat_side == "left"


def test_classify_faces_ignores_secondary_looking_away() -> None:
    owner = FaceObservation(
        bbox=(0.32, 0.25, 0.68, 0.80),
        area=0.198,
        center_x=0.50,
        center_y=0.525,
        yaw_deg=0.0,
        pitch_deg=0.0,
        iris_gaze_offset=0.04,
        is_looking_at_screen=True,
    )
    passerby = FaceObservation(
        bbox=(0.75, 0.25, 0.92, 0.55),
        area=0.051,
        center_x=0.835,
        center_y=0.40,
        yaw_deg=52.0,
        pitch_deg=5.0,
        iris_gaze_offset=None,
        is_looking_at_screen=False,
    )
    analysis = classify_faces([owner, passerby])
    assert analysis.primary_index == 0
    assert analysis.secondary_looking is False
    assert analysis.threat_side is None


def test_face_gaze_detector_runs_on_blank_bgr_frame() -> None:
    detector = FaceGazeDetector(AppConfig())
    try:
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        for run_mesh_single in (False, True):
            analysis = detector.analyze_bgr(blank, run_mesh_for_single_face=run_mesh_single)
            assert analysis.faces == []
            assert analysis.secondary_looking is False
    finally:
        detector.close()


def test_merge_detections_nms_deduplicates_overlap_and_keeps_far_face() -> None:
    near_short = RawDetection(bbox=(0.35, 0.25, 0.65, 0.70), score=0.95)
    near_full = RawDetection(bbox=(0.36, 0.26, 0.64, 0.69), score=0.91)
    far_full = RawDetection(bbox=(0.15, 0.48, 0.23, 0.62), score=0.62)

    merged = merge_detections_nms([near_full, far_full, near_short], iou_threshold=0.35, max_num_faces=5)
    assert len(merged) == 2
    assert merged[0] == near_short
    assert merged[1] == far_full


def test_estimate_yaw_from_keypoints_center_and_turned() -> None:
    centered = ((0.40, 0.40), (0.60, 0.40), (0.50, 0.50))
    turned = ((0.40, 0.40), (0.60, 0.40), (0.62, 0.50))

    assert abs(estimate_yaw_from_keypoints(centered)) < 1e-6
    assert abs(estimate_yaw_from_keypoints(turned)) > 35.0


def test_estimate_pose_from_5pt_upright_turned_and_slouching() -> None:
    upright = (
        (200.0, 200.0),
        (260.0, 200.0),
        (230.0, 226.0),
        (210.0, 250.0),
        (250.0, 250.0),
    )
    turned = (
        (200.0, 200.0),
        (260.0, 200.0),
        (268.0, 226.0),
        (210.0, 250.0),
        (250.0, 250.0),
    )
    looking_down = (
        (200.0, 200.0),
        (260.0, 200.0),
        (230.0, 240.0),
        (210.0, 250.0),
        (250.0, 250.0),
    )

    yaw_up, pitch_up = estimate_pose_from_5pt(upright)
    assert abs(yaw_up) < 2.0
    assert abs(pitch_up) < 4.0

    yaw_turn, _ = estimate_pose_from_5pt(turned)
    assert yaw_turn > 35.0

    _, pitch_down = estimate_pose_from_5pt(looking_down)
    assert pitch_down > 20.0
