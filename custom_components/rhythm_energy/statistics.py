"""Import of hourly usage into Home Assistant's long-term statistics."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    get_last_statistics,
    statistics_during_period,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from .api import HourlyRead
from .const import DOMAIN

REVISION_WINDOW = timedelta(days=30)
"""How far back already imported hours are rewritten, to pick up corrections."""


@dataclass(frozen=True, slots=True)
class Series:
    """One statistic derived from the hourly reads."""

    key: str
    name: str
    unit: str
    unit_class: str | None
    value: Callable[[HourlyRead], float]


SERIES = (
    Series(
        "energy_consumption",
        "consumption",
        UnitOfEnergy.KILO_WATT_HOUR,
        EnergyConverter.UNIT_CLASS,
        lambda read: read.consumption,
    ),
    Series("energy_cost", "cost", "USD", None, lambda read: read.cost),
    Series(
        "energy_return",
        "return",
        UnitOfEnergy.KILO_WATT_HOUR,
        EnergyConverter.UNIT_CLASS,
        lambda read: read.generation,
    ),
    Series(
        "energy_compensation", "compensation", "USD", None, lambda read: read.earned
    ),
)


async def async_import_usage(
    hass: HomeAssistant, premise_id: str, name: str, reads: list[HourlyRead]
) -> None:
    """Import every series that has any non-zero reads."""
    for series in SERIES:
        if any(series.value(read) for read in reads):
            await _async_import_series(hass, premise_id, name, series, reads)


async def _async_import_series(
    hass: HomeAssistant,
    premise_id: str,
    name: str,
    series: Series,
    reads: list[HourlyRead],
) -> None:
    statistic_id = f"{DOMAIN}:{premise_id}_{series.key}"
    total = 0.0

    last = await get_instance(hass).async_add_executor_job(
        get_last_statistics, hass, 1, statistic_id, False, {"sum"}
    )
    if last:
        last_start = dt_util.utc_from_timestamp(last[statistic_id][0]["start"])
        if reads[-1].start < last_start:
            return
        cutoff = last_start - REVISION_WINDOW
        reads = [read for read in reads if read.start >= cutoff]
        total = await _async_sum_before(hass, statistic_id, reads[0].start)

    statistics = []
    for read in reads:
        value = series.value(read)
        total += value
        statistics.append(StatisticData(start=read.start, state=value, sum=total))

    async_add_external_statistics(
        hass,
        StatisticMetaData(
            mean_type=StatisticMeanType.NONE,
            has_sum=True,
            name=f"{name} {series.name}",
            source=DOMAIN,
            statistic_id=statistic_id,
            unit_class=series.unit_class,
            unit_of_measurement=series.unit,
        ),
        statistics,
    )


async def _async_sum_before(
    hass: HomeAssistant, statistic_id: str, start: datetime
) -> float:
    """Return the running total of the last hour before `start`."""
    for since in (start - timedelta(days=1), dt_util.utc_from_timestamp(0)):
        stats = await get_instance(hass).async_add_executor_job(
            statistics_during_period,
            hass,
            since,
            start,
            {statistic_id},
            "hour",
            None,
            {"sum"},
        )
        if rows := stats.get(statistic_id):
            return rows[-1]["sum"] or 0.0
    return 0.0
