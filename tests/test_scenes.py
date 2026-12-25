import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from scenes import SceneIndex  # noqa: E402


def test_backend_order_and_chronology_are_distinct(tmp_path):
    meta = tmp_path / "v1.0-trainval"
    meta.mkdir()
    scenes = [{"token": "s", "first_sample_token": "a", "last_sample_token": "b", "nbr_samples": 2}]
    rows = [
        {"token": "b", "scene_token": "s", "prev": "a", "next": ""},
        {"token": "a", "scene_token": "s", "prev": "", "next": "b"},
    ]
    (meta / "scene.json").write_text(json.dumps(scenes))
    (meta / "sample.json").write_text(json.dumps(rows))
    data = SceneIndex(tmp_path)
    assert data.sample_index == {"b": 0, "a": 1}
    assert data.order == {"a": ("s", 0), "b": ("s", 1)}
    assert data.sample_scenes() == {"a": "s", "b": "s"}
    rows[0]["next"] = "a"
    (meta / "sample.json").write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="repeated"):
        SceneIndex(tmp_path)


def test_relative_roots_are_independent_of_launch_directory(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CALIBNEED_")}
    env.update(
        PYTHONPATH=str(ROOT / "scripts"),
        CALIBNEED_NUSCENES_ROOT="data/nuScenes",
        CALIBNEED_BACKEND_ROOT="models",
    )
    result = subprocess.check_output(
        [sys.executable, "-c", "import paths as p; print(p.NUSCENES_ROOT); print(p.OPENPCDET_ROOT)"],
        cwd=tmp_path,
        env=env,
        text=True,
    )
    assert result.splitlines() == [str(ROOT / "data/nuScenes"), str(ROOT / "models/OpenPCDet")]
