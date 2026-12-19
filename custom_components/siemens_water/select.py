"""select 实体：待机时长、夜间亮度等枚举设置"""
from __future__ import annotations

import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SELECT_PARAMS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """注册 select 实体"""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    settings = coordinator.data.get("settings", {})
    entities = [
        BiwdSelectEntity(coordinator, data["api"], entry.entry_id, param)
        for param in SELECT_PARAMS
        if param in settings and settings[param].get("enumValues")
    ]
    async_add_entities(entities)


class BiwdSelectEntity(CoordinatorEntity, SelectEntity):
    """基于 enum 设置项的 select 实体"""

    def __init__(self, coordinator, api, entry_id: str, param: str) -> None:
        super().__init__(coordinator)
        self._api = api
        self._entry_id = entry_id
        self._param = param
        setting = coordinator.data["settings"][param]
        self._setting = setting
        self._attr_name = setting.get("name") or param
        self._attr_unique_id = f"biwd_select_{param}"
        self._attr_device_info = {"identifiers": {(DOMAIN, "WS7061BB1C")}}
        # 显示用中文文案，提交时映射回 machineValue
        self._options_zh = [ev.get("zh") or ev.get("en") for ev in setting["enumValues"]]
        self._zh_to_value = {
            ev.get("zh") or ev.get("en"): ev["machineValue"]
            for ev in setting["enumValues"]
        }

    @property
    def options(self) -> list[str]:
        return self._options_zh

    @property
    def current_option(self) -> str | None:
        setting = self.coordinator.data.get("settings", {}).get(self._param)
        if not setting:
            return None
        value = setting.get("value")
        for ev in setting.get("enumValues", []):
            if ev.get("machineValue") == value:
                return ev.get("zh") or ev.get("en")
        return None

    async def async_select_option(self, option: str) -> None:
        """下发选择指令"""
        value = self._zh_to_value.get(option)
        if value is None:
            return
        api = self._api
        key = self._setting["key"]
        await api.put_settings(
            self.coordinator.data["ha_id"],
            [{"key": key, "value": value}],
        )
        # 指令已发出，主动刷新一次让状态尽快跟上
        await self.coordinator.async_request_refresh()
