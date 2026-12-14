import asyncio
import json
import logging
from base64 import b64encode
from functools import partial
from unittest.mock import patch

import httpx
import pytest
from fastapi import status

from app.core.webhooks.v2 import call_v2_webhook
from tests.conftest import webhook_v2_config

_WEBHOOK_HOST = "orchestrator.example"
_WEBHOOK_PASSWORD = "fake_webhook_password_for_log_test"
_WEBHOOK_URL = f"https://port%61l:{_WEBHOOK_PASSWORD}@{_WEBHOOK_HOST}/webhook"


class TestCallV2Webhook:
    def test_call_v2_webhook__posts_cloudevents_envelope_with_basic_auth(self) -> None:
        requests: list[httpx.Request] = []

        def receive(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(status.HTTP_200_OK)

        client_factory = partial(
            httpx.AsyncClient, transport=httpx.MockTransport(receive)
        )
        with (
            webhook_v2_config(_WEBHOOK_URL),
            patch("httpx.AsyncClient", new=client_factory),
        ):
            asyncio.run(
                call_v2_webhook("data_product.created", {"data_product": {"id": "abc"}})
            )

        (request,) = requests
        credentials = b64encode(f"portal:{_WEBHOOK_PASSWORD}".encode()).decode("ascii")
        assert request.url == f"https://{_WEBHOOK_HOST}/webhook"
        assert request.headers["Authorization"] == f"Basic {credentials}"
        body = json.loads(request.content)
        assert body["specversion"] == "1.0"
        assert body["type"] == "data_product.created"
        assert body["source"] == "data-product-portal"
        assert "id" in body
        assert "time" in body
        assert body["data"] == {"data_product": {"id": "abc"}}

    @pytest.mark.parametrize(
        ("status_code", "error_type"),
        [
            (status.HTTP_503_SERVICE_UNAVAILABLE, "HTTPStatusError"),
            (None, "ConnectError"),
        ],
        ids=["http_error", "transport_error"],
    )
    def test_call_v2_webhook__logs_safe_failure_details(
        self, caplog: pytest.LogCaptureFixture, status_code: int | None, error_type: str
    ) -> None:
        def receive(request: httpx.Request) -> httpx.Response:
            if status_code is None:
                raise httpx.ConnectError(
                    f"Failed to connect to {_WEBHOOK_URL}", request=request
                )
            return httpx.Response(status_code)

        client_factory = partial(
            httpx.AsyncClient, transport=httpx.MockTransport(receive)
        )
        with (
            webhook_v2_config(_WEBHOOK_URL),
            patch("httpx.AsyncClient", new=client_factory),
            caplog.at_level(logging.INFO, logger="httpx"),
        ):
            asyncio.run(call_v2_webhook("data_product.created", {}))

        assert _WEBHOOK_PASSWORD not in caplog.text
        (failure,) = [
            record
            for record in caplog.records
            if record.getMessage().startswith("v2 webhook failed:")
        ]
        message = failure.getMessage()
        assert _WEBHOOK_HOST in message
        assert error_type in message
        if status_code is not None:
            assert f"status={status_code}" in message
        assert "/webhook" not in message
        assert failure.exc_info is None

    def test_does_nothing_when_url_not_configured(self):
        """call_v2_webhook is a no-op when WEBHOOK_V2_URL is None."""
        with webhook_v2_config(url=None), patch("httpx.AsyncClient") as mock_cls:
            asyncio.run(call_v2_webhook("data_product.created", {}))
            mock_cls.assert_not_called()
