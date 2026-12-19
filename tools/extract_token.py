"""从 mitmproxy 抓包文件中提取晶御智能的 encryptedData 与 accessToken

用法（在嵌饮机目录下运行）:
    uv run --with mitmproxy python tools/extract_token.py <抓包文件.flows>

提取逻辑:
    - encryptedData: 从 getAccountToken 请求体提取（稳定账户凭证，自动续期用）
    - accessToken:  优先取 getAccountToken 响应体里的值（JWT，24 小时有效）；
                     抓包没抓到响应体时，退回 Authorization 头里的 Bearer JWT
"""

import base64
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def _deep_find(data, key, found):
    """递归在 JSON 结构中查找指定键（应对字段嵌套层级变化）"""
    if isinstance(data, dict):
        for k, v in data.items():
            if k == key and isinstance(v, str) and v:
                found.append(v)
            _deep_find(v, key, found)
    elif isinstance(data, list):
        for item in data:
            _deep_find(item, key, found)


def _dedupe(values):
    """去重保序"""
    seen = []
    for v in values:
        if v not in seen:
            seen.append(v)
    return seen


def _jwt_exp(token):
    """解码 JWT 中间段，返回过期时间（北京时间），非 JWT 或解码失败返回 None"""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)  # 补全 base64 padding
        data = json.loads(base64.urlsafe_b64decode(payload))
        exp = data.get("exp")
        if exp is None:
            return None
        return (datetime.fromtimestamp(exp, tz=timezone.utc) + timedelta(hours=8)).strftime(
            "%Y-%m-%d %H:%M"
        )
    except Exception:
        return None


def main(flows_path: str) -> None:
    from mitmproxy import io  # 延迟导入，仅运行本脚本时才需要 mitmproxy 库

    if not Path(flows_path).exists():
        print(f"抓包文件不存在: {flows_path}")
        sys.exit(1)

    resp_tokens: list[str] = []    # getAccountToken 响应体里的 accessToken（最可信）
    header_tokens: list[str] = []  # Authorization 头里的 Bearer 值（备选）
    encrypted_values: list[str] = []

    print(f"正在解析 {flows_path}（大文件可能较慢，请耐心等待）...")
    with open(flows_path, "rb") as f:
        reader = io.FlowReader(f)
        for flow in reader.stream():
            req = flow.request
            if req is None:
                continue
            # 从请求头收集 Bearer 值（备选来源）
            auth = req.headers.get("Authorization", "")
            if auth.startswith("Bearer ") and auth[7:] not in header_tokens:
                header_tokens.append(auth[7:])
            # getAccountToken 请求体 -> encryptedData；响应体 -> accessToken
            if "getAccountToken" in req.path:
                body = req.get_text(strict=False)
                if body:
                    try:
                        _deep_find(json.loads(body), "encryptedData", encrypted_values)
                    except json.JSONDecodeError:
                        pass
                resp = flow.response
                if resp is not None:
                    text = resp.get_text(strict=False)
                    if text:
                        try:
                            _deep_find(json.loads(text), "accessToken", resp_tokens)
                        except json.JSONDecodeError:
                            pass

    resp_tokens = _dedupe(resp_tokens)
    header_tokens = _dedupe(header_tokens)
    # 头里的值有 JWT 也有其他格式，JWT（eyJ 开头）才是 accessToken
    jwt_in_header = [t for t in header_tokens if t.startswith("eyJ")]
    other_in_header = [t for t in header_tokens if not t.startswith("eyJ")]

    print()
    print("==== 提取结果 ====")
    if encrypted_values:
        print("encryptedData（稳定账户凭证，长期有效，自动续期全靠它）:")
        print(_dedupe(encrypted_values)[0])
    else:
        print("encryptedData: 未找到 —— 检查是否完全退出微信后重开小程序")
    print()

    print("accessToken:")
    if resp_tokens:
        for i, t in enumerate(resp_tokens, 1):
            exp = _jwt_exp(t)
            print(f"  候选{i}（来自 getAccountToken 响应体）:")
            print(f"  {t}")
            print(f"  过期时间: {exp or '无法解析'}")
    elif jwt_in_header:
        for i, t in enumerate(jwt_in_header, 1):
            exp = _jwt_exp(t)
            print(f"  候选{i}（来自请求头，响应体未抓到）:")
            print(f"  {t}")
            print(f"  过期时间: {exp or '无法解析'}")
    elif other_in_header:
        # 头里只有非 JWT 值（如小程序会话 token），不属于本集成，提示而非输出
        print("  响应体和请求头里都没有 JWT —— 检查抓包时小程序是否成功登录")
    else:
        print("  未找到 —— 检查抓包时小程序是否成功登录")
    print()
    print("提示: accessToken 24 小时过期没关系，配置时务必填上 encryptedData，")
    print("      集成会在 token 失效后自动用 encryptedData 换新。")
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("用法: uv run --with mitmproxy python tools/extract_token.py <抓包文件.flows>")
        sys.exit(1)
    main(sys.argv[1])
