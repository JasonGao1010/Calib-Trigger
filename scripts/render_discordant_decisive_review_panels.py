#!/usr/bin/env python3
"""Render visual sanity panels for discordant decisive label review."""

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
DATA = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA / "nuscenes"
INPUT = ROOT / "out" / "labelgen" / "discordant_decisive_label_review_packet.csv"
OUT = ROOT / "out" / "labelgen" / "discordant_decisive_visual_review"
PANELS = OUT / "panels"

INFO_CACHES = [
    NUSCENES / "calibneed_det_2k_T0.pkl",
    NUSCENES / "calibneed_targeted_harmful_T0.pkl",
]


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for path in INFO_CACHES:
        if not path.exists():
            continue
        for row in pickle.loads(path.read_bytes()):
            token = str(row.get("token", row.get("calibneed_token", "")))
            if token:
                infos[token] = row
    return infos


def point_cloud(info: dict[str, Any]) -> np.ndarray:
    path = NUSCENES / info.get("lidar_path", "")
    if not path.exists():
        return np.zeros((0, 3), dtype=np.float64)
    return np.fromfile(path, dtype=np.float32).reshape(-1, 5)[:, :3].astype(np.float64)


def project_lidar(info: dict[str, Any], max_points: int = 6000) -> tuple[np.ndarray, np.ndarray]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    points = point_cloud(info)
    if len(points) == 0:
        return np.zeros((0, 2), dtype=np.float64), np.zeros(0, dtype=np.float64)

    if len(points) > max_points:
        step = max(1, len(points) // max_points)
        points = points[::step][:max_points]

    cam2lidar = sensor2lidar_to_cam2lidar(cam["sensor2lidar_rotation"], cam["sensor2lidar_translation"])
    lidar2cam = cam2lidar_to_lidar2cam(cam2lidar)
    homo = np.concatenate([points, np.ones((len(points), 1), dtype=np.float64)], axis=1)
    p_cam = (lidar2cam @ homo.T).T[:, :3]
    depth = p_cam[:, 2]
    front = depth > 1e-3
    if not np.any(front):
        return np.zeros((0, 2), dtype=np.float64), np.zeros(0, dtype=np.float64)

    k = np.asarray(cam.get("camera_intrinsics", np.eye(3)), dtype=np.float64)
    uvw = (k @ p_cam[front].T).T
    uv = uvw[:, :2] / np.maximum(uvw[:, 2:3], 1e-6)
    return uv, depth[front]


def draw_panel(row: pd.Series, info: dict[str, Any], idx: int) -> tuple[np.ndarray, dict[str, Any]]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    image_path = NUSCENES / cam.get("data_path", "")
    image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if image is None:
        image = np.zeros((900, 1600, 3), dtype=np.uint8)
        readable = False
    else:
        readable = True

    height, width = image.shape[:2]
    uv, depth = project_lidar(info)
    visible = 0
    if len(uv):
        mask = (uv[:, 0] >= 0) & (uv[:, 0] < width) & (uv[:, 1] >= 0) & (uv[:, 1] < height)
        uv = uv[mask]
        depth = depth[mask]
        visible = int(len(uv))
        if visible:
            norm = np.clip((depth - 1.0) / 60.0, 0.0, 1.0)
            colors = cv2.applyColorMap((255 * (1.0 - norm)).astype(np.uint8), cv2.COLORMAP_TURBO)[:, 0, :]
            for (x, y), color in zip(uv.astype(int), colors, strict=False):
                cv2.circle(image, (int(x), int(y)), 1, tuple(int(c) for c in color), -1)

    image = cv2.resize(image, (640, 360), interpolation=cv2.INTER_AREA)
    canvas = np.full((440, 640, 3), 20, dtype=np.uint8)
    canvas[:360] = image

    lines = [
        f"{idx:02d} {str(row.sample_token)[:8]} {row.level_bev} BEV:{row.label_bev}/{row.reason_bev} I2P:{row.label_i2p}/{row.reason_i2p}",
        f"{row.instability_type} | n={int(row.n_paired_bev)}/{int(row.n_paired_i2p)} | vis_lidar={visible}",
        f"effect BEV max={float(row.bev_max_abs_effect):.3f} I2P max={float(row.i2p_max_abs_effect):.3f}",
    ]
    for line_idx, text in enumerate(lines):
        cv2.putText(
            canvas,
            text[:92],
            (10, 384 + 22 * line_idx),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (235, 235, 235),
            1,
            cv2.LINE_AA,
        )

    meta = {
        "sample_token": str(row.sample_token),
        "panel": f"panels/{idx:02d}_{str(row.sample_token)[:8]}.png",
        "image_readable": readable,
        "visible_projected_lidar_points": visible,
        "instability_type": str(row.instability_type),
        "label_bev": str(row.label_bev),
        "label_i2p": str(row.label_i2p),
        "reason_bev": str(row.reason_bev),
        "reason_i2p": str(row.reason_i2p),
    }
    return canvas, meta


def contact_sheet(panels: list[np.ndarray], cols: int = 4) -> np.ndarray:
    if not panels:
        return np.zeros((1, 1, 3), dtype=np.uint8)
    rows = int(np.ceil(len(panels) / cols))
    height, width = panels[0].shape[:2]
    sheet = np.full((rows * height, cols * width, 3), 12, dtype=np.uint8)
    for idx, panel in enumerate(panels):
        y = (idx // cols) * height
        x = (idx % cols) * width
        sheet[y : y + height, x : x + width] = panel
    return sheet


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    PANELS.mkdir(parents=True, exist_ok=True)
    packet = pd.read_csv(INPUT)
    infos = load_infos()

    panels: list[np.ndarray] = []
    rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for idx, row in enumerate(packet.itertuples(index=False), start=1):
        info = infos.get(str(row.sample_token))
        if info is None:
            missing.append(str(row.sample_token))
            continue
        panel, meta = draw_panel(pd.Series(row._asdict()), info, idx)
        panel_path = OUT / meta["panel"]
        cv2.imwrite(str(panel_path), panel)
        panels.append(panel)
        rows.append(meta)

    sheet = contact_sheet(panels)
    cv2.imwrite(str(OUT / "contact_sheet.png"), sheet)
    pd.DataFrame(rows).to_csv(OUT / "index.csv", index=False)

    type_counts = pd.Series([r["instability_type"] for r in rows]).value_counts().to_dict()
    report = {
        "schema_version": "calibneed.discordant_decisive_visual_review.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_visual_packet",
        "online_boundary": {
            "offline_visual_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
        },
        "input": str(INPUT.relative_to(ROOT)),
        "panel_count": len(rows),
        "missing_info_count": len(missing),
        "missing_info_sample_tokens": missing,
        "instability_type_counts_in_packet": type_counts,
        "contact_sheet": str((OUT / "contact_sheet.png").relative_to(ROOT)),
        "index": str((OUT / "index.csv").relative_to(ROOT)),
        "panels_dir": str(PANELS.relative_to(ROOT)),
        "diagnosis": [
            "This is a human-review packet for discordant decisive samples, not executable trigger evidence.",
            "Panels overlay current-T0 LiDAR projection on CAM_FRONT to support image-level review of boundary cases.",
            "A reviewer still needs to inspect the panels before claiming a visual explanation for label instability.",
        ],
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "audit.md").write_text(
        "\n".join(
            [
                "# Discordant Decisive Visual Review",
                "",
                f"- status: `{report['status']}`",
                f"- panels: `{report['panel_count']}`",
                f"- missing info rows: `{report['missing_info_count']}`",
                f"- contact sheet: `{report['contact_sheet']}`",
                f"- index: `{report['index']}`",
                "",
                "Boundary: this is offline visual review material only. It does not train a trigger, select a threshold, change the main label table, or create online features.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "panel_count": len(rows), "missing_info_count": len(missing)}, indent=2))


if __name__ == "__main__":
    main()
