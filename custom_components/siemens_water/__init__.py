"""西门子嵌饮机（晶御智能微信体系）云集成

轮询 solution.home-connect.cn 的嵌饮机状态与设置，
以传感器形式暴露 TDS/滤芯/运行状态等数据。
"""
from __future__ import annotations

import logging
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ACCESS_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiError, SiemensWaterApi
from .const import DOMAIN, ENCRYPTED_DATA, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.SELECT, Platform.SWITCH, Platform.NUMBER]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """初始化集成：创建 API 客户端与数据协调器"""
    session = aiohttp.ClientSession()
    api = SiemensWaterApi(session, entry.data[CONF_ACCESS_TOKEN])

    async def _refresh_token() -> bool:
        """用 encryptedData 换新 token 并写回配置（token 自动续期）"""
        encrypted_data = entry.data.get(ENCRYPTED_DATA)
        if not encrypted_data:
            _LOGGER.warning("未配置 encrypted_data，无法自动续期 token")
            return False
        try:
            new_token = await api.get_account_token(encrypted_data)
        except ApiError as exc:
            _LOGGER.error("自动续期失败: %s", exc)
            return False
        api.set_token(new_token)
        # 写回 entry，保证 HA 重启后仍是新 token
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_ACCESS_TOKEN: new_token}
        )
        _LOGGER.info("accessToken 已自动续期")
        return True

    async def async_update() -> dict:
        """拉取设备列表与嵌饮机设置（token 失效时自动续期重试一次）"""
        for attempt in (1, 2):
            try:
                biwd = await api.get_biwd()
                if not biwd:
                    raise UpdateFailed("设备列表未找到嵌饮机(BIWD)")
                ha_id = biwd["haId"]
                settings = await api.get_settings(ha_id)
                # 今日用水数据（usageArray 按日期索引：[0]=本月1号；
                # 实测 cur 字段恒为 null，不能按 cur:true 匹配）
                from datetime import datetime
                month = datetime.now().strftime("%Y-%m")
                usage = {}
                try:
                    detail = await api.get_usage_detail(ha_id, month)
                    if detail and detail[0].get("usageArray"):
                        arr = detail[0]["usageArray"]
                        idx = datetime.now().day - 1
                        if 0 <= idx < len(arr):
                            usage = arr[idx] or {}
                except ApiError:
                    # 用水报告失败不阻塞主数据
                    pass
                return {"biwd": biwd, "ha_id": ha_id, "settings": settings, "usage": usage}
            except ApiError as exc:
                # 10001=Invalid token、401=未授权（token 过期吊销）→ 自动续期后重试一次
                if exc.code in (10001, 401) and attempt == 1 and await _refresh_token():
                    _LOGGER.info("token 已刷新，重试拉取数据")
                    continue
                raise UpdateFailed(str(exc)) from exc

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=DOMAIN,
        update_method=async_update,
        update_interval=timedelta(seconds=SCAN_INTERVAL),
    )
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "api": api,
        "coordinator": coordinator,
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """卸载集成：关闭会话并释放实体"""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        data = hass.data[DOMAIN].pop(entry.entry_id)
        await data["api"].close()
    return unload_ok
