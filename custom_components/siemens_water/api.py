"""晶御智能微信体系云 API 客户端

接口实测（2026-12-15）：
- GET /api/HA/v2/homeappliances          设备列表
- GET /api/HA/v2/{haId}/settings         设备全部设置/状态（144 项）
鉴权：Authorization: <JWT> 头直传，JWT 有效期 24 小时
"""
import asyncio
import logging

import aiohttp

from .const import API_BASE, BIWD_TYPE

_LOGGER = logging.getLogger(__name__)

# 网络抖动重试（实测 950005 网络超时约每 11 分钟出现一次）
_RETRY_CODES = {950005}  # 网络超时
_RETRIES = 2  # 重试次数
_RETRY_DELAY = 3  # 重试间隔（秒）


class ApiError(Exception):
    """API 调用异常（code 为业务错误码，10001=token 无效）"""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class SiemensWaterApi:
    """嵌饮机云 API 客户端（只负责 HTTP 层）"""

    def __init__(self, session: aiohttp.ClientSession, access_token: str) -> None:
        self._session = session
        self._token = access_token
        self._refreshing = False  # 防止并发刷新

    @property
    def headers(self) -> dict[str, str]:
        """构造鉴权请求头"""
        return {"Authorization": self._token}

    def set_token(self, token: str) -> None:
        """更新内存中的 accessToken"""
        self._token = token

    async def get_account_token(self, encrypted_data: str) -> str:
        """用账户凭证 encryptedData 换取新 accessToken

        实测（2026-12-19）：encryptedData 是稳定账户凭证，无一次性/时间戳校验，
        4 天前的旧值重放仍成功，服务器返回该账户当前有效 token。
        """
        url = f"{API_BASE}/api/v1/wx/auth/getAccountToken"
        payload = {"encryptedData": encrypted_data}
        try:
            async with self._session.post(
                url, json=payload, timeout=20
            ) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as exc:
            raise ApiError(f"换取 token 失败 {url}: {exc}") from exc
        if data.get("code") != 0:
            raise ApiError(
                f"换取 token 业务错误 code={data.get('code')} msg={data.get('msg')}",
                code=data.get("code"),
            )
        return data.get("data", {}).get("accessToken", "")

    async def _get(self, path: str) -> dict:
        """GET 请求并解析业务响应（code:0 为成功，网络超时自动重试）"""
        url = f"{API_BASE}{path}"
        last_exc: ApiError | None = None
        for attempt in range(_RETRIES + 1):
            try:
                async with self._session.get(url, headers=self.headers, timeout=15) as resp:
                    resp.raise_for_status()
                    data = await resp.json(content_type=None)
            except (aiohttp.ClientError, ValueError) as exc:
                last_exc = ApiError(f"请求失败 {url}: {exc}")
            else:
                if data.get("code") != 0:
                    last_exc = ApiError(
                        f"业务错误 code={data.get('code')} msg={data.get('msg')} url={url}",
                        code=data.get("code"),
                    )
                    # 网络超时类错误才重试
                    if data.get("code") not in _RETRY_CODES:
                        raise last_exc
                else:
                    return data.get("data") or {}
            _LOGGER.warning("API 请求失败(第%d次): %s，%d 秒后重试", attempt + 1, last_exc, _RETRY_DELAY)
            await asyncio.sleep(_RETRY_DELAY)
        raise last_exc  # type: ignore[misc]

    async def list_appliances(self) -> list[dict]:
        """设备列表，返回含 type/haId 的设备数组"""
        data = await self._get("/api/HA/v2/homeappliances")
        # data 实测直接为设备列表；兼容包装形态
        if isinstance(data, list):
            return data
        return data.get("homeappliances", [])

    async def get_biwd(self) -> dict | None:
        """找到嵌饮机（type=BIWD）设备信息"""
        for dev in await self.list_appliances():
            if dev.get("type") == BIWD_TYPE:
                return dev
        return None

    async def put_settings(self, ha_id: str, items: list[dict]) -> dict:
        """下发控制指令

        items: [{"key": "WaterTreatment.BIWD.Setting.StandbyTime", "value": 0}]
        value 支持数字（machineValue）或字符串（bshValue）
        """
        url = f"{API_BASE}/api/homeappliances/v1/{ha_id}/settings"
        # 实测（2026-12-19）：单独下发不生效，必须组合 DatConfig=SetCollect
        # （小程序同款组合，云服务端才真正下发给设备）
        full_items = [
            *items,
            {
                "key": "WaterTreatment.BIWD.Setting.DatConfig",
                "value": "WaterTreatment.BIWD.Setting.DatConfig.SetCollect",
            },
        ]
        payload = {"data": {"settings": full_items}}
        last_exc: ApiError | None = None
        for attempt in range(_RETRIES + 1):
            try:
                async with self._session.put(
                    url, headers=self.headers, json=payload, timeout=20
                ) as resp:
                    resp.raise_for_status()
                    data = await resp.json(content_type=None)
            except (aiohttp.ClientError, ValueError) as exc:
                last_exc = ApiError(f"控制指令失败 {url}: {exc}")
            else:
                if data.get("code") != 0:
                    last_exc = ApiError(
                        f"控制业务错误 code={data.get('code')} msg={data.get('msg')}",
                        code=data.get("code"),
                    )
                    if data.get("code") not in _RETRY_CODES:
                        raise last_exc
                else:
                    return data.get("data") or {}
            _LOGGER.warning("控制指令失败(第%d次): %s，%d 秒后重试", attempt + 1, last_exc, _RETRY_DELAY)
            await asyncio.sleep(_RETRY_DELAY)
        raise last_exc  # type: ignore[misc]

    async def get_usage_detail(self, ha_id: str, month: str) -> list[dict]:
        """获取月度用水明细（每天一条：原水/净水TDS、出水量、出水次数）

        month 格式 "2026-12"
        """
        url = f"{API_BASE}/api/usagereport/detail"
        payload = {"haid": ha_id, "month": month, "type": "BIWD"}
        try:
            async with self._session.post(
                url, headers=self.headers, json=payload, timeout=20
            ) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as exc:
            raise ApiError(f"用水报告失败 {url}: {exc}") from exc
        if data.get("code") != 0:
            raise ApiError(
                f"用水报告业务错误 code={data.get('code')} msg={data.get('msg')}",
                code=data.get("code"),
            )
        return data.get("data") or []

    async def close(self) -> None:
        """关闭底层 HTTP 会话"""
        await self._session.close()

    async def get_settings(self, ha_id: str) -> dict:
        """获取设备全部设置项，返回 {param: 设置项dict}"""
        data = await self._get(f"/api/HA/v2/{ha_id}/settings")
        settings = data.get("settings", [])
        return {s.get("param"): s for s in settings if s.get("param")}
