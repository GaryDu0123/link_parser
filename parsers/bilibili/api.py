"""B 站的网页接口。不需要登录, 但必须带上访问首页时得到的 Cookie, 否则返回 HTTP 412"""
from typing import Callable, Dict, Optional, Type, TypeVar

from httpx import AsyncClient
from msgspec import Raw, Struct
from msgspec.json import Decoder, decode

from ... import settings
from ...exception import ParseException

T = TypeVar("T")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/143.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
}

# 被风控时返回的 code, 换一份 Cookie 后可能恢复
_RISK_CODES = (-352, -412, -509, -799)


class _Response(Struct):
    code: int
    message: Optional[str] = None
    data: Raw = Raw(b"null")
    result: Raw = Raw(b"null")
    """番剧接口把数据放在这里"""


_decoder = Decoder(_Response)


class BilibiliApi:
    def __init__(self, new_client: Callable[..., AsyncClient]):
        self._new_client = new_client
        self._cookies: Dict[str, str] = {}

    async def _refresh_cookies(self):
        async with self._new_client(headers=HEADERS) as client:
            async with client.stream("GET", "https://www.bilibili.com/") as response:
                self._cookies = dict(response.cookies)
        for item in settings.BILI_COOKIE.split(";"):
            name, _, value = item.strip().partition("=")
            if value:
                self._cookies[name] = value

    async def get(self, url: str, data_type: Type[T], **params) -> T:
        reason = ""
        for retry in (False, True):
            if retry or not self._cookies:
                await self._refresh_cookies()
            async with self._new_client(headers=HEADERS, cookies=self._cookies) as client:
                response = await client.get(url, params=params)
            if response.status_code == 412:
                reason = "HTTP 412"
                continue
            response.raise_for_status()
            body = _decoder.decode(response.content)
            if body.code in _RISK_CODES:
                reason = f"{body.code} {body.message}"
                continue
            data = body.data if bytes(body.data) != b"null" else body.result
            if body.code != 0 or bytes(data) == b"null":
                raise ParseException(f"B 站返回 {body.code}: {body.message}")
            return decode(data, type=data_type)
        raise ParseException(f"被 B 站风控: {reason}")
