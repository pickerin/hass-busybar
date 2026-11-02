"""Data update coordinator for BUSY Bar."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BusyBarApi, BusyBarAuthError, BusyBarError
from .const import DOMAIN, UPDATE_INTERVAL_SECONDS

_LOGGER = logging.getLogger(__name__)


class BusyBarCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls busy snapshot, brightness, volume, and power status."""

    def __init__(self, hass: HomeAssistant, api: BusyBarApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=UPDATE_INTERVAL_SECONDS),
        )
        self.api = api
        self.ws_listener = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            (
                snapshot,
                brightness,
                volume,
                profile_busy,
                profile_custom,
                themes,
                power,
            ) = await asyncio.gather(
                self.api.busy_snapshot(),
                self.api.brightness(),
                self.api.volume(),
                self.api.busy_profile("busy"),
                self.api.busy_profile("custom"),
                self.api.themes(),
                self.api.status_power(),
            )
        except BusyBarAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BusyBarError as err:
            raise UpdateFailed(str(err)) from err
        return {
            "snapshot": snapshot.get("snapshot", {}),
            "brightness": brightness,
            "volume": volume.get("volume"),
            "profile_busy": profile_busy,
            "profile_custom": profile_custom,
            "themes": themes,
            "power": power,
        }
