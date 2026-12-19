"""number 实体：夜间模式起止时间（HHMM 格式）"""
from __future__ import annotations

import logging

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NUMBER_PARAMS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """注册 number 实体"""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    settings = coordinator.data.get("settings", {})
    entities = [
        BiwdNumberEntity(coordinator, data["api"], entry.entry_id, param)
        for param in NUMBER_PARAMS
        if param in settings and settings[param].get("type") == "scope"
    ]
    async_add_entities(entities)


class BiwdNumberEntity(CoordinatorEntity, NumberEntity):
    """夜间时间 number 实体（0-2400，HHMM 编码：2100=21:00）"""

    _attr_native_min_value = 0
    _attr_native_max_value = 2400
    _attr_native_step = 100
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, api, entry_id: str, param: str) -> None:
        super().__init__(coordinator)
        self._api = api
        self._entry_id = entry_id
        self._param = param
        setting = coordinator.data["settings"][param]
        self._setting = setting
        self._attr_name = setting.get("name") or param
        self._attr_unique_id = f"biwd_number_{param}"
        self._attr_device_info = {"identifiers": {(DOMAIN, "WS7061BB1C")}}

    @property
    def native_value(self) -> float | None:
        setting = self.coordinator.data.get("settings", {}).get(self._param)
        if not setting:
            return None
        value = setting.get("value")
        return float(value) if value is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """下发时间设置（HHMM 整数）"""
        await self._api.put_settings(
            self.coordinator.data["ha_id"],
            [{"key": self._setting["key"], "value": int(value)}],
        )
        await self.coordinator.async_request_refresh()
