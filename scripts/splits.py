"""Deterministic scene-level partitions shared by every experiment stage."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable


SPLIT_SEED = 42
TRAIN_FRACTION = 0.60
DEV_FRACTION = 0.20


def scene_split(scene_id: str, seed: int = SPLIT_SEED) -> str:
    """Assign a scene without reading samples, labels, or experiment outcomes."""
    digest = hashlib.sha256(f"{seed}:{scene_id}".encode()).digest()
    bucket = int.from_bytes(digest[:8], "big") / 2**64
    if bucket < TRAIN_FRACTION:
        return "train"
    if bucket < TRAIN_FRACTION + DEV_FRACTION:
        return "dev"
    return "test"


def partition_scenes(scene_ids: Iterable[str], seed: int = SPLIT_SEED) -> dict[str, set[str]]:
    """Return disjoint scene sets and fail if a requested partition is empty."""
    partitions = {name: set() for name in ("train", "dev", "test")}
    for scene_id in sorted({str(value) for value in scene_ids}):
        partitions[scene_split(scene_id, seed)].add(scene_id)
    empty = [name for name, values in partitions.items() if not values]
    if empty:
        raise ValueError(f"scene set is too small for partitions: {', '.join(empty)}")
    return partitions
