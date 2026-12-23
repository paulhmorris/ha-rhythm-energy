"""The Rhythm Energy integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import RhythmConfigEntry, RhythmCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: RhythmConfigEntry) -> bool:
    """Set up Rhythm Energy from a config entry."""
    coordinator = RhythmCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RhythmConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
