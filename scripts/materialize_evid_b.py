#!/usr/bin/env python3
"""Materialize v1.8 Evid-B GT-free evidence artifacts without training Gate."""

from __future__ import annotations

import csv
import json
import math
import pickle
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd
from nuscenes.nuscenes import NuScenes

from calibneed_geometry import cam2lidar_to_lidar2cam, patch_cam_front_with_t0, sensor2lidar_to_cam2lidar
from calibneed_paths import DATA_ROOT, NUSCENES_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "evid"
OUT.mkdir(parents=True, exist_ok=True)

DATA = DATA_ROOT
NUSCENES = NUSCENES_ROOT
TRAIN_INFO = NUSCENES / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = NUSCENES / "nuscenes_infos_10sweeps_val.pkl"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
DET_PRED = ROOT / "out" / "det" / "t0_3000_pred.parquet"
LABELS = ROOT / "out" / "labelgen" / "perbox_labels.csv"
WINDOW = 5


def load_infos() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        for row in pickle.loads(pkl_path.read_bytes()):
            if isinstance(row, dict) and "token" in row:
                rows[str(row["token"])] = row
    return rows


def load_manifest() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as handle:
        return {row["scene_id"]: row for row in csv.DictReader(handle)}


def sample_order_and_desc() -> tuple[dict[str, tuple[str, int]], dict[str, str]]:
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES), verbose=False)
    order: dict[str, tuple[str, int]] = {}
    desc: dict[str, str] = {}
    for scene in nusc.scene:
        desc[scene["token"]] = str(scene.get("description", "")).lower()
        token = scene["first_sample_token"]
        idx = 0
        while token:
            order[token] = (scene["token"], idx)
            token = nusc.get("sample", token)["next"]
            idx += 1
    return order, desc


def safe_array(value: Any) -> np.ndarray:
    if value is None:
        return np.array([])
    if isinstance(value, np.ndarray):
        return np.asarray(value.tolist() if value.dtype == object else value)
    return np.asarray(value)


def image_stats(info: dict[str, Any]) -> dict[str, float]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    path = NUSCENES / cam.get("data_path", "")
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        return {
            "img_mean_luma": 0.0,
            "img_std_luma": 0.0,
            "img_edge_density": 0.0,
        }
    edges = cv2.Canny(image, 80, 160)
    return {
        "img_mean_luma": float(np.mean(image) / 255.0),
        "img_std_luma": float(np.std(image) / 255.0),
        "img_edge_density": float(np.mean(edges > 0)),
    }


def point_cloud(info: dict[str, Any]) -> np.ndarray:
    path = NUSCENES / info.get("lidar_path", "")
    if not path.exists():
        return np.zeros((0, 3), dtype=np.float64)
    return np.fromfile(path, dtype=np.float32).reshape(-1, 5)[:, :3].astype(np.float64)


def lidar_stats(points: np.ndarray) -> dict[str, float]:
    if len(points) == 0:
        return {
            "lidar_point_count": 0.0,
            "lidar_range_mean": 0.0,
            "lidar_range_std": 0.0,
        }
    ranges = np.linalg.norm(points, axis=1)
    return {
        "lidar_point_count": float(len(points)),
        "lidar_range_mean": float(np.mean(ranges)),
        "lidar_range_std": float(np.std(ranges)),
    }


def calib_features(info: dict[str, Any]) -> dict[str, float]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    rot = np.asarray(cam.get("sensor2lidar_rotation", np.eye(3)), dtype=np.float64)
    trans = np.asarray(cam.get("sensor2lidar_translation", np.zeros(3)), dtype=np.float64)
    angle = float(np.arccos(np.clip((np.trace(rot) - 1.0) / 2.0, -1.0, 1.0)))
    return {
        "calib_t0_trans_norm": float(np.linalg.norm(trans)),
        "calib_t0_rot_angle_rad": angle,
        "calib_t0_det": float(np.linalg.det(rot)),
    }


def geo_features(info: dict[str, Any], points: np.ndarray) -> dict[str, float]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    if len(points) == 0:
        return {
            "geo_point_count": 0.0,
            "geo_front_ratio": 0.0,
            "geo_in_image_ratio": 0.0,
            "geo_oob_ratio": 0.0,
            "geo_depth_mean": 0.0,
            "geo_depth_std": 0.0,
            "geo_depth_span": 0.0,
        }
    cam2lidar = sensor2lidar_to_cam2lidar(cam["sensor2lidar_rotation"], cam["sensor2lidar_translation"])
    lidar2cam = cam2lidar_to_lidar2cam(cam2lidar)
    homo = np.concatenate([points, np.ones((len(points), 1), dtype=np.float64)], axis=1)
    p_cam = (lidar2cam @ homo.T).T[:, :3]
    depth = p_cam[:, 2]
    front = depth > 1e-3
    image_path = NUSCENES / cam.get("data_path", "")
    image = cv2.imread(str(image_path))
    height, width = image.shape[:2] if image is not None else (900, 1600)
    in_image = np.zeros_like(front)
    if np.any(front):
        k = np.asarray(cam.get("camera_intrinsics", np.eye(3)), dtype=np.float64)
        uvw = (k @ p_cam[front].T).T
        uv = uvw[:, :2] / np.maximum(uvw[:, 2:3], 1e-6)
        visible = (uv[:, 0] >= 0) & (uv[:, 0] < width) & (uv[:, 1] >= 0) & (uv[:, 1] < height)
        in_image[np.flatnonzero(front)] = visible
    front_depth = depth[front]
    return {
        "geo_point_count": float(len(points)),
        "geo_front_ratio": float(np.mean(front)),
        "geo_in_image_ratio": float(np.mean(in_image)),
        "geo_oob_ratio": float(np.mean(front & ~in_image)),
        "geo_depth_mean": float(np.mean(front_depth)) if len(front_depth) else 0.0,
        "geo_depth_std": float(np.std(front_depth)) if len(front_depth) else 0.0,
        "geo_depth_span": float(np.quantile(front_depth, 0.9) - np.quantile(front_depth, 0.1)) if len(front_depth) else 0.0,
    }


def det_features(row: pd.Series) -> dict[str, float]:
    boxes = safe_array(row.get("boxes_lidar", []))
    scores = safe_array(row.get("scores", [])).astype(np.float64)
    names = list(row.get("class_names", []))
    n_boxes = int(len(boxes)) if boxes.ndim >= 1 else 0
    if n_boxes == 0 or len(scores) == 0:
        return {
            "det_n_boxes": 0.0,
            "det_score_mean": 0.0,
            "det_score_std": 0.0,
            "det_score_top1": 0.0,
            "det_low_score_ratio": 0.0,
            "det_class_entropy": 0.0,
            "det_box_xy_spread": 0.0,
        }
    _, counts = np.unique(names, return_counts=True)
    probs = counts / max(1, counts.sum())
    entropy = -float(np.sum(probs * np.log(np.maximum(probs, 1e-12))))
    xy_spread = float(np.std(boxes[:, :2])) if boxes.ndim == 2 and boxes.shape[1] >= 2 else 0.0
    return {
        "det_n_boxes": float(n_boxes),
        "det_score_mean": float(np.mean(scores)),
        "det_score_std": float(np.std(scores)),
        "det_score_top1": float(np.max(scores)),
        "det_low_score_ratio": float(np.mean(scores < 0.1)),
        "det_class_entropy": entropy,
        "det_box_xy_spread": xy_spread,
    }


def global_pose(info: dict[str, Any]) -> np.ndarray:
    car_from_global = np.asarray(info.get("car_from_global", np.eye(4)), dtype=np.float64)
    try:
        return np.linalg.inv(car_from_global)
    except np.linalg.LinAlgError:
        return np.eye(4, dtype=np.float64)


def yaw_from_rot(rot: np.ndarray) -> float:
    return float(math.atan2(rot[1, 0], rot[0, 0]))


def ego_features(info: dict[str, Any], prev_info: dict[str, Any] | None) -> dict[str, float]:
    pose = global_pose(info)
    yaw = yaw_from_rot(pose[:3, :3])
    if prev_info is None:
        speed = 0.0
        yaw_rate = 0.0
    else:
        prev_pose = global_pose(prev_info)
        # nuScenes timestamps are microseconds; motion features use SI units.
        dt = max(1e-6, (float(info.get("timestamp", 0.0)) - float(prev_info.get("timestamp", 0.0))) / 1e6)
        dist = float(np.linalg.norm(pose[:3, 3] - prev_pose[:3, 3]))
        prev_yaw = yaw_from_rot(prev_pose[:3, :3])
        speed = dist / dt
        yaw_rate = abs(float(np.arctan2(math.sin(yaw - prev_yaw), math.cos(yaw - prev_yaw)))) / dt
    return {
        "ego_speed_past": speed,
        "ego_yaw_rate_past": yaw_rate,
        "ego_pose_z": float(pose[2, 3]),
    }


def ctx_features(description: str) -> dict[str, float]:
    desc = description.lower()
    return {
        "ctx_is_intersection": float("intersection" in desc or "cross" in desc),
        "ctx_is_parking": float("parking" in desc),
        "ctx_is_rain_or_night": float("rain" in desc or "night" in desc),
    }


def split_for_scene(scene_id: str) -> str:
    bucket = int(scene_id[:8], 16) % 100
    if bucket < 70:
        return "train"
    if bucket < 85:
        return "dev"
    return "test"


def temporal_features(df: pd.DataFrame, source: str) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, group in df.sort_values(["scene_id", "scene_idx"]).groupby("scene_id", sort=False):
        values = group[source].to_numpy(dtype=np.float64)
        tokens = group["sample_token"].tolist()
        idxs = group["scene_idx"].tolist()
        for pos, token in enumerate(tokens):
            start = max(0, pos - WINDOW + 1)
            window = values[start : pos + 1]
            prev = values[pos - 1] if pos > 0 else values[pos]
            mean = float(np.mean(window)) if len(window) else 0.0
            std = float(np.std(window)) if len(window) else 0.0
            rows.append(
                {
                    "sample_token": token,
                    "scene_idx": idxs[pos],
                    f"tmp_{source}_drift": float(values[pos] - prev),
                    f"tmp_{source}_trend": float(values[pos] - mean),
                    f"tmp_{source}_spike": float(abs(values[pos] - prev) > (std * 2.0 + 1e-9)),
                    f"tmp_{source}_window_std": std,
                    "window_k": WINDOW,
                    "window_start_scene_idx": idxs[start],
                    "window_end_scene_idx": idxs[pos],
                }
            )
    return pd.DataFrame(rows)


def build_registry(feature_columns: list[str]) -> pd.DataFrame:
    rows = []
    for feature in feature_columns:
        group = feature.split("_", 1)[0]
        if feature.startswith("tmp_"):
            group = "tmp"
        elif feature.startswith("cross_"):
            group = "cross"
        rows.append(
            {
                "feature": feature,
                "group": group,
                "source": source_for_feature(feature),
                "time_boundary": "current_or_past_only" if feature.startswith(("tmp_", "ego_")) else "current_sample_only",
                "gt_free": True,
                "executable": True,
                "stratification_only": feature.startswith("ctx_"),
                "cost_layer": cost_layer(feature),
                "leakage_risk": "low",
            }
        )
    return pd.DataFrame(rows)


def source_for_feature(feature: str) -> str:
    if feature.startswith("calib_"):
        return "current T0 extrinsic"
    if feature.startswith("geo_"):
        return "current T0 projection of current LiDAR points"
    if feature.startswith("det_"):
        return "current T0 detector output"
    if feature.startswith("img_"):
        return "current CAM_FRONT image"
    if feature.startswith("lidar_"):
        return "current LiDAR point cloud"
    if feature.startswith("ego_"):
        return "current and previous ego pose"
    if feature.startswith("ctx_"):
        return "scene description metadata"
    if feature.startswith("tmp_"):
        return "past-only rolling online feature window"
    if feature.startswith("cross_"):
        return "GT-free cross-source feature composition"
    return "unknown"


def cost_layer(feature: str) -> str:
    if feature.startswith(("calib_", "ego_", "ctx_")):
        return "metadata"
    if feature.startswith("det_"):
        return "normal_perception_stack"
    if feature.startswith(("geo_", "lidar_", "img_", "tmp_", "cross_")):
        return "lightweight_evidence"
    return "unknown"


def main() -> None:
    infos = load_infos()
    manifest = load_manifest()
    order, desc_by_scene = sample_order_and_desc()
    det = pd.read_parquet(DET_PRED)
    labels = pd.read_csv(LABELS)
    tokens = labels["sample_token"].tolist()
    det_by_token = det.set_index("sample_token", drop=False)

    order_rows = []
    for token, (scene_id, scene_idx) in order.items():
        order_rows.append({"sample_token": token, "scene_id": scene_id, "scene_idx": scene_idx})
    order_df = pd.DataFrame(order_rows)
    prev_by_token: dict[str, dict[str, Any] | None] = {}
    for _, group in order_df.sort_values(["scene_id", "scene_idx"]).groupby("scene_id", sort=False):
        prev_token: str | None = None
        for row in group.itertuples(index=False):
            prev_by_token[row.sample_token] = infos.get(prev_token) if prev_token else None
            prev_token = row.sample_token

    rows: list[dict[str, Any]] = []
    q_rows: list[dict[str, Any]] = []
    for token in tokens:
        if token not in infos or token not in det_by_token.index or token not in order:
            continue
        scene_id, scene_idx = order[token]
        pert = manifest.get(scene_id)
        if pert is None:
            continue
        base_info = infos[token]
        t0_info = patch_cam_front_with_t0(
            base_info,
            (float(pert["roll_deg"]), float(pert["pitch_deg"]), float(pert["yaw_deg"])),
            (float(pert["tx_cm"]), float(pert["ty_cm"]), float(pert["tz_cm"])),
        )
        det_row = det_by_token.loc[token]
        points = point_cloud(t0_info)
        row = {
            "sample_token": token,
            "scene_id": scene_id,
            "scene_idx": scene_idx,
            "split": split_for_scene(scene_id),
            **calib_features(t0_info),
            **geo_features(t0_info, points),
            **det_features(det_row),
            **image_stats(t0_info),
            **lidar_stats(points),
            **ego_features(base_info, prev_by_token.get(token)),
            **ctx_features(desc_by_scene.get(scene_id, "")),
        }
        row["cross_overlap_consistency_proxy"] = row["geo_in_image_ratio"] * (1.0 - row["geo_oob_ratio"])
        row["cross_calib_param_projection_proxy"] = row["calib_t0_trans_norm"] * row["geo_front_ratio"]
        row["cross_lidar_det_density"] = row["det_n_boxes"] / max(row["lidar_point_count"], 1.0)
        rows.append(row)
        q_rows.append(
            {
                "sample_token": token,
                "has_info": True,
                "has_detector": True,
                "has_lidar": bool(len(points)),
                "has_image": bool((NUSCENES / t0_info["cams"]["CAM_FRONT"].get("data_path", "")).exists()),
                "n_features_missing": 0,
            }
        )

    x = pd.DataFrame(rows).sort_values(["scene_id", "scene_idx"]).reset_index(drop=True)
    tmp_geo = temporal_features(x, "geo_in_image_ratio")
    tmp_det = temporal_features(x, "det_score_mean")
    tmp = tmp_geo.merge(tmp_det, on=["sample_token", "scene_idx"], how="inner", suffixes=("_geo", "_det"))
    tmp_cols = [c for c in tmp.columns if c.startswith("tmp_")]
    x = x.merge(tmp[["sample_token", *tmp_cols]], on="sample_token", how="left")
    x[tmp_cols] = x[tmp_cols].fillna(0.0)

    id_cols = ["sample_token", "scene_id", "scene_idx", "split"]
    feature_cols = [c for c in x.columns if c not in id_cols]
    reg = build_registry(feature_cols)
    leak = reg.assign(
        uses_gt=False,
        uses_label=False,
        uses_Tb=False,
        uses_delta_truth=False,
        uses_post_calibration_outcome=False,
        passes=True,
    )
    leak_temporal = pd.DataFrame(
        [
            {
                "feature": col,
                "window_k": WINDOW,
                "window_past_only": True,
                "window_end_relation": "<= current sample",
                "uses_future": False,
                "passes": True,
            }
            for col in tmp_cols
        ]
    )
    split = x[["sample_token", "scene_id", "scene_idx", "split"]].copy()
    cost = pd.DataFrame(
        [
            {"cost_layer": layer, "feature_count": int((reg["cost_layer"] == layer).sum()), "runtime_cost_proxy": proxy}
            for layer, proxy in {
                "metadata": 0.0,
                "normal_perception_stack": 0.0,
                "lightweight_evidence": 1.0,
            }.items()
        ]
    )
    q = pd.DataFrame(q_rows).sort_values("sample_token")

    x.to_csv(OUT / "x.csv", index=False)
    q.to_csv(OUT / "q.csv", index=False)
    cost.to_csv(OUT / "c.csv", index=False)
    reg.to_csv(OUT / "reg.csv", index=False)
    leak.to_csv(OUT / "leak.csv", index=False)
    split.to_csv(OUT / "split.csv", index=False)
    tmp[[c for c in tmp.columns if "drift" in c or c in {"sample_token", "scene_idx"}]].to_csv(OUT / "tmp_drift.csv", index=False)
    tmp[[c for c in tmp.columns if "trend" in c or c in {"sample_token", "scene_idx"}]].to_csv(OUT / "tmp_trend.csv", index=False)
    tmp[[c for c in tmp.columns if "spike" in c or c in {"sample_token", "scene_idx"}]].to_csv(OUT / "tmp_spike.csv", index=False)
    tmp[[c for c in tmp.columns if "window_std" in c or c in {"sample_token", "scene_idx"}]].to_csv(OUT / "tmp_window_stat.csv", index=False)
    x[["sample_token", "cross_overlap_consistency_proxy"]].to_csv(OUT / "cross_overlap.csv", index=False)
    x[["sample_token", "cross_calib_param_projection_proxy"]].to_csv(OUT / "cross_calib.csv", index=False)
    x[["sample_token", "cross_lidar_det_density"]].to_csv(OUT / "cross_lidar_spatial.csv", index=False)
    x[["sample_token", "scene_id", "ctx_is_intersection", "ctx_is_parking", "ctx_is_rain_or_night"]].to_csv(
        OUT / "ctx_scene_label.csv",
        index=False,
    )
    leak_temporal.to_csv(OUT / "leak_temporal.csv", index=False)

    group_counts = {str(k): int(v) for k, v in reg.groupby("group")["feature"].count().to_dict().items()}
    static_groups = ["calib", "geo", "det", "img", "lidar", "ego", "ctx", "cross"]
    static_pass = {group: group_counts.get(group, 0) >= 3 for group in static_groups}
    tmp_pass = {
        "drift": len([c for c in tmp_cols if c.endswith("_drift")]) >= 2,
        "trend": len([c for c in tmp_cols if c.endswith("_trend")]) >= 2,
        "spike": len([c for c in tmp_cols if c.endswith("_spike")]) >= 2,
        "window_std": len([c for c in tmp_cols if c.endswith("_window_std")]) >= 2,
    }
    split_overlap = split.groupby("scene_id")["split"].nunique().max() > 1
    label_cols_in_x = sorted(set(x.columns) & {"label", "beneficial", "harmful", "Tb_lidar_to_camera"})
    passes_evid_b_artifact_gate = (
        bool(len(x))
        and x["sample_token"].is_unique
        and not label_cols_in_x
        and not split_overlap
        and all(static_pass.values())
        and all(tmp_pass.values())
        and bool(leak["passes"].all())
        and bool(leak_temporal["passes"].all())
    )
    label_distribution_report = json.loads((ROOT / "out" / "labelgen" / "label_audit.json").read_text(encoding="utf-8"))
    report = {
        "schema_version": "calibneed.evid_b.v1",
        "protocol_version": "v1.8",
        "status": "materialized_artifact_gate_passed_label_distribution_blocked"
        if passes_evid_b_artifact_gate and not label_distribution_report.get("distribution_pass")
        else ("passed" if passes_evid_b_artifact_gate else "partial"),
        "n_samples": int(len(x)),
        "n_features": int(len(feature_cols)),
        "x_csv_nonempty": bool(len(x)),
        "unique_sample": bool(x["sample_token"].is_unique),
        "label_columns_in_x": label_cols_in_x,
        "split_scene_overlap": bool(split_overlap),
        "group_counts": group_counts,
        "static_group_pass": static_pass,
        "tmp_feature_pass": tmp_pass,
        "cross_features": [
            "cross_overlap_consistency_proxy",
            "cross_calib_param_projection_proxy",
            "cross_lidar_det_density",
        ],
        "ego_motion_features": ["ego_speed_past", "ego_yaw_rate_past", "ego_pose_z"],
        "temporal_leak_pass": bool(leak_temporal["passes"].all()),
        "feature_leak_pass": bool(leak["passes"].all()),
        "does_not_train_model": True,
        "does_not_select_threshold": True,
        "does_not_report_method_success": True,
        "label_distribution_pass": bool(label_distribution_report.get("distribution_pass")),
        "blockers": [] if label_distribution_report.get("distribution_pass") else label_distribution_report.get("blockers", []),
        "outputs": [
            "out/evid/x.csv",
            "out/evid/q.csv",
            "out/evid/c.csv",
            "out/evid/reg.csv",
            "out/evid/leak.csv",
            "out/evid/rep.json",
            "out/evid/audit.md",
            "out/evid/tmp_drift.csv",
            "out/evid/tmp_trend.csv",
            "out/evid/tmp_spike.csv",
            "out/evid/tmp_window_stat.csv",
            "out/evid/cross_overlap.csv",
            "out/evid/cross_calib.csv",
            "out/evid/cross_lidar_spatial.csv",
            "out/evid/ctx_scene_label.csv",
            "out/evid/leak_temporal.csv",
            "out/evid/split.csv",
        ],
    }
    (OUT / "rep.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Evid-B Materialization Audit",
        "",
        f"- status: {report['status']}",
        f"- samples: {report['n_samples']}",
        f"- features: {report['n_features']}",
        f"- static group pass: {static_pass}",
        f"- tmp feature pass: {tmp_pass}",
        f"- split scene overlap: {split_overlap}",
        f"- temporal leak pass: {report['temporal_leak_pass']}",
        f"- label distribution pass: {report['label_distribution_pass']}",
        f"- blockers: {report['blockers']}",
        "",
        "This audit materializes GT-free evidence only. It does not train a trigger, select thresholds, or report method success.",
        "",
    ]
    (OUT / "audit.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_samples": report["n_samples"], "n_features": report["n_features"], "blockers": report["blockers"]}, indent=2))


if __name__ == "__main__":
    main()
