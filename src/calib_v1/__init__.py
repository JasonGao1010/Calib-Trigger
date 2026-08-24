"""Camera–LiDAR calibration-trigger research interfaces."""

from .decision import Decision, ThresholdTrigger
from .evidence import FeatureSpec, validate_features
from .geometry import apply_camera_perturbation, camera_perturbation

__all__ = [
    "Decision",
    "FeatureSpec",
    "ThresholdTrigger",
    "apply_camera_perturbation",
    "camera_perturbation",
    "validate_features",
]
