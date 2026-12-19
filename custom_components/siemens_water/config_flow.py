"""配置流程：录入晶御微信体系 accessToken"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ACCESS_TOKEN

from .const import DOMAIN, ENCRYPTED_DATA

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_ACCESS_TOKEN): str,
        vol.Optional(ENCRYPTED_DATA, description={"suggested_value": ""}): str,
    }
)


class SiemensWaterConfigFlow(ConfigFlow, domain=DOMAIN):
    """嵌饮机集成配置流程"""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """第一步：填写 accessToken 与 encryptedData（自动续期凭证）"""
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_ACCESS_TOKEN].strip()
            # 简单校验 JWT 形态（三段点分）
            if token.count(".") != 2:
                errors[CONF_ACCESS_TOKEN] = "invalid_token"
            else:
                data = {CONF_ACCESS_TOKEN: token}
                enc = (user_input.get(ENCRYPTED_DATA) or "").strip()
                if enc:
                    # encryptedData 为 hex 字符串，长度需超过 64
                    try:
                        int(enc, 16)
                        if len(enc) < 64:
                            raise ValueError
                    except ValueError:
                        errors[ENCRYPTED_DATA] = "invalid_encrypted_data"
                        return self.async_show_form(
                            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
                        )
                    data[ENCRYPTED_DATA] = enc
                return self.async_create_entry(title="西门子嵌饮机", data=data)
        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )
