"""Busy status sensor for BUSY Bar."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfElectricCurrent, UnitOfElectricPotential
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import BUSY_STATE_MAP
from .entity import BusyBarEntity, ModeData, async_restore_mode
from .ws import signal_input


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    uid = entry.unique_id or entry.entry_id
    async_add_entities(
        [
            BusyStatusSensor(coordinator, uid),
            ModeSliderSensor(coordinator, uid, entry.entry_id),
            *(PowerSensor(coordinator, uid, desc) for desc in POWER_SENSORS),
        ]
    )


POWER_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="battery_charge",
        translation_key="battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
    ),
    SensorEntityDescription(
        key="state",
        translation_key="power_state",
        device_class=SensorDeviceClass.ENUM,
        options=["discharging", "charging", "charged"],
    ),
    SensorEntityDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="battery_current",
        translation_key="battery_current",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.MILLIAMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="usb_voltage",
        translation_key="usb_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


class PowerSensor(BusyBarEntity, SensorEntity):
    """One field of /api/status/power."""

    def __init__(self, coordinator, unique_id: str, desc: SensorEntityDescription) -> None:
        super().__init__(coordinator, unique_id)
        self.entity_description = desc
        self._attr_unique_id = f"{unique_id}_{desc.key}"

    @property
    def native_value(self) -> Any:
        return self.coordinator.data.get("power", {}).get(self.entity_description.key)


class BusyStatusSensor(BusyBarEntity, SensorEntity):
    """Current busy mode state."""

    _attr_translation_key = "busy_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(BUSY_STATE_MAP.values())

    def __init__(self, coordinator, unique_id: str) -> None:
        super().__init__(coordinator, unique_id)
        self._attr_unique_id = f"{unique_id}_busy_status"

    @property
    def native_value(self) -> str | None:
        snapshot = self.coordinator.data.get("snapshot", {})
        return BUSY_STATE_MAP.get(snapshot.get("type"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snapshot = self.coordinator.data.get("snapshot", {})
        attrs: dict[str, Any] = {}
        if "is_paused" in snapshot:
            attrs["paused"] = snapshot["is_paused"]
        if "time_left_ms" in snapshot:
            attrs["time_left_seconds"] = snapshot["time_left_ms"] // 1000
        if "card_id" in snapshot:
            attrs["card_id"] = snapshot["card_id"]
        if "current_interval" in snapshot:
            attrs["current_interval"] = snapshot["current_interval"]
            attrs["interval_time_left_seconds"] = (
                snapshot.get("current_interval_time_left_ms", 0) // 1000
            )
        return attrs


class ModeSliderSensor(BusyBarEntity, SensorEntity, RestoreEntity):
    """Position of the physical 5-way mode slider.

    Fed by the state stream. The Bar does not report the resting position,
    so the last known value is restored across HA restarts and stays until
    the slider next moves.
    """

    _attr_translation_key = "mode_slider"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["busy", "custom", "off", "apps", "settings"]

    def __init__(self, coordinator, unique_id: str, entry_id: str) -> None:
        super().__init__(coordinator, unique_id)
        self._entry_id = entry_id
        self._attr_native_value = None
        self._attr_unique_id = f"{unique_id}_mode_slider"

    @property
    def extra_restore_state_data(self) -> ModeData:
        return ModeData(self._attr_native_value)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        mode = await async_restore_mode(self)
        if mode in self._attr_options:
            self._attr_native_value = mode
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, signal_input(self._entry_id), self._handle_input
            )
        )

    @callback
    def _handle_input(self, update) -> None:
        if update["type"] == "switch":
            self._attr_native_value = update["position"]
            self.async_write_ha_state()
