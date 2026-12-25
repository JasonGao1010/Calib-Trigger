"""Read nuScenes identities without loading annotations or detector inputs."""

from __future__ import annotations

import json
from pathlib import Path

from paths import NUSCENES_ROOT


class SceneIndex:
    """Preserve the file order for backend lookup and the linked order for time windows."""

    def __init__(self, root: Path = NUSCENES_ROOT) -> None:
        meta = root / "v1.0-trainval"
        self.scenes = json.loads((meta / "scene.json").read_text(encoding="utf-8"))
        samples = json.loads((meta / "sample.json").read_text(encoding="utf-8"))
        by_token = {row["token"]: row for row in samples}
        if len(by_token) != len(samples):
            raise ValueError("duplicate nuScenes sample token")
        self.sample_index = {token: i for i, token in enumerate(by_token)}
        self.order: dict[str, tuple[str, int]] = {}
        visited = set()
        for scene in self.scenes:
            scene_id = scene["token"]
            if not scene_id or scene_id in visited:
                raise ValueError("empty or duplicate nuScenes scene token")
            visited.add(scene_id)
            token = scene["first_sample_token"]
            previous = ""
            index = 0
            while token:
                if token in self.order or token not in by_token:
                    raise ValueError(f"repeated or missing sample in scene {scene_id}")
                row = by_token[token]
                if row["scene_token"] != scene_id or row["prev"] != previous:
                    raise ValueError(f"inconsistent sample chain in scene {scene_id}")
                self.order[token] = (scene_id, index)
                previous, token = token, row["next"]
                index += 1
            if index != scene["nbr_samples"] or previous != scene["last_sample_token"]:
                raise ValueError(f"scene length or last sample disagrees for {scene_id}")
        if self.order.keys() != by_token.keys():
            raise ValueError("nuScenes sample table contains unlinked records")

    def sample_scenes(self) -> dict[str, str]:
        return {token: value[0] for token, value in self.order.items()}
