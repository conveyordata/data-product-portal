from uuid import uuid4

import pytest
from fastapi import HTTPException, status

from app.configuration.data_product_settings.service import DataProductSettingService


def test_set_value_for_product__unknown_setting_is_not_found(session):
    with pytest.raises(HTTPException) as error:
        DataProductSettingService(session).set_value_for_product(
            uuid4(), uuid4(), "value"
        )

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
