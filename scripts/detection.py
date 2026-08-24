"""Sample-identity helpers for detector inference outputs."""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

import numpy as np

FORBIDDEN_ONLINE_KEYS = {
    "ann_infos", "annotations", "gt_boxes", "gt_boxes_token", "gt_boxes_velocity",
    "gt_names", "num_lidar_pts", "num_radar_pts", "valid_flag",
}


def strip_labels(info: dict[str, Any]) -> dict[str, Any]:
    """Copy an info row without annotation fields unavailable during deployment."""
    clean = copy.deepcopy(info)
    for key in list(clean):
        if key in FORBIDDEN_ONLINE_KEYS or key.startswith("gt_"):
            clean.pop(key)
    return clean


def forbidden_label_keys(info: dict[str, Any]) -> list[str]:
    """Return residual top-level annotation keys in an online info row."""
    return sorted(key for key in info if key in FORBIDDEN_ONLINE_KEYS or key.startswith("gt_"))


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return list(value)
    return [value]


def batch_tokens(batch: dict[str, Any]) -> list[str]:
    """Read stable sample identities from an OpenPCDet batch."""
    if "frame_id" in batch:
        return [str(value) for value in _as_list(batch["frame_id"])]
    if "metadata" in batch:
        metadata = _as_list(batch["metadata"])
        tokens = [row.get("token") if isinstance(row, dict) else None for row in metadata]
        if all(tokens):
            return [str(token) for token in tokens]
    raise KeyError("detector batch has no frame_id or metadata token")


def pair_predictions(tokens: list[str], predictions: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """Pair one prediction with each batch token and reject silent reordering loss."""
    if len(tokens) != len(predictions):
        raise ValueError(f"batch identity mismatch: {len(tokens)} tokens, {len(predictions)} predictions")
    if len(set(tokens)) != len(tokens):
        raise ValueError("detector batch contains duplicate sample tokens")
    return list(zip(tokens, predictions))
