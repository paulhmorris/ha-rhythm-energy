"""Sensors for the Rhythm Energy integration."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PremiseData, RhythmConfigEntry, RhythmCoordinator

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class RhythmSensorDescription(SensorEntityDescription):
    """Describes a Rhythm Energy sensor."""

    value: Callable[[PremiseData], float | datetime | None]


# No state class: the data is days late, so recorder statistics made from these
# would put usage in the wrong hours. statistics.py imports the real ones.
SENSORS = (
    RhythmSensorDescription(
        key="bill_period_consumption",
        translation_key="bill_period_consumption",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=0,
        value=lambda data: data.bill_period_consumption,
    ),
    RhythmSensorDescription(
        key="bill_period_cost",
        translation_key="bill_period_cost",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="USD",
        suggested_display_precision=2,
        value=lambda data: data.bill_period_cost,
    ),
    RhythmSensorDescription(
        key="data_through",
        translation_key="data_through",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.data_through,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RhythmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors for every premise on the account."""
    async_add_entities(
        RhythmSensor(entry.runtime_data, premise_id, description)
        for premise_id in entry.runtime_data.data
        for description in SENSORS
    )


class RhythmSensor(CoordinatorEntity[RhythmCoordinator], SensorEntity):
    """A sensor for one premise."""

    _attr_has_entity_name = True
    entity_description: RhythmSensorDescription

    def __init__(
        self,
        coordinator: RhythmCoordinator,
        premise_id: str,
        description: RhythmSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._premise_id = premise_id
        self._attr_unique_id = f"{premise_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, premise_id)},
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Rhythm Energy",
            name=f"Rhythm {coordinator.data[premise_id].premise.address}",
            configuration_url="https://app.gotrhythm.com",
        )

    @property
    def available(self) -> bool:
        """Return whether the premise is still on the account."""
        return super().available and self._premise_id in self.coordinator.data

    @property
    def native_value(self) -> float | datetime | None:
        """Return the sensor's value."""
        return self.entity_description.value(self.coordinator.data[self._premise_id])
