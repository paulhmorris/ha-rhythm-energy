"""Tests for the config flow."""

import pytest

from custom_components.rhythm_energy.api import BASE_URL
from custom_components.rhythm_energy.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_PASSWORD
from homeassistant.data_entry_flow import FlowResultType

from .conftest import CREDENTIALS, CUSTOMER, mock_api


async def submit(hass, credentials=CREDENTIALS):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], credentials
    )


async def test_creates_entry(hass, aioclient_mock) -> None:
    mock_api(aioclient_mock, [])
    result = await submit(hass)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == CREDENTIALS
    assert result["result"].unique_id == "42"


@pytest.mark.parametrize(
    ("status", "error"), [(401, "invalid_auth"), (503, "cannot_connect")]
)
async def test_errors(hass, aioclient_mock, status, error) -> None:
    aioclient_mock.post(f"{BASE_URL}/authn/login", status=status)
    result = await submit(hass)
    assert result["errors"] == {"base": error}


async def test_already_configured(hass, entry, aioclient_mock) -> None:
    mock_api(aioclient_mock, [])
    result = await submit(hass)
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("customer_id", "reason", "password"),
    [("42", "reauth_successful", "new"), ("7", "wrong_account", "test-password")],
)
async def test_reauth(
    hass, entry, aioclient_mock, customer_id, reason, password
) -> None:
    mock_api(aioclient_mock, [])
    if customer_id != CUSTOMER["id"]:
        aioclient_mock.clear_requests()
        aioclient_mock.post(f"{BASE_URL}/authn/login", json={})
        aioclient_mock.get(
            f"{BASE_URL}/customers/me", json={"id": customer_id, "premises": []}
        )
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**CREDENTIALS, CONF_PASSWORD: "new"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == reason
    assert entry.data[CONF_PASSWORD] == password
