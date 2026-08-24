#!/usr/bin/env python3
"""Run a bounded MV2D current-T0 tiny runtime probe for CalibNeed.

This probe is diagnostic-only. It does not train a trigger, select a threshold,
change the main label table, create online features, or release Gate.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "det" / "mv2d_current_t0_tiny"
RUNTIME = OUT / "runtime"
PREPARE_REPORT = OUT / "report.json"
CONFIG_PY = OUT / "mv2d_current_t0_tiny_config.py"
INFO_PKL = OUT / "mv2d_current_t0_tiny_infos.pkl"
COCO_JSON = OUT / "mv2d_current_t0_tiny_mono3d.coco.json"
PRED_PKL = RUNTIME / "mv2d_current_t0_tiny_predictions.pkl"
LOG_PATH = RUNTIME / "mv2d_current_t0_tiny_inference.log"
WRAPPER = RUNTIME / "mv2d_test_wrapper.py"
REPORT_JSON = OUT / "runtime_probe_report.json"
AUDIT_MD = OUT / "runtime_probe_audit.md"

MV2D_ROOT = Path("/home/jasongao/Study/CalibGuard/external/MV2D")
MV2D_CKPT = Path("/home/jasongao/Data/CalibGuard/checkpoints/mv2d/mv2d_t_r50_two_frames_ep72.pth")

REQUIRED_PACKAGES = (
    "torch",
    "mmcv-full",
    "mmdet",
    "mmdet3d",
    "mmsegmentation",
    "nuscenes-devkit",
    "pyquaternion",
)


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def local_package_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "missing"


def conda_python_probe(env_name: str) -> dict[str, Any]:
    code = r"""
import importlib.metadata as m
import json
import platform

names = ['torch', 'mmcv', 'mmcv-full', 'mmdet', 'mmdet3d', 'mmsegmentation', 'mmseg', 'nuscenes-devkit', 'pyquaternion', 'shapely']
out = {'python': platform.python_version()}
for name in names:
    try:
        out[name] = m.version(name)
    except Exception:
        out[name] = 'missing'
try:
    import torch
    out['torch_import'] = True
    out['torch_cuda'] = getattr(torch.version, 'cuda', None)
    out['cuda_available'] = bool(torch.cuda.is_available())
    out['gpu'] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else ''
    out['compute_capability'] = '.'.join(map(str, torch.cuda.get_device_capability(0))) if torch.cuda.is_available() else ''
except Exception as exc:
    out['torch_import'] = False
    out['torch_error'] = str(exc)
print(json.dumps(out))
"""
    cmd = ["conda", "run", "-n", env_name, "python", "-c", code]
    try:
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60)
    except Exception as exc:
        return {"probe_ok": False, "error": str(exc)}
    payload: dict[str, Any] = {
        "probe_ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stderr_tail": proc.stderr[-4000:],
    }
    try:
        payload.update(json.loads(proc.stdout.strip().splitlines()[-1]))
    except Exception:
        payload["stdout_tail"] = proc.stdout[-4000:]
    return payload


def write_wrapper() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    WRAPPER.write_text(
        "\n".join(
            [
                "import runpy",
                "import sys",
                "from pathlib import Path",
                "",
                "import numpy as np",
                "",
                "sys.modules.setdefault('numpy._core', np.core)",
                "for _name in ('multiarray', 'numeric', 'umath', '_multiarray_umath'):",
                "    if hasattr(np.core, _name):",
                "        sys.modules.setdefault('numpy._core.' + _name, getattr(np.core, _name))",
                "",
                f"_mv2d_root = Path(r'{MV2D_ROOT}')",
                "sys.path.insert(0, str(_mv2d_root))",
                "sys.argv = [str(_mv2d_root / 'tools' / 'test.py')] + sys.argv[1:]",
                "runpy.run_path(sys.argv[0], run_name='__main__')",
                "",
            ]
        ),
        encoding="utf-8",
    )


def load_prepare_summary() -> dict[str, Any]:
    report = read_json(PREPARE_REPORT)
    summary = report.get("summary", {})
    decision = report.get("decision", {})
    return {
        "prepare_status": report.get("status"),
        "prepare_ready_for_inference": bool(decision.get("ready_for_inference")),
        "prepare_forbidden_key_pass": bool(summary.get("package_forbidden_key_pass")),
        "prepare_rows": int(summary.get("n_rows") or 0),
    }


def count_predictions(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"prediction_exists": False, "prediction_count": 0, "parseable": False}
    try:
        with path.open("rb") as handle:
            obj = pickle.load(handle)
    except Exception as exc:
        return {"prediction_exists": True, "prediction_count": 0, "parseable": False, "parse_error": str(exc)}
    if isinstance(obj, (list, tuple)):
        rows = list(obj)
    else:
        rows = [obj]
    counts = []
    for row in rows:
        source = row.get("pts_bbox", row) if isinstance(row, dict) else row
        if isinstance(source, dict):
            scores = source.get("scores_3d", source.get("scores"))
            try:
                counts.append(int(np.asarray(scores).reshape(-1).shape[0]))
            except Exception:
                counts.append(0)
        else:
            counts.append(0)
    return {
        "prediction_exists": True,
        "prediction_count": len(rows),
        "parseable": True,
        "per_sample_box_count_head": counts[:10],
    }


def run_inference(env_name: str, timeout_sec: int) -> dict[str, Any]:
    if PRED_PKL.exists():
        PRED_PKL.unlink()
    write_wrapper()
    cmd = [
        "conda",
        "run",
        "-n",
        env_name,
        "python",
        str(WRAPPER),
        str(CONFIG_PY),
        str(MV2D_CKPT),
        "--out",
        str(PRED_PKL),
        "--gpu-id",
        "0",
        "--seed",
        "0",
        "--deterministic",
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(MV2D_ROOT) if not env.get("PYTHONPATH") else str(MV2D_ROOT) + os.pathsep + env["PYTHONPATH"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=MV2D_ROOT,
            text=True,
            capture_output=True,
            timeout=timeout_sec,
            env=env,
        )
        LOG_PATH.write_text(proc.stdout + "\n--- STDERR ---\n" + proc.stderr, encoding="utf-8")
        return {
            "attempted": True,
            "returncode": proc.returncode,
            "timed_out": False,
            "log": rel(LOG_PATH),
            "prediction_pkl": rel(PRED_PKL),
            "stderr_tail": proc.stderr[-4000:],
            **count_predictions(PRED_PKL),
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        LOG_PATH.write_text(stdout + "\n--- STDERR ---\n" + stderr, encoding="utf-8")
        return {
            "attempted": True,
            "returncode": "timeout",
            "timed_out": True,
            "log": rel(LOG_PATH),
            "prediction_pkl": rel(PRED_PKL),
            "stderr_tail": f"timeout_after_{timeout_sec}s",
            **count_predictions(PRED_PKL),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conda-env", default="calibguard-mv2d")
    parser.add_argument("--timeout-sec", type=int, default=240)
    parser.add_argument("--probe-only", action="store_true", help="Only write dependency/runtime readiness, do not launch MV2D inference.")
    args = parser.parse_args()

    RUNTIME.mkdir(parents=True, exist_ok=True)
    prepare = load_prepare_summary()
    env_probe = conda_python_probe(args.conda_env)
    missing = [name for name in REQUIRED_PACKAGES if env_probe.get(name) == "missing"]
    local_env = {name: local_package_version(name) for name in REQUIRED_PACKAGES}
    prerequisites_ok = bool(
        prepare["prepare_ready_for_inference"]
        and prepare["prepare_forbidden_key_pass"]
        and prepare["prepare_rows"] > 0
        and INFO_PKL.exists()
        and COCO_JSON.exists()
        and CONFIG_PY.exists()
        and MV2D_ROOT.exists()
        and MV2D_CKPT.exists()
        and not missing
    )
    runtime: dict[str, Any] = {
        "attempted": False,
        "skipped_reason": "probe_only" if args.probe_only else "",
    }
    if prerequisites_ok and not args.probe_only:
        runtime = run_inference(args.conda_env, args.timeout_sec)
    elif not prerequisites_ok:
        runtime["skipped_reason"] = "prerequisites_not_met"

    completed = bool(
        runtime.get("attempted")
        and runtime.get("returncode") == 0
        and runtime.get("prediction_exists")
        and runtime.get("parseable")
        and int(runtime.get("prediction_count") or 0) == prepare["prepare_rows"]
    )
    blocker = ""
    if not prerequisites_ok:
        blocker = "mv2d_tiny_runtime_prerequisites_not_met"
    elif args.probe_only:
        blocker = "mv2d_tiny_runtime_not_attempted_probe_only"
    elif not completed:
        blocker = "mv2d_tiny_inference_not_completed_or_not_parseable"

    report = {
        "schema_version": "calibneed.mv2d_current_t0_tiny_runtime_probe.v1",
        "protocol_version": "v1.8",
        "status": "runtime_probe_completed" if completed else "runtime_probe_blocked",
        "online_boundary": {
            "diagnostic_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "prepare": prepare,
        "mv2d": {
            "repo": str(MV2D_ROOT),
            "checkpoint": str(MV2D_CKPT),
            "config": str(CONFIG_PY),
            "repo_exists": MV2D_ROOT.exists(),
            "checkpoint_exists": MV2D_CKPT.exists(),
        },
        "environment": {
            "conda_env": args.conda_env,
            "conda_probe": env_probe,
            "local_python_runtime": local_env,
            "missing_required_packages_in_conda_env": missing,
        },
        "runtime": runtime,
        "decision": {
            "prerequisites_ok": prerequisites_ok,
            "runtime_completed": completed,
            "evidence_status": "diagnostic_only_not_gate_evidence",
            "blocker": blocker,
            "next_step": (
                "Parse MV2D predictions into the detector-cache schema and run leakage audit."
                if completed
                else "Keep MV2D as a runtime diagnostic blocker; do not use it as detector evidence."
            ),
        },
        "outputs": {
            "report": rel(REPORT_JSON),
            "audit_md": rel(AUDIT_MD),
            "runtime_log": rel(LOG_PATH),
            "prediction_pkl": rel(PRED_PKL),
        },
    }
    write_json(REPORT_JSON, report)
    AUDIT_MD.write_text(
        "\n".join(
            [
                "# MV2D Current-T0 Tiny Runtime Probe",
                "",
                f"- status: `{report['status']}`",
                f"- prerequisites ok: `{prerequisites_ok}`",
                f"- runtime completed: `{completed}`",
                f"- blocker: `{blocker or 'none'}`",
                f"- conda env: `{args.conda_env}`",
                f"- prediction exists: `{runtime.get('prediction_exists', False)}`",
                "",
                "Boundary: diagnostic-only. This probe does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "completed": completed, "blocker": blocker}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
