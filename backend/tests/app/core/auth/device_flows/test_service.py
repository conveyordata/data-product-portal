from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.core.auth.device_flows.model import DeviceFlow as DeviceFlowModel
from app.core.auth.device_flows.schema import DeviceFlowStatus
from app.core.auth.device_flows.service import DeviceFlowService, utc_now
from tests.factories import DeviceFlowFactory
from tests.session_util import row_lock_modes


def _lock_modes(session, device):
    return row_lock_modes(session, DeviceFlowModel.__table__, device.device_code)


def test_allow_device_flow__locks_the_device_flow(session):
    device = DeviceFlowFactory(
        status=DeviceFlowStatus.DENIED, max_expiry=utc_now() + timedelta(1)
    )
    with pytest.raises(HTTPException):
        DeviceFlowService.allow_device_flow(device.device_code, session, MagicMock())

    assert "For Update" in _lock_modes(session, device)


def test_deny_device_flow__locks_the_device_flow(session):
    device = DeviceFlowFactory(
        status=DeviceFlowStatus.AUTHORIZED, max_expiry=utc_now() + timedelta(1)
    )
    with pytest.raises(HTTPException):
        DeviceFlowService.deny_device_flow(device.device_code, session)

    assert "For Update" in _lock_modes(session, device)


def test_process_authz_code_callback__locks_the_device_flow(session):
    device = DeviceFlowFactory(
        authz_state="test",
        status=DeviceFlowStatus.DENIED,
        max_expiry=utc_now() + timedelta(1),
    )
    with pytest.raises(HTTPException):
        DeviceFlowService().process_authz_code_callback("code", "test", session)

    assert "For Update" in _lock_modes(session, device)
