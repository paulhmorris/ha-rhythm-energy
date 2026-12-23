"""Coordinator for the Rhythm Energy integration."""

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import RhythmAuthError, RhythmClient, RhythmError
from .const import DOMAIN
from .statistics import async_import_usage

_LOGGER = logging.getLogger(__name__)

type RhythmConfigEntry = ConfigEntry[RhythmCoordinator]


@dataclass(frozen=True, slots=True)
class PremiseData:
    """Summary of a premise's usage."""

    name: str
    bill_period_consumption: float
    bill_period_cost: float
    data_through: datetime | None


class RhythmCoordinator(DataUpdateCoordinator[dict[str, PremiseData]]):
    """Fetch usage, import it into statistics and summarize it for sensors."""

    config_entry: RhythmConfigEntry

    def __init__(self, hass: HomeAssistant, entry: RhythmConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            # Rhythm publishes a day at a time, two to three days late.
            update_interval=timedelta(hours=6),
        )
        self._client = RhythmClient(
            async_create_clientsession(hass),
            entry.data[CONF_EMAIL],
            entry.data[CONF_PASSWORD],
        )

    async def _async_update_data(self) -> dict[str, PremiseData]:
        try:
            await self._client.login()
        except RhythmAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except RhythmError as err:
            raise UpdateFailed(str(err)) from err

        try:
            customer = await self._client.get_customer()
            several = len(customer.premise_ids) > 1
            return {
                premise_id: await self._async_update_premise(
                    premise_id,
                    f"Rhythm Energy {premise_id}" if several else "Rhythm Energy",
                )
                for premise_id in customer.premise_ids
            }
        except RhythmError as err:
            raise UpdateFailed(str(err)) from err

    async def _async_update_premise(self, premise_id: str, name: str) -> PremiseData:
        usage = await self._client.get_usage(premise_id)
        await async_import_usage(self.hass, premise_id, name, usage.year)
        return PremiseData(
            name=name,
            bill_period_consumption=sum(r.consumption for r in usage.bill_period),
            bill_period_cost=sum(r.cost for r in usage.bill_period),
            data_through=(
                usage.year[-1].start + timedelta(hours=1) if usage.year else None
            ),
        )
