"""Base entity for BUSY Bar."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BusyBarCoordinator


class BusyBarEntity(CoordinatorEntity[BusyBarCoordinator]):
    """Base entity tied to the coordinator and device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: BusyBarCoordinator, unique_id: str) -> None:
        super().__init__(coordinator)
        self._device_unique_id = unique_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, unique_id)},
            name="BUSY Bar",
            manufacturer="Flipper Devices",
            model="BUSY Bar",
        )


class ModeData(ExtraStoredData):
    """Last known slider mode.

    Stored beside the state because the state itself is "unavailable" when
    HA shuts down while the Bar is off the network.
    """

    def __init__(self, mode: str | None) -> None:
        self.mode = mode

    def as_dict(self) -> dict[str, str | None]:
        return {"mode": self.mode}


async def async_restore_mode(entity: RestoreEntity) -> str | None:
    """Last known mode from the extra data, falling back to the last state."""
    extra = await entity.async_get_last_extra_data()
    if extra and (mode := extra.as_dict().get("mode")):
        return mode
    last = await entity.async_get_last_state()
    return last.state if last else None
