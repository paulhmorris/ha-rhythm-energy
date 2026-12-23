"""Tests for setup, statistics and sensors."""

from datetime import UTC, datetime

import pytest
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.rhythm_energy.api import BASE_URL
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    get_metadata,
    statistics_during_period,
)
from homeassistant.config_entries import ConfigEntryState

from .conftest import make_rows, mock_api, mock_login

CONSUMPTION = "rhythm_energy:1001_energy_consumption"
COST = "rhythm_energy:1001_energy_cost"
RETURN = "rhythm_energy:1001_energy_return"


async def get_stats(hass) -> dict:
    await async_wait_recording_done(hass)
    return await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        datetime(2020, 1, 1, tzinfo=UTC),
        None,
        {CONSUMPTION, COST, RETURN},
        "hour",
        None,
        {"state", "sum"},
    )


async def setup(hass, entry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def refresh(hass, entry) -> None:
    await async_wait_recording_done(hass)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_imports_statistics_and_sensors(hass, entry, aioclient_mock) -> None:
    rows = make_rows("2026-05-01T00:00:00", 3)
    mock_api(aioclient_mock, rows, rows[-24:])
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    stats = await get_stats(hass)
    assert len(stats[CONSUMPTION]) == 72
    assert stats[CONSUMPTION][-1]["sum"] == pytest.approx(72)
    assert stats[COST][-1]["sum"] == pytest.approx(7.2)
    assert RETURN not in stats

    state = hass.states.get("sensor.rhythm_energy_bill_period_consumption")
    assert float(state.state) == 24
    state = hass.states.get("sensor.rhythm_energy_data_through")
    assert state.state == "2026-05-04T05:00:00+00:00"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_refresh_appends_and_applies_revisions(
    hass, entry, aioclient_mock
) -> None:
    mock_api(aioclient_mock, make_rows("2026-04-01T00:00:00", 60))
    await setup(hass, entry)

    # The year window has moved on by 10 days, and a recent hour was corrected.
    rows = make_rows("2026-04-11T00:00:00", 52)
    rows[-60]["consumption_kwh"] = "5.00"
    mock_api(aioclient_mock, rows)
    await refresh(hass, entry)

    stats = (await get_stats(hass))[CONSUMPTION]
    assert len(stats) == 62 * 24
    assert stats[-1]["sum"] == pytest.approx(62 * 24 + 4)
    total = 0
    for row in stats:
        total += row["state"]
        assert row["sum"] == pytest.approx(total)


async def test_refresh_continues_after_a_gap(hass, entry, aioclient_mock) -> None:
    mock_api(aioclient_mock, make_rows("2025-01-01T00:00:00", 2))
    await setup(hass, entry)
    mock_api(aioclient_mock, make_rows("2026-05-01T00:00:00", 2))
    await refresh(hass, entry)
    assert (await get_stats(hass))[CONSUMPTION][-1]["sum"] == pytest.approx(96)


async def test_truncated_response_leaves_statistics_alone(
    hass, entry, aioclient_mock
) -> None:
    mock_api(aioclient_mock, make_rows("2026-05-01T00:00:00", 3))
    await setup(hass, entry)
    mock_api(aioclient_mock, make_rows("2026-05-01T00:00:00", 1, kwh="9.00"))
    await refresh(hass, entry)
    assert (await get_stats(hass))[CONSUMPTION][-1]["sum"] == pytest.approx(72)


async def test_solar_return(hass, entry, aioclient_mock) -> None:
    mock_api(aioclient_mock, make_rows("2026-05-01T00:00:00", 1, generation="0.50"))
    await setup(hass, entry)
    assert (await get_stats(hass))[RETURN][-1]["sum"] == pytest.approx(12)


async def test_no_usage_yet(hass, entry, aioclient_mock) -> None:
    mock_api(aioclient_mock, [])
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED


async def test_rejected_password_starts_reauth(hass, entry, aioclient_mock) -> None:
    aioclient_mock.post(f"{BASE_URL}/authn/login", status=401)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert hass.config_entries.flow.async_progress()[0]["context"]["source"] == "reauth"


async def test_outage_retries(hass, entry, aioclient_mock) -> None:
    aioclient_mock.post(f"{BASE_URL}/authn/login", status=503)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def get_names(hass) -> dict[str, str]:
    await async_wait_recording_done(hass)
    metadata = await get_instance(hass).async_add_executor_job(get_metadata, hass)
    return {key: meta["name"] for key, (_, meta) in metadata.items()}


async def test_one_premise_names(hass, entry, aioclient_mock) -> None:
    mock_api(aioclient_mock, make_rows("2026-05-01T00:00:00", 1))
    await setup(hass, entry)
    assert await get_names(hass) == {
        CONSUMPTION: "Rhythm Energy consumption",
        COST: "Rhythm Energy cost",
    }


async def test_several_premises_have_distinct_names(
    hass, entry, aioclient_mock
) -> None:
    mock_login(aioclient_mock)
    aioclient_mock.get(
        f"{BASE_URL}/customers/me",
        json={"id": "42", "premises": [{"id": "1001"}, {"id": "1002"}]},
    )
    for premise_id in ("1001", "1002"):
        aioclient_mock.get(
            f"{BASE_URL}/premises/{premise_id}/kwh-usage-summary",
            json={
                "one_year_data": make_rows("2026-05-01T00:00:00", 1),
                "bill_period_data": [],
            },
        )
    await setup(hass, entry)
    names = await get_names(hass)
    assert names[CONSUMPTION] == "Rhythm Energy 1001 consumption"
    assert (
        names["rhythm_energy:1002_energy_consumption"]
        == "Rhythm Energy 1002 consumption"
    )
