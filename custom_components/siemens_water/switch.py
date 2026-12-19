"""switch 实体：夜间模式、同步设定"""
from __future__ import annotations

import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SWITCH_PARAMS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """注册 switch 实体"""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    settings = coordinator.data.get("settings", {})
    entities = [
        BiwdSwitchEntity(coordinator, data["api"], entry.entry_id, param)
        for param in SWITCH_PARAMS
        if param in settings and settings[param].get("enumValues")
    ]
    async_add_entities(entities)


class BiwdSwitchEntity(CoordinatorEntity, SwitchEntity):
    """基于 enum(开/关) 设置项的 switch 实体"""

    def __init__(self, coordinator, api, entry_id: str, param: str) -> None:
        super().__init__(coordinator)
        self._api = api
        self._entry_id = entry_id
        self._param = param
        setting = coordinator.data["settings"][param]
        self._setting = setting
        self._attr_name = setting.get("name") or param
        self._attr_unique_id = f"biwd_switch_{param}"
        self._attr_device_info = {"identifiers": {(DOMAIN, "WS7061BB1C")}}
        # 开关映射：找 machineValue 0(关)/1(开)
        self._off = self._on = None
        for ev in setting.get("enumValues", []):
            zh = ev.get("zh") or ""
            if zh in ("关", "OFF", "Off"):
                self._off = ev["machineValue"]
            if zh in ("开", "ON", "On"):
                self._on = ev["machineValue"]
        # 兜底：按 machineValue 0/1
        if self._off is None:
            self._off = 0
        if self._on is None:
            self._on = 1

    @property
    def is_on(self) -> bool | None:
        setting = self.coordinator.data.get("settings", {}).get(self._param)
        if not setting:
            return None
        return setting.get("value") == self._on

    async def async_turn_on(self, **kwargs) -> None:
        """开"""
        await self._set(self._on)

    async def async_turn_off(self, **kwargs) -> None:
        """关"""
        await self._set(self._off)

    async def _set(self, value: int) -> None:
        """下发开关指令"""
        await self._api.put_settings(
            self.coordinator.data["ha_id"],
            [{"key": self._setting["key"], "value": value}],
        )
        await self.coordinator.async_request_refresh()
