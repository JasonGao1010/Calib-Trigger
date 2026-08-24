import numpy as np
import pytest

from calib_v1.geometry import apply_camera_perturbation, camera_perturbation


def test_zero_perturbation_is_identity() -> None:
    assert np.allclose(camera_perturbation((0, 0, 0), (0, 0, 0)), np.eye(4))


def test_camera_frame_perturbation_is_right_multiplied() -> None:
    reference = camera_perturbation((0, 0, 90), (1, 0, 0))
    observed = apply_camera_perturbation(reference, (0, 0, 0), (1, 0, 0))
    assert np.allclose(observed[:3, 3], [1, 1, 0], atol=1e-7)


def test_invalid_reference_is_rejected() -> None:
    invalid = np.eye(4)
    invalid[0, 0] = 2
    with pytest.raises(ValueError, match="orthonormal"):
        apply_camera_perturbation(invalid, (0, 0, 0), (0, 0, 0))
