"""传感器实体：从 144 项设置中精选核心数据暴露"""
from __future__ import annotations

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SETTINGS_PARAMS

_LOGGER = logging.getLogger(__name__)

# 名称/单位口径修正（API 原始 name 不准确或缺失单位）
NAME_UNIT_OVERRIDES = {
    "filter_vol": ("累计净水量", "L"),   # 4622：累计净水量（升），用户实测口径
    "use_tm": ("健康饮水", "天"),        # 1078：健康饮水天数，用户实测口径
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """按设置项创建传感器实体"""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    settings = coordinator.data.get("settings", {})
    entities = [
        BiwdSettingSensor(coordinator, param)
        for param in SETTINGS_PARAMS
        if param in settings
    ]
    # 设备基础状态传感器
    entities.append(BiwdDeviceSensor(coordinator))
    # 今日用水传感器
    entities.append(BiwdUsageSensor(coordinator, "productVol", "今日出水量", "L"))
    entities.append(BiwdUsageSensor(coordinator, "productCount", "今日出水次数", "次"))
    async_add_entities(entities)


class BiwdSettingSensor(CoordinatorEntity, SensorEntity):
    """单个设置项传感器（TDS/滤芯/运行状态等）"""

    def __init__(self, coordinator, param: str) -> None:
        super().__init__(coordinator)
        self._param = param
        setting = coordinator.data["settings"][param]
        override = NAME_UNIT_OVERRIDES.get(param)
        self._attr_name = override[0] if override else (setting.get("name") or param)
        if override and override[1]:
            self._attr_native_unit_of_measurement = override[1]
        self._attr_unique_id = f"biwd_{param}"
        self._attr_device_info = {"identifiers": {(DOMAIN, "WS7061BB1C")}}
        # enum 类型：把 enumValues 的 zh 文案存入 extra state attributes
        if setting.get("type") == "enum":
            self._attr_extra_state_attributes = {
                "options": {
                    ev["bshValue"]: ev.get("zh") or ev.get("en")
                    for ev in setting.get("enumValues", [])
                }
            }

    @property
    def native_value(self):
        """返回当前值（enum 翻译为中文文案，scope 返回数值）"""
        if not self.coordinator.data:
            return None
        setting = self.coordinator.data["settings"].get(self._param)
        if not setting:
            return None
        value = setting.get("value")
        if setting.get("type") == "enum":
            for ev in setting.get("enumValues", []):
                if ev.get("machineValue") == value:
                    return ev.get("zh") or ev.get("en")
        return value


class BiwdUsageSensor(CoordinatorEntity, SensorEntity):
    """今日用水数据传感器（来自 usagereport 月度明细的当天记录）"""

    def __init__(self, coordinator, field: str, name: str, unit: str) -> None:
        super().__init__(coordinator)
        self._field = field
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_unique_id = f"biwd_usage_{field}"
        self._attr_device_info = {"identifiers": {(DOMAIN, "WS7061BB1C")}}

    @property
    def native_value(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get("usage", {}).get(self._field)


class BiwdDeviceSensor(CoordinatorEntity, SensorEntity):
    """设备整体状态传感器（在线/运行状态/电源）"""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "嵌饮机状态"
        self._attr_unique_id = "biwd_device_state"
        self._attr_device_info = {"identifiers": {(DOMAIN, "WS7061BB1C")}}

    @property
    def native_value(self):
        if not self.coordinator.data:
            return None
        biwd = self.coordinator.data["biwd"]
        if not biwd.get("connected"):
            return "离线"
        return biwd.get("operationState") or "在线"
