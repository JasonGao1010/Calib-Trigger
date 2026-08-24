#!/usr/bin/env python3
"""Convert an I2PNet prediction section into CalibNeed backend Tb rows."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from calibneed_paths import DATA_ROOT

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "labelgen"
I2P_DIR = ROOT / "out" / "i2p"
DEFAULT_PREDICTION = (
    DATA_ROOT
    / "checkpoints"
    / "i2pnet"
    / "nus_large"
    / "log_nus_corr_proj_raw_xyzcenter"
    / "info_test"
    / "prediction.txt"
)
DEFAULT_MANIFEST = I2P_DIR / "calibneed_i2p_split_manifest.csv"
DEFAULT_OUT = OUT_DIR / "i2p_calib_results.jsonl"
DEFAULT_REPORT = OUT_DIR / "i2p_calib_results_report.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prediction", type=Path, default=DEFAULT_PREDICTION)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--section", type=int, default=-1)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def read_sections(path: Path) -> list[list[str]]:
    sections: list[list[str]] = []
    current: list[str] = []
    with path.open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("[section sign]"):
                if current:
                    sections.append(current)
                current = [line]
            else:
                current.append(line)
    if current:
        sections.append(current)
    return sections


def matrix3x4(line: str) -> np.ndarray:
    values = [float(item) for item in line.split()]
    if len(values) != 12:
        raise ValueError(f"expected 12 matrix values, got {len(values)}")
    mat = np.eye(4, dtype=np.float64)
    mat[:3, :4] = np.asarray(values, dtype=np.float64).reshape(3, 4)
    return mat


def parse_index(line: str) -> int:
    compact = "".join(line.split())
    if not compact.isdigit():
        raise ValueError(f"invalid I2PNet index line: {line}")
    return int(compact)


def read_manifest(path: Path) -> dict[int, dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return {int(row["row_index"]): row for row in csv.DictReader(handle)}


def main() -> None:
    args = parse_args()
    manifest = read_manifest(args.manifest)
    sections = read_sections(args.prediction)
    if not sections:
        raise RuntimeError(f"no prediction sections found: {args.prediction}")
    section = sections[args.section]
    header = section[0]
    body = section[1:]
    if len(body) % 4 != 0:
        raise RuntimeError(f"prediction section body has {len(body)} lines, expected a multiple of 4")

    rows: list[dict[str, Any]] = []
    failures: list[str] = []
    max_init_abs_error = 0.0
    for offset in range(0, len(body), 4):
        row_index = parse_index(body[offset])
        init = matrix3x4(body[offset + 1])
        pred = matrix3x4(body[offset + 2])
        meta = manifest.get(row_index)
        if meta is None:
            failures.append(f"prediction row {row_index} missing from manifest")
            continue
        expected_init = np.asarray([float(v) for v in meta["t0_lidar2cam_flat"].split()], dtype=np.float64).reshape(4, 4)
        init_abs_error = float(np.max(np.abs(init - expected_init)))
        max_init_abs_error = max(max_init_abs_error, init_abs_error)
        if init_abs_error > 1e-5:
            failures.append(f"init_extrinsic mismatch for row {row_index}: {init_abs_error:.3e}")
        rows.append(
            {
                "schema_version": "calibneed.i2p_labelgen.v1",
                "protocol_version": "v1.8",
                "backend": "I2PNet",
                "sample_token": meta["sample_token"],
                "scene_id": meta["scene_id"],
                "level": meta["level"],
                "row_index": row_index,
                "T0_lidar_to_camera": init.tolist(),
                "Tb_lidar_to_camera": pred.tolist(),
                "prediction_section": header,
                "leakage_audit": {
                    "uses_gt_T_in_return_path": False,
                    "passes_Tref_to_backend_forward": False,
                    "writes_Tref_or_delta_truth": False,
                    "backend_inference": "Tb = I2PNet predicted correction @ T0",
                },
            }
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = {
        "schema_version": "calibneed.i2p_labelgen_report.v1",
        "protocol_version": "v1.8",
        "ready": bool(rows) and not failures,
        "backend": "I2PNet",
        "prediction": str(args.prediction),
        "manifest": str(args.manifest.relative_to(ROOT) if args.manifest.is_relative_to(ROOT) else args.manifest),
        "output": str(args.output.relative_to(ROOT)),
        "n_rows": len(rows),
        "expected_rows": len(manifest),
        "max_init_abs_error": max_init_abs_error,
        "failures": failures,
        "next_command": (
            "CALIBNEED_LABELGEN_OUT=out/labelgen/i2p_calib_results.jsonl "
            "CALIBNEED_DET_PRED=out/det/t0_3000_pred.parquet "
            "CALIBNEED_PERBOX_LABELS_OUT=out/labelgen/i2p_perbox_labels.csv "
            "CALIBNEED_PERBOX_REPORT=out/labelgen/i2p_perbox_report.json "
            "CALIBNEED_PERBOX_N=3000 python scripts/run_perbox_labels.py"
        ),
    }
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ready": report["ready"], "n_rows": len(rows), "max_init_abs_error": max_init_abs_error, "failures": failures[:5]}, indent=2))
    if not report["ready"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
