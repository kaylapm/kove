"""Lightweight on-device multi-face detection & pose estimation via OpenCV YuNet."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Sequence

import cv2
import numpy as np

from kove_guard.config import AppConfig

POSE_LANDMARK_INDICES = (1, 152, 33, 263, 61, 291)

MODEL_POINTS_3D = np.array(
    [
        (0.0, 0.0, 0.0),         # Nose tip
        (0.0, 63.6, 12.5),       # Chin
        (-43.3, -32.7, 26.0),    # Image-left eye outer corner
        (43.3, -32.7, 26.0),     # Image-right eye outer corner
        (-28.9, 28.9, 24.1),     # Image-left mouth corner
        (28.9, 28.9, 24.1),      # Image-right mouth corner
    ],
    dtype=np.float64,
)


@dataclass(frozen=True)
class RawDetection:
    """Normalized bounding box and keypoints for a detected face."""

    bbox: tuple[float, float, float, float]  # (x_min, y_min, x_max, y_max) normalized 0..1
    score: float
    keypoints: tuple[tuple[float, float], ...] = ()


@dataclass
class FaceObservation:
    """Normalized geometry and head-pose estimate for a single detected face."""

    bbox: tuple[float, float, float, float]  # (x_min, y_min, x_max, y_max) normalized 0..1
    area: float
    center_x: float
    center_y: float
    yaw_deg: float
    pitch_deg: float
    iris_gaze_offset: float | None
    is_looking_at_screen: bool
    is_primary: bool = False


@dataclass(frozen=True)
class FrameAnalysis:
    """Aggregated multi-face classification for one frame."""

    faces: list[FaceObservation]
    primary_index: int | None
    secondary_looking: bool
    threat_side: str | None


def resolve_yunet_model_path() -> Path:
    """Locate bundled YuNet ONNX file in both dev checkout and PyInstaller frozen builds."""
    rel = Path("assets") / "models" / "face_detection_yunet_2023mar.onnx"
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / rel
        if candidate.exists():
            return candidate
    local = Path(__file__).resolve().parent.parent / rel
    if local.exists():
        return local
    raise FileNotFoundError(f"Model YuNet ONNX tidak ditemukan di {local}")


def compute_iou(
    box_a: tuple[float, float, float, float],
    box_b: tuple[float, float, float, float],
) -> float:
    """Compute Intersection-over-Union between two (x_min, y_min, x_max, y_max) boxes."""
    ix1 = max(box_a[0], box_b[0])
    iy1 = max(box_a[1], box_b[1])
    ix2 = min(box_a[2], box_b[2])
    iy2 = min(box_a[3], box_b[3])
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, (box_a[2] - box_a[0]) * (box_a[3] - box_a[1]))
    area_b = max(0.0, (box_b[2] - box_b[0]) * (box_b[3] - box_b[1]))
    union = area_a + area_b - inter
    return inter / union if union > 0.0 else 0.0


def merge_detections_nms(
    detections: Sequence[RawDetection],
    iou_threshold: float = 0.35,
    max_num_faces: int = 5,
) -> list[RawDetection]:
    """Deduplicate overlapping detections via greedy NMS."""
    ordered = sorted(detections, key=lambda d: d.score, reverse=True)
    kept: list[RawDetection] = []
    for det in ordered:
        if any(compute_iou(det.bbox, existing.bbox) > iou_threshold for existing in kept):
            continue
        kept.append(det)
        if len(kept) >= max_num_faces:
            break
    return kept


def estimate_yaw_from_keypoints(keypoints: Sequence[tuple[float, float]]) -> float:
    """Estimate approximate horizontal yaw from eye and nose keypoints."""
    if len(keypoints) < 3:
        return 0.0
    right_eye = keypoints[0]
    left_eye = keypoints[1]
    nose = keypoints[2]
    eye_mid_x = 0.5 * (right_eye[0] + left_eye[0])
    eye_dist = max(1e-4, abs(left_eye[0] - right_eye[0]))
    return float(np.clip(((nose[0] - eye_mid_x) / eye_dist) * 65.0, -75.0, 75.0))


def estimate_pose_from_5pt(keypoints_px: Sequence[tuple[float, float]]) -> tuple[float, float]:
    """Estimate (yaw_deg, pitch_deg) from YuNet 5-point facial landmarks in pixels.

    Positive pitch_deg indicates looking downward (chin/nose dipping toward mouth).
    """
    if len(keypoints_px) < 5:
        return 0.0, 0.0
    rx, ry = keypoints_px[0]
    lx, ly = keypoints_px[1]
    nx, ny = keypoints_px[2]
    rmx, rmy = keypoints_px[3]
    lmx, lmy = keypoints_px[4]

    eye_mid_x = 0.5 * (rx + lx)
    eye_mid_y = 0.5 * (ry + ly)
    mouth_mid_x = 0.5 * (rmx + lmx)
    mouth_mid_y = 0.5 * (rmy + lmy)

    eye_dist = max(1.0, abs(lx - rx))
    face_mid_x = 0.65 * eye_mid_x + 0.35 * mouth_mid_x
    yaw_deg = float(np.clip(((nx - face_mid_x) / eye_dist) * 70.0, -75.0, 75.0))

    vert_span = max(1.0, mouth_mid_y - eye_mid_y)
    nose_ratio = (ny - eye_mid_y) / vert_span
    pitch_deg = float(np.clip((nose_ratio - 0.52) * 95.0, -60.0, 60.0))
    return yaw_deg, pitch_deg


def estimate_head_pose(
    image_points_2d: np.ndarray,
    frame_width: int,
    frame_height: int,
) -> tuple[float, float]:
    """Estimate head yaw and pitch (in degrees) from 6 canonical 2D landmarks via PnP."""
    pts = np.asarray(image_points_2d, dtype=np.float64).reshape(-1, 2)
    if pts.shape != (6, 2) or frame_width <= 0 or frame_height <= 0:
        return 0.0, 0.0

    focal_length = float(max(frame_width, frame_height))
    camera_matrix = np.array(
        [
            [focal_length, 0.0, frame_width / 2.0],
            [0.0, focal_length, frame_height / 2.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1), dtype=np.float64)

    success, rvec, _tvec = cv2.solvePnP(
        MODEL_POINTS_3D,
        pts,
        camera_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not success:
        return 0.0, 0.0

    rmat, _ = cv2.Rodrigues(rvec)
    forward = rmat @ np.array([0.0, 0.0, -1.0], dtype=np.float64)
    depth = max(1e-6, float(-forward[2]))
    yaw_deg = float(np.degrees(np.arctan2(forward[0], depth)))
    pitch_deg = float(np.degrees(np.arctan2(forward[1], depth)))
    return yaw_deg, pitch_deg


def classify_faces(faces: list[FaceObservation]) -> FrameAnalysis:
    """Mark the primary owner face and determine whether any secondary face is looking."""
    if not faces:
        return FrameAnalysis(faces=[], primary_index=None, secondary_looking=False, threat_side=None)

    def _owner_score(face: FaceObservation) -> float:
        return face.area * (1.0 - 0.5 * abs(face.center_x - 0.5))

    primary_index = max(range(len(faces)), key=lambda idx: _owner_score(faces[idx]))
    for idx, face in enumerate(faces):
        face.is_primary = idx == primary_index

    looking_secondaries = [
        face for idx, face in enumerate(faces) if idx != primary_index and face.is_looking_at_screen
    ]
    if not looking_secondaries:
        return FrameAnalysis(
            faces=faces,
            primary_index=primary_index,
            secondary_looking=False,
            threat_side=None,
        )

    main_peeker = max(looking_secondaries, key=lambda f: f.area)
    if main_peeker.center_x < 0.45:
        threat_side = "left"
    elif main_peeker.center_x > 0.55:
        threat_side = "right"
    else:
        threat_side = "center"

    return FrameAnalysis(
        faces=faces,
        primary_index=primary_index,
        secondary_looking=True,
        threat_side=threat_side,
    )


class FaceGazeDetector:
    """Ultra-lightweight multi-face + head-pose detector using OpenCV YuNet ONNX."""

    def __init__(self, cfg: AppConfig) -> None:
        self._cfg = cfg.normalized()
        self._input_size = (640, 480)
        model_path = resolve_yunet_model_path()
        self._yn = cv2.FaceDetectorYN.create(
            str(model_path),
            "",
            self._input_size,
            score_threshold=self._cfg.min_detection_confidence,
            nms_threshold=0.3,
            top_k=20,
        )

    def update_config(self, cfg: AppConfig) -> None:
        """Update thresholds in-place without recreating the ONNX detector."""
        normalized = cfg.normalized()
        if self._yn is not None and normalized.min_detection_confidence != self._cfg.min_detection_confidence:
            self._yn.setScoreThreshold(normalized.min_detection_confidence)
        self._cfg = normalized

    def analyze_bgr(
        self,
        frame_bgr: np.ndarray,
        run_mesh_for_single_face: bool = False,
    ) -> FrameAnalysis:
        """Detect faces and estimate 5-point head pose directly from BGR frame in RAM."""
        _ = run_mesh_for_single_face  # YuNet provides 5-pt pose in a single pass (~5ms).
        if self._yn is None or frame_bgr is None or frame_bgr.size == 0:
            return FrameAnalysis(faces=[], primary_index=None, secondary_looking=False, threat_side=None)

        height, width = frame_bgr.shape[:2]
        if width <= 0 or height <= 0:
            return FrameAnalysis(faces=[], primary_index=None, secondary_looking=False, threat_side=None)

        if width > 360:
            det_w = 320
            det_h = max(1, int(round(height * det_w / width)))
            det_frame = cv2.resize(frame_bgr, (det_w, det_h), interpolation=cv2.INTER_AREA)
        else:
            det_w, det_h = width, height
            det_frame = frame_bgr

        if (det_w, det_h) != self._input_size:
            self._input_size = (det_w, det_h)
            self._yn.setInputSize(self._input_size)

        _ok, raw_faces = self._yn.detect(det_frame)
        if raw_faces is None or len(raw_faces) == 0:
            return FrameAnalysis(faces=[], primary_index=None, secondary_looking=False, threat_side=None)

        # Sort by detection confidence descending and cap at max_num_faces.
        ordered = sorted(raw_faces, key=lambda row: float(row[14]), reverse=True)[: self._cfg.max_num_faces]

        observations: list[FaceObservation] = []
        for row in ordered:
            bx, by, bw, bh = float(row[0]), float(row[1]), float(row[2]), float(row[3])
            x_min = max(0.0, min(1.0, bx / det_w))
            y_min = max(0.0, min(1.0, by / det_h))
            x_max = max(0.0, min(1.0, (bx + bw) / det_w))
            y_max = max(0.0, min(1.0, (by + bh) / det_h))
            if x_max <= x_min or y_max <= y_min:
                continue

            keypoints_px = (
                (float(row[4]), float(row[5])),
                (float(row[6]), float(row[7])),
                (float(row[8]), float(row[9])),
                (float(row[10]), float(row[11])),
                (float(row[12]), float(row[13])),
            )
            yaw_deg, pitch_deg = estimate_pose_from_5pt(keypoints_px)

            if self._cfg.strict_mode:
                is_looking = True
            else:
                is_looking = (
                    abs(yaw_deg) <= self._cfg.max_yaw_deg
                    and abs(pitch_deg) <= self._cfg.max_pitch_deg
                )

            area = max(0.0, (x_max - x_min) * (y_max - y_min))
            observations.append(
                FaceObservation(
                    bbox=(x_min, y_min, x_max, y_max),
                    area=area,
                    center_x=0.5 * (x_min + x_max),
                    center_y=0.5 * (y_min + y_max),
                    yaw_deg=yaw_deg,
                    pitch_deg=pitch_deg,
                    iris_gaze_offset=None,
                    is_looking_at_screen=is_looking,
                )
            )

        return classify_faces(observations)

    def close(self) -> None:
        """Release detector reference cleanly."""
        self._yn = None
