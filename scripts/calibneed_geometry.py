#!/usr/bin/env python3
"""Geometry helpers for the CalibNeed v1.8 current-T protocol.

All protocol composition is expressed with column-vector homogeneous matrices.
The canonical reference transform is camera -> LiDAR:

    T0_cam2lidar = Tref_cam2lidar @ delta_camera

Adapters at the edge convert this canonical form to backend-specific formats.
"""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any

import numpy as np


def as_hmat(value: Any) -> np.ndarray:
    mat = np.asarray(value, dtype=np.float64)
    if mat.shape != (4, 4):
        raise ValueError(f"expected 4x4 matrix, got {mat.shape}")
    return mat


def sensor2lidar_to_cam2lidar(rotation: Any, translation: Any) -> np.ndarray:
    """Build a column-vector camera->LiDAR matrix from OpenPCDet info fields."""
    rot = np.asarray(rotation, dtype=np.float64)
    trans = np.asarray(translation, dtype=np.float64).reshape(3)
    if rot.shape != (3, 3):
        raise ValueError(f"expected 3x3 rotation, got {rot.shape}")
    mat = np.eye(4, dtype=np.float64)
    mat[:3, :3] = rot
    mat[:3, 3] = trans
    return mat


def cam2lidar_to_sensor2lidar(cam2lidar: Any) -> tuple[np.ndarray, np.ndarray]:
    """Return OpenPCDet sensor2lidar fields from a column-vector camera->LiDAR matrix."""
    mat = as_hmat(cam2lidar)
    return mat[:3, :3].copy(), mat[:3, 3].copy()


def cam2lidar_to_lidar2cam(cam2lidar: Any) -> np.ndarray:
    return np.linalg.inv(as_hmat(cam2lidar))


def lidar2cam_to_cam2lidar(lidar2cam: Any) -> np.ndarray:
    return np.linalg.inv(as_hmat(lidar2cam))


def delta_camera_matrix(delta_deg: tuple[float, float, float], delta_cm: tuple[float, float, float]) -> np.ndarray:
    """Build camera-frame perturbation δ from roll/pitch/yaw degrees and cm translation."""
    rx, ry, rz = [np.deg2rad(float(d)) for d in delta_deg]
    tx, ty, tz = [float(d) / 100.0 for d in delta_cm]

    cx, sx = np.cos(rx), np.sin(rx)
    cy, sy = np.cos(ry), np.sin(ry)
    cz, sz = np.cos(rz), np.sin(rz)

    rx_mat = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    ry_mat = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rz_mat = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)

    delta = np.eye(4, dtype=np.float64)
    delta[:3, :3] = rz_mat @ ry_mat @ rx_mat
    delta[:3, 3] = [tx, ty, tz]
    return delta


def build_t0_cam2lidar(
    tref_cam2lidar: Any,
    delta_deg: tuple[float, float, float],
    delta_cm: tuple[float, float, float],
) -> np.ndarray:
    """Apply the v1.8 right-multiplied camera-frame perturbation."""
    return as_hmat(tref_cam2lidar) @ delta_camera_matrix(delta_deg, delta_cm)


def patch_cam_front_with_t0(
    info: dict[str, Any],
    delta_deg: tuple[float, float, float],
    delta_cm: tuple[float, float, float],
) -> dict[str, Any]:
    """Patch CAM_FRONT in an OpenPCDet info dict with protocol-correct T0."""
    patched = copy.deepcopy(info)
    cam = patched["cams"]["CAM_FRONT"]
    tref_cam2lidar = sensor2lidar_to_cam2lidar(
        cam["sensor2lidar_rotation"],
        cam["sensor2lidar_translation"],
    )
    t0_cam2lidar = build_t0_cam2lidar(tref_cam2lidar, delta_deg, delta_cm)
    rotation, translation = cam2lidar_to_sensor2lidar(t0_cam2lidar)
    cam["sensor2lidar_rotation"] = rotation.astype(np.float64)
    cam["sensor2lidar_translation"] = translation.astype(np.float64)
    return patched


def patch_cam_front_from_lidar2cam(info: dict[str, Any], lidar2cam: Any) -> dict[str, Any]:
    """Patch CAM_FRONT from a backend-produced LiDAR->camera transform."""
    patched = copy.deepcopy(info)
    cam2lidar = lidar2cam_to_cam2lidar(lidar2cam)
    rotation, translation = cam2lidar_to_sensor2lidar(cam2lidar)
    cam = patched["cams"]["CAM_FRONT"]
    cam["sensor2lidar_rotation"] = rotation.astype(np.float64)
    cam["sensor2lidar_translation"] = translation.astype(np.float64)
    return patched


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
