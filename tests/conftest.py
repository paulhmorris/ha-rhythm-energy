"""Shared fixtures."""

from datetime import datetime, timedelta

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rhythm_energy.api import BASE_URL
from custom_components.rhythm_energy.const import DOMAIN
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD

CREDENTIALS = {CONF_EMAIL: "user@example.com", CONF_PASSWORD: "test-password"}
TOKEN_URL = f"{BASE_URL}/authn/login-via-token?token=one-time%2Btoken"
CUSTOMER = {
    "id": "42",
    "premises": [{"id": "1001", "service_address": {"delivery_line_1": "1 Main St"}}],
}


def make_row(when: str, kwh: str = "1.00", generation: str = "0.00") -> dict:
    """Build an hourly row as the API returns it."""
    return {
        "datetime": when,
        "consumption_kwh": kwh,
        "consumption_rate": "0.1000",
        "consumption_cost": "0.10",
        "generation_kwh": generation,
        "generation_rate": "0.0500",
        "generation_earned": "0.00",
    }


def make_rows(first_day: str, days: int, **kwargs: str) -> list[dict]:
    """Build consecutive hourly rows."""
    start = datetime.fromisoformat(first_day)
    return [
        make_row((start + timedelta(hours=hour)).isoformat(), **kwargs)
        for hour in range(days * 24)
    ]


def mock_login(aioclient_mock) -> None:
    """Mock both login steps."""
    aioclient_mock.post(
        f"{BASE_URL}/authn/login", json={"login_via_token_url": TOKEN_URL}
    )
    aioclient_mock.get(TOKEN_URL, text="<html></html>")


def mock_api(aioclient_mock, rows: list[dict], bill_rows: list[dict] | None = None):
    """Mock a working account."""
    aioclient_mock.clear_requests()
    mock_login(aioclient_mock)
    aioclient_mock.get(f"{BASE_URL}/customers/me", json=CUSTOMER)
    aioclient_mock.get(
        f"{BASE_URL}/premises/1001/kwh-usage-summary",
        json={"one_year_data": rows, "bill_period_data": bill_rows or []},
    )


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """Load the integration, with the recorder it depends on."""


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    """Return a config entry added to hass."""
    config_entry = MockConfigEntry(domain=DOMAIN, unique_id="42", data=CREDENTIALS)
    config_entry.add_to_hass(hass)
    return config_entry
