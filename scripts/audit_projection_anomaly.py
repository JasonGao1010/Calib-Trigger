#!/usr/bin/env python3
"""Projection-anomaly sanity check for CalibNeed v1.8 label audit."""

from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd

from calibneed_geometry import cam2lidar_to_lidar2cam, sensor2lidar_to_cam2lidar

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA_ROOT / "nuscenes"
OUT = ROOT / "out" / "labelgen"
LABELS = OUT / "perbox_labels.csv"
INFO_MANIFESTS = [
    ROOT / "out" / "det" / "t0_1500_manifest.json",
    ROOT / "out" / "det" / "targeted_harmful_manifest.json",
]


def row_token(info: dict[str, Any]) -> str:
    return str(info.get("calibneed_token") or info.get("calibneed_sample_token") or info.get("token"))


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for manifest_path in INFO_MANIFESTS:
        if not manifest_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        info_cache = Path(manifest.get("info_cache", ""))
        if not info_cache.exists():
            continue
        for info in pickle.loads(info_cache.read_bytes()):
            token = row_token(info)
            if token:
                infos[token] = info
    return infos


def image_shape(info: dict[str, Any]) -> tuple[int, int]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    img_path = NUSCENES / cam.get("data_path", "")
    img = cv2.imread(str(img_path))
    if img is None:
        return 900, 1600
    return img.shape[:2]


def projection_row(token: str, info: dict[str, Any]) -> dict[str, float | str]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    lidar_path = NUSCENES / info.get("lidar_path", "")
    if not lidar_path.exists() or not cam:
        return {
            "sample_token": token,
            "valid": 0.0,
            "front_ratio": 0.0,
            "in_image_ratio": 0.0,
            "oob_ratio": 1.0,
            "border_density": 0.0,
            "depth_std": 0.0,
        }

    points = np.fromfile(lidar_path, dtype=np.float32).reshape(-1, 5)[:, :3].astype(np.float64)
    cam2lidar = sensor2lidar_to_cam2lidar(cam["sensor2lidar_rotation"], cam["sensor2lidar_translation"])
    lidar2cam = cam2lidar_to_lidar2cam(cam2lidar)
    homo = np.concatenate([points, np.ones((len(points), 1), dtype=np.float64)], axis=1)
    p_cam = (lidar2cam @ homo.T).T[:, :3]
    depth = p_cam[:, 2]
    front = depth > 1e-3
    h, w = image_shape(info)
    if not np.any(front):
        return {
            "sample_token": token,
            "valid": 1.0,
            "front_ratio": 0.0,
            "in_image_ratio": 0.0,
            "oob_ratio": 1.0,
            "border_density": 0.0,
            "depth_std": 0.0,
        }

    k = np.asarray(cam.get("camera_intrinsics", np.eye(3)), dtype=np.float64)
    uvw = (k @ p_cam[front].T).T
    uv = uvw[:, :2] / np.maximum(uvw[:, 2:3], 1e-6)
    in_front = (uv[:, 0] >= 0) & (uv[:, 0] < w) & (uv[:, 1] >= 0) & (uv[:, 1] < h)
    in_ratio_front = float(np.mean(in_front))
    oob_ratio = 1.0 - in_ratio_front
    in_uv = uv[in_front]
    if len(in_uv):
        margin_x = np.minimum(in_uv[:, 0], w - 1 - in_uv[:, 0]) / max(1.0, w)
        margin_y = np.minimum(in_uv[:, 1], h - 1 - in_uv[:, 1]) / max(1.0, h)
        border_density = float(np.mean(np.minimum(margin_x, margin_y) < 0.05))
    else:
        border_density = 0.0
    return {
        "sample_token": token,
        "valid": 1.0,
        "front_ratio": float(np.mean(front)),
        "in_image_ratio": float(np.mean(front) * in_ratio_front),
        "oob_ratio": oob_ratio,
        "border_density": border_density,
        "depth_std": float(np.std(depth[front])),
    }


def zscore(series: pd.Series) -> pd.Series:
    std = float(series.std(ddof=0))
    if std <= 1e-12:
        return pd.Series(np.zeros(len(series)), index=series.index)
    return (series - float(series.mean())) / std


def main() -> None:
    labels = pd.read_csv(LABELS)
    infos = load_infos()
    rows = []
    for token in labels["sample_token"].astype(str):
        info = infos.get(token)
        if info is not None:
            rows.append(projection_row(token, info))
    proj = pd.DataFrame(rows)
    if proj.empty:
        raise SystemExit("No projection rows could be materialized")

    df = labels.merge(proj, on="sample_token", how="inner")
    df["anomaly_score"] = (
        zscore(df["oob_ratio"]) + zscore(1.0 - df["in_image_ratio"]) + zscore(df["border_density"])
    )
    top_n = max(1, int(np.ceil(len(df) * 0.05)))
    top = df.nlargest(top_n, "anomaly_score")
    global_benefit_rate = float((df["label"] == "+").mean())
    top_benefit_rate = float((top["label"] == "+").mean())
    direction_supported = top_benefit_rate > global_benefit_rate

    by_label = (
        df.groupby("label")[["anomaly_score", "oob_ratio", "in_image_ratio", "border_density"]]
        .mean()
        .round(6)
        .to_dict(orient="index")
    )
    report = {
        "schema_version": "calibneed.projection_anomaly_audit.v1",
        "protocol_version": "v1.8",
        "status": "complete_direction_supported" if direction_supported else "complete_direction_not_supported",
        "n": int(len(df)),
        "top_fraction": 0.05,
        "top_n": int(top_n),
        "global_beneficial_rate": global_benefit_rate,
        "top5_anomaly_beneficial_rate": top_benefit_rate,
        "direction_supported": bool(direction_supported),
        "non_blocking_if_not_supported": True,
        "anomaly_score": "z(oob_ratio) + z(1 - in_image_ratio) + z(border_density)",
        "by_label_mean": by_label,
        "output_table": "out/labelgen/projection_anomaly_scores.csv",
    }
    proj_out = df[
        [
            "sample_token",
            "label",
            "level",
            "anomaly_score",
            "oob_ratio",
            "in_image_ratio",
            "border_density",
            "front_ratio",
            "depth_std",
        ]
    ].sort_values("anomaly_score", ascending=False)
    proj_out.to_csv(OUT / "projection_anomaly_scores.csv", index=False)
    (OUT / "projection_anomaly_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Projection Anomaly Audit",
        "",
        f"- status: {report['status']}",
        f"- n: {report['n']}",
        f"- global beneficial rate: {global_benefit_rate:.4f}",
        f"- top-5% anomaly beneficial rate: {top_benefit_rate:.4f}",
        f"- direction supported: {direction_supported}",
        "- note: this is a v1.8 label sanity check, not an online feature or Gate input.",
        "",
    ]
    (OUT / "projection_anomaly_audit.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote projection anomaly audit: {report['status']}")


if __name__ == "__main__":
    main()
