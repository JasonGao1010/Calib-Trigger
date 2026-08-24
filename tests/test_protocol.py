import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from calibneed_geometry import (
    build_t0_cam2lidar,
    cam2lidar_to_lidar2cam,
    lidar2cam_to_cam2lidar,
)
from generate_perturb_manifest import LEVELS, sample_delta
from materialize_evid_b import ego_features
from run_labelgen_full import crop_and_resize
from run_obs_smoke import choose_scene_split
from run_perbox_labels import match_boxes


def test_scene_split_does_not_depend_on_labels() -> None:
    frame = pd.DataFrame(
        {
            "scene_id": [f"scene-{index}" for index in range(40) for _ in range(2)],
            "label": ["+", "-"] * 40,
        }
    )
    before = choose_scene_split(frame)
    frame["label"] = np.random.default_rng(9).permutation(frame["label"])
    after = choose_scene_split(frame)
    assert before == after
    assert before[0].isdisjoint(before[1])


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
