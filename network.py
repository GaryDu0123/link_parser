from httpx import AsyncClient

from . import settings
from .constants import COMMON_TIMEOUT


def new_client(use_proxy: bool, **kwargs) -> AsyncClient:
    """不走代理时, 也不使用系统代理设置"""
    kwargs.setdefault("timeout", COMMON_TIMEOUT)
    if use_proxy:
        return AsyncClient(proxy=settings.PROXY_URL or None, trust_env=not settings.PROXY_URL, **kwargs)
    return AsyncClient(trust_env=False, **kwargs)
