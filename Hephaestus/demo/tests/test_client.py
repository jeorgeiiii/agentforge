"""The demo API client never repeats what it sent - a saved key must not end up in an error or a log."""

import httpx
import pytest

from demo.medical_office.client import Api, SetupError

KEY = "sk-ant-NEVER-SHOW-ME-123"


def _api(status, detail):
    def handler(request):
        return httpx.Response(status, json={"detail": detail})
    return Api(httpx.Client(transport=httpx.MockTransport(handler), base_url="http://api"), token="t")


def test_a_validation_error_never_echoes_the_request():
    detail = [{"loc": ["body", "data", "api_key"], "msg": "bad value", "input": {"api_key": KEY}}]
    with pytest.raises(SetupError) as error:
        _api(422, detail).call("POST", "/credentials", {"name": "Claude", "data": {"api_key": KEY}})
    assert KEY not in str(error.value) and "bad value" in str(error.value)


def test_credential_errors_show_no_detail_at_all():
    with pytest.raises(SetupError) as error:
        _api(400, f"cannot store {KEY}").call("PATCH", "/credentials/3", {"data": {"api_key": KEY}})
    assert KEY not in str(error.value)
