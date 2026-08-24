#!/usr/bin/env python3
"""Generate perturbation manifest for CalibNeed v1.8.

Creates out/perturb/manifest.csv with per-scene perturbation parameters.
"""

from __future__ import annotations

import csv
import json
import os
import random
from pathlib import Path

from nuscenes.nuscenes import NuScenes

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "perturb"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NUSCENES_ROOT = Path(
    os.environ.get("CALIBNEED_NUSCENES_ROOT", "data/nuscenes")
).expanduser()
RANDOM_SEED = 42

# Perturbation level definitions (per protocol §3.4)
LEVELS = {
    "nominal": {"rot_deg": (0.0, 0.05), "trans_cm": (0.0, 1.0)},
    "mild":    {"rot_deg": (0.05, 0.2), "trans_cm": (1.0, 5.0)},
    "medium":  {"rot_deg": (0.2, 0.5),  "trans_cm": (5.0, 10.0)},
    "severe":  {"rot_deg": (0.5, 1.0),  "trans_cm": (10.0, 20.0)},
}

# Composition rule (per protocol §3.4.3)
COMPOSITION_RULE = "Tref * delta (right-multiply, column-vector convention)"
REGIME = "static-offset"
CAMERA = "CAM_FRONT"


def sample_delta(rng: random.Random, level: str) -> dict:
    """Sample 6-DOF perturbation for one scene."""
    spec = LEVELS[level]
    rot_lo, rot_hi = spec["rot_deg"]
    trans_lo, trans_hi = spec["trans_cm"]

    # The protocol bounds component magnitudes, not directions. Sampling a
    # fresh sign prevents every synthetic offset from sharing the same octant.
    def signed(lo: float, hi: float) -> float:
        magnitude = rng.uniform(lo, hi)
        return magnitude if rng.random() < 0.5 else -magnitude

    return {
        "roll_deg": round(signed(rot_lo, rot_hi), 6),
        "pitch_deg": round(signed(rot_lo, rot_hi), 6),
        "yaw_deg": round(signed(rot_lo, rot_hi), 6),
        "tx_cm": round(signed(trans_lo, trans_hi), 6),
        "ty_cm": round(signed(trans_lo, trans_hi), 6),
        "tz_cm": round(signed(trans_lo, trans_hi), 6),
    }


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    nusc = NuScenes(
        version="v1.0-trainval", dataroot=str(NUSCENES_ROOT), verbose=False
    )

    # Collect scenes and samples
    scenes = []
    for scene in nusc.scene:
        samples = []
        token = scene["first_sample_token"]
        while token:
            sample = nusc.get("sample", token)
            samples.append(sample["token"])
            token = sample["next"]
        scenes.append({
            "scene_id": scene["token"],
            "scene_name": scene["name"],
            "n_samples": len(samples),
            "samples": samples,
        })

    # Sort scenes deterministically
    scenes.sort(key=lambda s: s["scene_id"])

    # Assign splits: tr ~60%, dev ~20%, te ~20% (scene-disjoint)
    n = len(scenes)
    tr_end = int(n * 0.6)
    dev_end = int(n * 0.8)
    for i, scene in enumerate(scenes):
        if i < tr_end:
            scene["split"] = "tr"
        elif i < dev_end:
            scene["split"] = "dev"
        else:
            scene["split"] = "te"

    # Assign perturbation levels: equal proportion per split
    for split in ["tr", "dev", "te"]:
        split_scenes = [s for s in scenes if s["split"] == split]
        levels_cycle = list(LEVELS.keys())
        rng.shuffle(levels_cycle)
        for j, scene in enumerate(split_scenes):
            scene["level"] = levels_cycle[j % len(levels_cycle)]

    # Generate perturbations (per-scene, per-protocol: same δ for all samples in scene)
    for scene in scenes:
        scene["delta"] = sample_delta(rng, scene["level"])
        scene["seed"] = rng.randint(0, 2**31 - 1)

    # Write manifest
    manifest_path = OUT_DIR / "manifest.csv"
    fieldnames = [
        "scene_id", "scene_name", "split", "regime", "level",
        "camera", "roll_deg", "pitch_deg", "yaw_deg",
        "tx_cm", "ty_cm", "tz_cm",
        "seed", "composition_rule", "n_samples",
    ]
    with manifest_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for scene in scenes:
            row = {
                "scene_id": scene["scene_id"],
                "scene_name": scene["scene_name"],
                "split": scene["split"],
                "regime": REGIME,
                "level": scene["level"],
                "camera": CAMERA,
                **scene["delta"],
                "seed": scene["seed"],
                "composition_rule": COMPOSITION_RULE,
                "n_samples": scene["n_samples"],
            }
            writer.writerow(row)

    # Summary statistics
    total_samples = sum(s["n_samples"] for s in scenes)
    split_counts: dict[str, int] = {}
    level_counts: dict[str, int] = {}
    level_sample_counts: dict[str, int] = {}
    for s in scenes:
        split_counts[s["split"]] = split_counts.get(s["split"], 0) + 1
        level_counts[s["level"]] = level_counts.get(s["level"], 0) + 1
        level_sample_counts[s["level"]] = level_sample_counts.get(s["level"], 0) + s["n_samples"]

    report = {
        "schema_version": "calibneed.perturb.v1",
        "total_scenes": n,
        "total_samples": total_samples,
        "composition_rule": COMPOSITION_RULE,
        "regime": REGIME,
        "camera": CAMERA,
        "split_scene_counts": split_counts,
        "level_scene_counts": level_counts,
        "level_sample_counts": level_sample_counts,
        "random_seed": RANDOM_SEED,
    }
    (OUT_DIR / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    (OUT_DIR / "audit.md").write_text(
        "# Perturb Audit\n\n"
        f"- total scenes: {n}\n"
        f"- total samples: {total_samples}\n"
        f"- split distribution (scenes): {split_counts}\n"
        f"- level distribution (scenes): {level_counts}\n"
        f"- level distribution (samples): {level_sample_counts}\n"
        f"- composition rule: {COMPOSITION_RULE}\n"
        f"- regime: {REGIME}\n"
        f"- camera: {CAMERA}\n"
        "- perturbation parameters stored in out/perturb/manifest.csv\n",
        encoding="utf-8",
    )

    print(f"Done. {n} scenes, {total_samples} samples → out/perturb/manifest.csv")


if __name__ == "__main__":
    main()
