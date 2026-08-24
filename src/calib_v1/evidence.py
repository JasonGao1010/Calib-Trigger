"""Runtime information contracts for a pre-calibration trigger."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


ALLOWED_SOURCES = {
    "current_extrinsic",
    "current_image",
    "current_lidar",
    "current_projection",
    "current_detector_output",
    "past_sensor_history",
    "runtime_metadata",
}

FORBIDDEN_NAME_PARTS = {
    "ground_truth",
    "label",
    "oracle",
    "future",
    "post_calibration",
    "calibration_output",
}


@dataclass(frozen=True)
class FeatureSpec:
    """Declared provenance for one executable trigger feature."""

    name: str
    source: str

    def validate(self) -> None:
        normalized = self.name.lower()
        if self.source not in ALLOWED_SOURCES:
            raise ValueError(f"feature {self.name!r} has forbidden source {self.source!r}")
        if any(part in normalized for part in FORBIDDEN_NAME_PARTS):
            raise ValueError(f"feature {self.name!r} crosses the runtime boundary")


def validate_features(
    values: Mapping[str, float], specifications: list[FeatureSpec]
) -> None:
    """Require a one-to-one, finite, pre-calibration feature contract."""
    names = [spec.name for spec in specifications]
    if len(names) != len(set(names)):
        raise ValueError("feature specifications contain duplicate names")
    if set(values) != set(names):
        missing = sorted(set(names) - set(values))
        extra = sorted(set(values) - set(names))
        raise ValueError(f"feature contract mismatch: missing={missing}, extra={extra}")
    for spec in specifications:
        spec.validate()
        value = float(values[spec.name])
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError(f"feature {spec.name!r} is not finite")
