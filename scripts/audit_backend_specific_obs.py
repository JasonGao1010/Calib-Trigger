#!/usr/bin/env python3
"""Backend-specific observability diagnostics using materialized Evid-B features."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / "out" / "evid"
OBS = ROOT / "out" / "obs"
OBS.mkdir(parents=True, exist_ok=True)
X_CSV = EVID / "x.csv"
BEV_LABELS = ROOT / "out" / "labelgen" / "perbox_labels.csv"
I2P_LABELS = ROOT / "out" / "labelgen" / "i2p_perbox_labels.csv"
LABEL_AUDIT = ROOT / "out" / "labelgen" / "label_audit.json"
BACKEND_INSTABILITY = ROOT / "out" / "labelgen" / "backend_instability_label_noise_audit.json"
OUT_JSON = OBS / "backend_specific_obs_diagnostic.json"
OUT_MD = OBS / "backend_specific_obs_diagnostic.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def feature_groups(columns: list[str]) -> dict[str, list[str]]:
    groups = {
        "NoCalib_Static": [c for c in columns if c.startswith(("geo_", "det_", "img_", "lidar_", "ego_", "ctx_", "cross_"))],
        "NoCalib_StaticTemporal": [c for c in columns if c.startswith(("geo_", "det_", "img_", "lidar_", "ego_", "ctx_", "cross_", "tmp_"))],
        "CalibOnly": [c for c in columns if c.startswith("calib_")],
        "All_GTFree": [c for c in columns if c not in {"sample_token", "scene_id", "scene_idx", "split"}],
    }
    return {k: v for k, v in groups.items() if v}


def eval_model(kind: str, x_train: np.ndarray, y_train: np.ndarray, x_eval: np.ndarray, y_eval: np.ndarray) -> dict[str, Any]:
    if len(np.unique(y_train)) < 2 or len(np.unique(y_eval)) < 2 or int(y_train.sum()) < 3 or int(y_eval.sum()) < 3:
        return {
            "auc": None,
            "ap": None,
            "n_train_pos": int(y_train.sum()),
            "n_eval_pos": int(y_eval.sum()),
        }
    if kind == "linear":
        scaler = StandardScaler()
        x_train = scaler.fit_transform(x_train)
        x_eval = scaler.transform(x_eval)
        model = LogisticRegression(max_iter=2000, class_weight="balanced", random_state=42)
    else:
        model = ExtraTreesClassifier(n_estimators=500, class_weight="balanced", min_samples_leaf=2, random_state=42)
    model.fit(x_train, y_train)
    prob = model.predict_proba(x_eval)[:, 1]
    return {
        "auc": round(float(roc_auc_score(y_eval, prob)), 4),
        "ap": round(float(average_precision_score(y_eval, prob)), 4),
        "n_train_pos": int(y_train.sum()),
        "n_eval_pos": int(y_eval.sum()),
    }


def eval_task(df: pd.DataFrame, cols: list[str], target: pd.Series, valid: pd.Series) -> dict[str, Any]:
    sub = df.loc[valid].copy().reset_index(drop=True)
    y = target.loc[valid].to_numpy(dtype=int)
    train = sub["split"].eq("train").to_numpy()
    dev = sub["split"].eq("dev").to_numpy()
    test = sub["split"].eq("test").to_numpy()
    x = sub[cols].to_numpy(dtype=float)
    return {
        "dev": {
            "linear": eval_model("linear", x[train], y[train], x[dev], y[dev]),
            "extra_trees": eval_model("extra_trees", x[train], y[train], x[dev], y[dev]),
        },
        "test_audit_only": {
            "linear": eval_model("linear", x[train], y[train], x[test], y[test]),
            "extra_trees": eval_model("extra_trees", x[train], y[train], x[test], y[test]),
        },
        "n_train": int(train.sum()),
        "n_dev": int(dev.sum()),
        "n_test": int(test.sum()),
    }


def backend_report(name: str, label_path: Path, x: pd.DataFrame, groups: dict[str, list[str]]) -> dict[str, Any]:
    labels = pd.read_csv(label_path)[["sample_token", "label"]]
    df = x.merge(labels, on="sample_token", how="inner")
    known = df["label"].isin(["+", "-", "0"])
    targets = {
        "benefit": ((df["label"] == "+") & known).astype(int),
        "risk": ((df["label"] == "-") & known).astype(int),
        "waste": ((df["label"] == "0") & known).astype(int),
        "unknown": (df["label"] == "U").astype(int),
    }
    valid_masks = {
        "benefit": known,
        "risk": known,
        "waste": known,
        "unknown": pd.Series(np.ones(len(df), dtype=bool), index=df.index),
    }
    tasks: dict[str, Any] = {}
    for task, target in targets.items():
        tasks[task] = {}
        for group_name, cols in groups.items():
            tasks[task][group_name] = eval_task(df, cols, target, valid_masks[task])
    label_counts = {str(k): int(v) for k, v in df["label"].value_counts().to_dict().items()}
    return {
        "label_file": str(label_path.relative_to(ROOT)),
        "n": int(len(df)),
        "label_counts": label_counts,
        "label_rates": {k: v / len(df) for k, v in label_counts.items()},
        "tasks": tasks,
    }


def best_metric(report: dict[str, Any], task: str, split_name: str = "dev", metric: str = "auc") -> dict[str, Any]:
    best = {"group": None, "model": None, "split": split_name, metric: None, "ap": None}
    for group, group_report in report["tasks"].get(task, {}).items():
        for model, values in group_report.get(split_name, {}).items():
            value = values.get(metric)
            if value is None:
                continue
            if best[metric] is None or value > best[metric]:
                best = {"group": group, "model": model, "split": split_name, metric: value, "ap": values.get("ap")}
    return best


def main() -> None:
    x = pd.read_csv(X_CSV)
    id_cols = {"sample_token", "scene_id", "scene_idx", "split"}
    groups = feature_groups([c for c in x.columns if c not in id_cols])
    reports = {
        "BEVCalib": backend_report("BEVCalib", BEV_LABELS, x, groups),
        "I2PNet": backend_report("I2PNet", I2P_LABELS, x, groups),
    }
    label_audit = read_json(LABEL_AUDIT)
    backend_instability = read_json(BACKEND_INSTABILITY)
    summary = {
        backend: {
            "best_dev_benefit_auc": best_metric(report, "benefit", "dev"),
            "best_dev_risk_auc": best_metric(report, "risk", "dev"),
            "best_dev_unknown_auc": best_metric(report, "unknown", "dev"),
            "best_test_audit_benefit_auc": best_metric(report, "benefit", "test_audit_only"),
            "best_test_audit_risk_auc": best_metric(report, "risk", "test_audit_only"),
        }
        for backend, report in reports.items()
    }
    report = {
        "schema_version": "calibneed.backend_specific_obs_diagnostic.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_label_distribution_blocked",
        "online_boundary": {
            "uses_materialized_gt_free_evid_b_features": True,
            "does_not_train_gate": True,
            "does_not_select_threshold": True,
            "does_not_report_method_success": True,
            "test_split_is_audit_only": True,
        },
        "feature_groups": {k: len(v) for k, v in groups.items()},
        "reports": reports,
        "summary": summary,
        "blocking_context": {
            "label_distribution_pass": bool(label_audit.get("distribution_pass")),
            "label_distribution_blockers": label_audit.get("blockers", []),
            "backend_decisive_agreement_rate": backend_instability.get("agreement", {}).get("decisive_union_agreement_rate"),
            "stable_decisive_counts": backend_instability.get("decisive_retention", {}).get("stable_decisive_counts"),
        },
        "diagnosis": [
            "Backend-specific observability remains diagnostic only because strict label distribution and decisive backend agreement are not sufficient for Gate.",
            "Any promising AUC/AP here can guide evidence design, but it cannot define thresholds or main results.",
            "The next protocol-safe step is to review discordant decisive labels or test alternate detector/backend diagnostics, not to train a unified trigger.",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Backend-Specific Obs Diagnostic",
        "",
        "- status: diagnostic_only_label_distribution_blocked",
        f"- feature groups: {report['feature_groups']}",
        f"- BEVCalib best dev benefit AUC: {summary['BEVCalib']['best_dev_benefit_auc']}",
        f"- BEVCalib best dev risk AUC: {summary['BEVCalib']['best_dev_risk_auc']}",
        f"- I2PNet best dev benefit AUC: {summary['I2PNet']['best_dev_benefit_auc']}",
        f"- I2PNet best dev risk AUC: {summary['I2PNet']['best_dev_risk_auc']}",
        f"- blocking context: {report['blocking_context']}",
        "",
        "## Diagnosis",
        "",
    ]
    lines.extend(f"- {item}" for item in report["diagnosis"])
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": report["status"], "summary": summary, "blocking_context": report["blocking_context"]}, indent=2))


if __name__ == "__main__":
    main()
