"""SE(3) operations using column-vector homogeneous transforms."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def _transform(value: np.ndarray) -> np.ndarray:
    matrix = np.asarray(value, dtype=np.float64)
    if matrix.shape != (4, 4):
        raise ValueError(f"expected a 4x4 transform, got {matrix.shape}")
    if not np.allclose(matrix[3], [0.0, 0.0, 0.0, 1.0]):
        raise ValueError("invalid homogeneous-transform bottom row")
    rotation = matrix[:3, :3]
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-7):
        raise ValueError("rotation block is not orthonormal")
    if not np.isclose(np.linalg.det(rotation), 1.0, atol=1e-7):
        raise ValueError("rotation block must have determinant +1")
    return matrix


def camera_perturbation(
    rotation_deg: Sequence[float], translation_m: Sequence[float]
) -> np.ndarray:
    """Create a camera-frame roll-pitch-yaw perturbation."""
    if len(rotation_deg) != 3 or len(translation_m) != 3:
        raise ValueError("rotation and translation must each contain three values")
    roll, pitch, yaw = np.deg2rad(np.asarray(rotation_deg, dtype=np.float64))
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cy, sy = np.cos(yaw), np.sin(yaw)
    rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    delta = np.eye(4, dtype=np.float64)
    delta[:3, :3] = rz @ ry @ rx
    delta[:3, 3] = np.asarray(translation_m, dtype=np.float64)
    return delta


def apply_camera_perturbation(
    reference_camera_to_lidar: np.ndarray,
    rotation_deg: Sequence[float],
    translation_m: Sequence[float],
) -> np.ndarray:
    """Right-multiply a perturbation expressed in the camera frame."""
    reference = _transform(reference_camera_to_lidar)
    return reference @ camera_perturbation(rotation_deg, translation_m)
