import pytest

from calib_v1 import Decision, FeatureSpec, ThresholdTrigger, validate_features


def test_valid_runtime_contract_and_decision() -> None:
    values = {"projection_in_image_ratio": 0.4}
    specs = [FeatureSpec("projection_in_image_ratio", "current_projection")]
    validate_features(values, specs)
    assert ThresholdTrigger("projection_in_image_ratio", 0.5).decide(values) is Decision.TRIGGER


@pytest.mark.parametrize(
    ("name", "source"),
    [
        ("post_calibration_gain", "current_projection"),
        ("projection_score", "post_calibration_outcome"),
        ("oracle_rank", "runtime_metadata"),
    ],
)
def test_forbidden_evidence_is_rejected(name: str, source: str) -> None:
    with pytest.raises(ValueError):
        validate_features({name: 1.0}, [FeatureSpec(name, source)])


def test_contract_rejects_undeclared_values() -> None:
    with pytest.raises(ValueError, match="extra"):
        validate_features({"score": 1.0, "hidden": 2.0}, [FeatureSpec("score", "runtime_metadata")])
