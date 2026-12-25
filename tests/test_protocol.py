import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from geometry import (
    build_t0_cam2lidar,
    cam2lidar_to_lidar2cam,
    lidar2cam_to_cam2lidar,
)
from perturb import LEVELS, sample_delta
from evidence import ego_features
from calibrate import crop_and_resize
from detect import select_samples
from detection import forbidden_label_keys, strip_labels
from label import match_boxes, paired_rank_biserial
from splits import partition_scenes, scene_split


def test_scene_split_does_not_depend_on_labels() -> None:
    frame = pd.DataFrame(
        {
            "scene_id": [f"scene-{index}" for index in range(40) for _ in range(2)],
            "label": ["+", "-"] * 40,
        }
    )
    before = partition_scenes(frame["scene_id"])
    frame["label"] = np.random.default_rng(9).permutation(frame["label"])
    after = partition_scenes(frame["scene_id"])
    assert before == after
    assert before["train"].isdisjoint(before["dev"])
    assert before["train"].isdisjoint(before["test"])
    assert before["dev"].isdisjoint(before["test"])


def test_every_stage_uses_the_same_scene_split() -> None:
    scene_id = "0053e9c440a94c1b84bd9c4223efc4b0"
    assert scene_split(scene_id) in {"train", "dev", "test"}


def test_perturbations_cover_both_directions() -> None:
    rng = random.Random(42)
    values = [sample_delta(rng, "medium")["yaw_deg"] for _ in range(100)]
    assert min(values) < 0 < max(values)
    lo, hi = LEVELS["medium"]["rot_deg"]
    assert all(lo <= abs(value) <= hi for value in values)


def test_ego_motion_converts_nuscenes_timestamps_to_seconds() -> None:
    previous = {
        "timestamp": 1_000_000,
        "car_from_global": np.eye(4),
    }
    current_pose = np.eye(4)
    current_pose[0, 3] = -5.0
    current = {
        "timestamp": 2_000_000,
        "car_from_global": current_pose,
    }

    features = ego_features(current, previous)

    assert features["ego_speed_past"] == 5.0


def test_labelgen_image_preprocessing_converts_rgb_to_bgr_once() -> None:
    rgb = np.zeros((2, 4, 3), dtype=np.uint8)
    rgb[:, :, 0] = 255
    intrinsics = np.array([[4.0, 0.0, 2.0], [0.0, 4.0, 1.0], [0.0, 0.0, 1.0]])

    image, _ = crop_and_resize(rgb, (2, 2), intrinsics)

    assert np.all(image[:, :, 0] == 0)
    assert np.all(image[:, :, 2] == 255)


def test_extrinsic_conversions_round_trip() -> None:
    reference = np.eye(4)
    reference[:3, 3] = [1.2, -0.4, 0.8]
    current = build_t0_cam2lidar(reference, (0.2, -0.3, 0.4), (2.0, -3.0, 4.0))

    recovered = lidar2cam_to_cam2lidar(cam2lidar_to_lidar2cam(current))

    assert np.allclose(recovered, current)


def test_box_matching_respects_class_and_iou() -> None:
    boxes = np.array([[0.0, 0.0, 0.0, 4.0, 2.0, 2.0, 0.0]])
    matches, missed = match_boxes(
        boxes,
        np.array(["car"]),
        boxes.copy(),
        np.array(["car"]),
    )
    wrong_class_matches, wrong_class_missed = match_boxes(
        boxes,
        np.array(["car"]),
        boxes.copy(),
        np.array(["truck"]),
    )

    assert matches[0]["iou"] == 1.0
    assert missed == []
    assert wrong_class_matches == []
    assert wrong_class_missed == [0]


def test_paired_effect_uses_within_object_differences() -> None:
    assert paired_rank_biserial(np.array([1.0, 2.0, 3.0])) == 1.0
    assert paired_rank_biserial(np.array([-1.0, -2.0, -3.0])) == -1.0
    assert paired_rank_biserial(np.zeros(3)) == 0.0


def test_detection_sampling_balances_split_and_condition() -> None:
    manifest = []
    sample_to_scene = {}
    for split in ("train", "dev", "test"):
        for level in ("nominal", "mild", "medium", "severe"):
            for scene_index in range(3):
                scene = f"{split}-{level}-{scene_index}"
                manifest.append({"scene_id": scene, "split": split, "level": level})
                for frame_index in range(4):
                    sample_to_scene[f"{scene}-{frame_index}"] = scene

    selected = select_samples(manifest, sample_to_scene, set(sample_to_scene), 24)
    strata = pd.DataFrame(selected).groupby(["split", "level"]).size()

    assert len(selected) == 24
    assert set(strata) == {2}
    assert pd.DataFrame(selected).groupby("scene_id").size().max() <= 3


def test_online_info_strips_annotation_fields_without_mutating_source() -> None:
    source = {"token": "sample", "gt_boxes": [[1, 2, 3]], "gt_names": ["car"], "cams": {}}
    clean = strip_labels(source)

    assert forbidden_label_keys(clean) == []
    assert clean["token"] == "sample"
    assert "gt_boxes" in source


def test_scene_strata_and_offline_labels_are_never_model_inputs():
    from observe import feature_groups

    frame = pd.DataFrame(columns=[
        "sample_token", "scene_id", "split", "label", "ctx_is_parking", "roll_deg",
        "Tb_lidar_to_camera", "calib_t0_trans_norm", "det_score_mean", "tmp_det_score_mean_drift",
    ])
    groups = feature_groups(frame)
    expected = {"calib_t0_trans_norm", "det_score_mean", "tmp_det_score_mean_drift"}
    assert set(groups["all"]) == expected
    assert all(set(columns) <= expected for columns in groups.values())


def test_temporal_evidence_uses_only_the_current_scene_prefix():
    from evidence import temporal_features

    sample = pd.DataFrame({
        "sample_token": ["b", "c", "a", "d"],
        "scene_id": ["first", "first", "first", "second"],
        "scene_idx": [1, 2, 0, 0],
        "value": [3.0, 100., 1.0, 20.0],
    })
    windows = temporal_features(sample, "value").set_index("sample_token")
    assert windows.loc["b", "tmp_value_drift"] == 2
    assert windows.loc["b", "tmp_value_trend"] == 1
    assert windows.loc["d", "tmp_value_drift"] == 0
    assert (windows.window_end_scene_idx == windows.scene_idx).all()
