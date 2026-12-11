import pytest

from fluorcam_camera.grab import sdk_available
from fluorcam_camera.playerone_sdk import SdkMissingError, load_library


def test_load_missing_lib_raises():
    with pytest.raises(SdkMissingError):
        load_library("/no/such/libPlayerOneCamera.so")


def test_sdk_available_false_for_missing():
    assert sdk_available("/no/such/libPlayerOneCamera.so") is False
