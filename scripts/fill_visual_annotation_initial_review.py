#!/usr/bin/env python3
"""Record a conservative initial visual review of discordant decisive panels."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
VIS = ROOT / "out" / "labelgen" / "discordant_decisive_visual_review"
TEMPLATE = VIS / "manual_annotation_template.csv"
OUT_CSV = VIS / "manual_annotation_initial_review.csv"
OUT_JSON = VIS / "manual_annotation_initial_review_report.json"
OUT_MD = VIS / "manual_annotation_initial_review.md"

# This table records visual inspection notes from the current review pass.
# It deliberately stays coarse and confidence-bounded.
ANNOTATIONS = {
    "panels/01_be71c94f.png": ("yes", "parked_or_construction", "medium", "urban construction scene with sparse decisive objects; I2P harmful call is not visually clean", "medium"),
    "panels/02_9c8f2def.png": ("yes", "parked_or_construction", "medium", "construction barriers and urban clutter; one backend harmful edge case", "medium"),
    "panels/03_581d89e6.png": ("yes", "empty_road", "weak", "mostly empty road and far objects; beneficial-vs-equivalent flip is plausible boundary noise", "medium"),
    "panels/04_00cf7906.png": ("yes", "empty_road", "weak", "quiet road with weak object support; beneficial-vs-equivalent looks boundary-like", "medium"),
    "panels/05_568df10a.png": ("yes", "empty_road", "weak", "empty road and vegetation; effect-threshold flip fits weak visual support", "medium"),
    "panels/06_050338e5.png": ("yes", "empty_road", "weak", "mostly empty road corridor; no strong visual reason for decisive beneficial effect", "medium"),
    "panels/07_511a16b4.png": ("yes", "curve_or_intersection", "weak", "curved road with vegetation and parked vehicle; low paired support makes label fragile", "medium"),
    "panels/08_1299fa61.png": ("yes", "curve_or_intersection", "weak", "curved road and vegetation dominate; harmful call appears visually weak", "medium"),
    "panels/09_48cea2dc.png": ("yes", "curve_or_intersection", "medium", "intersection with a single nearby car; low-power label remains fragile", "medium"),
    "panels/10_6c7de63e.png": ("yes", "occlusion_or_shadow", "weak", "tree shadow and roadside clutter; harmful-vs-unknown boundary is plausible", "medium"),
    "panels/11_261f6d2b.png": ("yes", "empty_road", "weak", "mostly empty lane with far scene content; beneficial-vs-unknown is fragile", "medium"),
    "panels/12_86958f43.png": ("yes", "parked_or_construction", "medium", "truck and roadside context present but not dense; beneficial-vs-unknown remains boundary-like", "medium"),
    "panels/13_a3015f7b.png": ("yes", "empty_road", "weak", "wide empty road with vegetation; little strong per-box support", "medium"),
    "panels/14_6b506fcb.png": ("yes", "small_or_far_objects", "medium", "bus/far object support exists but is sparse; low-power beneficial call is fragile", "medium"),
    "panels/15_35eb563d.png": ("yes", "occlusion_or_shadow", "weak", "tree shadow and far objects dominate; harmful-vs-unknown looks scene-boundary fragile", "medium"),
    "panels/16_96dbf7de.png": ("yes", "empty_road", "weak", "quiet road with limited object content; harmful-vs-unknown remains uncertain", "medium"),
    "panels/17_f6755e33.png": ("yes", "parked_or_construction", "medium", "parked vehicles and roadside clutter; beneficial-vs-unknown could depend on backend matching", "medium"),
    "panels/18_f00ff0e1.png": ("yes", "empty_road", "weak", "empty street corridor; beneficial signal is not visually obvious", "medium"),
    "panels/19_49fadbef.png": ("yes", "empty_road", "weak", "mostly empty shaded road; harmful-vs-unknown likely boundary instability", "medium"),
    "panels/20_17d6152b.png": ("yes", "empty_road", "weak", "tree-lined road with sparse objects; harmful call is not visually clean", "medium"),
    "panels/21_9234bbf8.png": ("yes", "empty_road", "weak", "urban corridor with weak object support; beneficial-vs-unknown remains fragile", "medium"),
    "panels/22_da7a639a.png": ("yes", "parked_or_construction", "medium", "near vehicle and construction-like curb context; beneficial-vs-unknown depends on local matching", "medium"),
    "panels/23_020154f4.png": ("yes", "curve_or_intersection", "weak", "opposite-direction case on shaded curved road with weak/far objects; not a clean semantic contradiction", "medium"),
    "panels/24_d8251bbc.png": ("yes", "parked_or_construction", "medium", "opposite-direction case with parked vehicles, pedestrians, shadows; not visually clean high-confidence opposite effect", "medium"),
    "panels/25_247c70b9.png": ("yes", "small_or_far_objects", "medium", "side-facing building scene with sparse moving objects; threshold fragility is plausible", "medium"),
    "panels/26_883f8d77.png": ("yes", "empty_road", "weak", "open tree-lined road with far vehicles; beneficial-vs-equivalent is boundary-like", "medium"),
    "panels/27_5041ca2a.png": ("yes", "parked_or_construction", "medium", "urban construction/parking context; harmful threshold case remains fragile", "medium"),
    "panels/28_d3dece03.png": ("yes", "empty_road", "weak", "mostly empty narrow street; harmful-vs-equivalent not visually decisive", "medium"),
    "panels/29_aa44087d.png": ("yes", "parked_or_construction", "medium", "downtown road with construction barriers and parked/near vehicles; threshold harm plausible but not clean", "medium"),
    "panels/30_f8eae9f2.png": ("yes", "empty_road", "weak", "tree-lined open road with weak object support; beneficial threshold case is fragile", "medium"),
    "panels/31_ab67269e.png": ("yes", "parked_or_construction", "medium", "driveway/parking scene with posts and signs; beneficial-vs-equivalent may hinge on local matching", "medium"),
    "panels/32_ec3eabae.png": ("yes", "parked_or_construction", "medium", "parking/curb scene with sparse objects; threshold beneficial call remains fragile", "medium"),
    "panels/33_24684b9c.png": ("yes", "curve_or_intersection", "weak", "curved shaded road and far car; two-of-three beneficial looks boundary-like", "medium"),
    "panels/34_473f9f70.png": ("yes", "empty_road", "weak", "quiet road with little object support; two-of-three beneficial is fragile", "medium"),
    "panels/35_c990d768.png": ("yes", "empty_road", "weak", "open road corridor with sparse vehicles; beneficial-vs-equivalent likely statistical boundary", "medium"),
    "panels/36_2c5a6350.png": ("yes", "parked_or_construction", "medium", "vehicle/gate environment with local clutter; harmful-vs-equivalent could hinge on matching", "medium"),
    "panels/37_75d9b7ca.png": ("yes", "empty_road", "weak", "tree-lined empty road; harmful two-of-three is not visually clean", "medium"),
    "panels/38_a151f7b0.png": ("yes", "empty_road", "weak", "open road and vegetation with far objects; beneficial two-of-three is fragile", "medium"),
    "panels/39_4ea2156b.png": ("yes", "empty_road", "weak", "long straight road with far scene content; beneficial-vs-equivalent likely boundary noise", "medium"),
    "panels/40_cd908fdc.png": ("yes", "parked_or_construction", "medium", "gate/parking scene with vehicle and trees; harmful-vs-equivalent depends on local object support", "medium"),
}


def main() -> None:
    df = pd.read_csv(TEMPLATE).fillna("")
    missing = sorted(set(df["panel"]) - set(ANNOTATIONS))
    extra = sorted(set(ANNOTATIONS) - set(df["panel"]))
    if missing or extra:
        raise RuntimeError(f"annotation mismatch: missing={missing}, extra={extra}")

    for idx, row in df.iterrows():
        projection, condition, support, explanation, confidence = ANNOTATIONS[str(row["panel"])]
        df.at[idx, "projection_plausible"] = projection
        df.at[idx, "dominant_visual_condition"] = condition
        df.at[idx, "object_support_strength"] = support
        df.at[idx, "manual_label_instability_explanation"] = explanation
        df.at[idx, "reviewer_confidence"] = confidence
        df.at[idx, "review_notes"] = "initial Codex visual review; requires independent human confirmation before any stronger claim"

    df.to_csv(OUT_CSV, index=False)

    report = {
        "schema_version": "calibneed.discordant_visual_annotation_initial_review.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_initial_visual_annotation",
        "online_boundary": {
            "offline_manual_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "input_template": str(TEMPLATE.relative_to(ROOT)),
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": int(len(df)),
        "projection_plausible_counts": df["projection_plausible"].value_counts().to_dict(),
        "dominant_visual_condition_counts": df["dominant_visual_condition"].value_counts().to_dict(),
        "object_support_strength_counts": df["object_support_strength"].value_counts().to_dict(),
        "reviewer_confidence_counts": df["reviewer_confidence"].value_counts().to_dict(),
        "interpretation": [
            "All reviewed panels had plausible current-T0 projection at this coarse visual level.",
            "Weak object support dominates the initial review, with parked/construction and curve/intersection scenes also recurring.",
            "This supports boundary/scene-fragility diagnosis only; it is not evidence that labels are fixed or that Gate can start.",
        ],
        "next_step": "Independent human confirmation or an alternate detector/backend diagnostic is needed before making a stronger visual-cause claim.",
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Initial Visual Annotation Review",
                "",
                f"- status: `{report['status']}`",
                f"- rows: `{report['n_rows']}`",
                f"- projection plausible counts: `{report['projection_plausible_counts']}`",
                f"- dominant visual condition counts: `{report['dominant_visual_condition_counts']}`",
                f"- object support counts: `{report['object_support_strength_counts']}`",
                "",
                "Boundary: diagnostic-only initial visual annotation. It does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.",
                "",
                "Interpretation: weak object support and difficult scene conditions recur across the packet. This supports the boundary/scene-fragility diagnosis only and still needs independent human confirmation or alternate detector/backend diagnostics.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "n_rows": report["n_rows"]}, indent=2))


if __name__ == "__main__":
    main()
