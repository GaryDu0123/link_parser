import asyncio
import hashlib
import os
import time
import uuid

import httpx

from . import settings
from .constants import DOWNLOAD_TIMEOUT
from .exception import DownloadException, TooLargeException
from .network import new_client
from .parsers.data import ImageContent, MediaContent, VideoContent

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "cache")
_MB = 1024 * 1024
_RETRIES = 2


async def _stream(media: MediaContent, max_mb: float):
    """边下载边检查大小"""
    async with new_client(media.use_proxy, timeout=DOWNLOAD_TIMEOUT, follow_redirects=True) as client:
        async with client.stream("GET", media.url, headers=media.headers) as response:
            response.raise_for_status()
            size = int(response.headers.get("Content-Length") or 0)
            if size > max_mb * _MB:
                raise TooLargeException(f"{size / _MB:.1f} MB")
            received = 0
            async for chunk in response.aiter_bytes(256 * 1024):
                received += len(chunk)
                if received > max_mb * _MB:
                    raise TooLargeException(f"超过 {max_mb} MB")
                yield chunk
            if not received:
                raise DownloadException("内容为空")


async def _retry(func, media: MediaContent, *args):
    for i in range(_RETRIES):
        try:
            return await func(media, *args)
        except (httpx.HTTPError, httpx.InvalidURL) as e:
            if i == _RETRIES - 1:
                raise DownloadException(f"{media.url} 下载失败: {e!r}") from e
            await asyncio.sleep(1)


async def _read(media: MediaContent) -> bytes:
    return b"".join([chunk async for chunk in _stream(media, settings.MAX_IMAGE_MB)])


async def _save(media: MediaContent, path: str):
    # 先写临时文件再改名, 避免把没下载完的文件当成缓存
    tmp = f"{path}.{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp, "wb") as f:
            async for chunk in _stream(media, settings.MAX_VIDEO_MB):
                f.write(chunk)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


async def fetch_image(image: ImageContent) -> bytes:
    return await _retry(_read, image)


async def fetch_video(video: VideoContent) -> str:
    """返回视频文件的绝对路径"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, hashlib.md5(video.url.encode()).hexdigest() + ".mp4")
    if os.path.exists(path):
        os.utime(path)
    else:
        await _retry(_save, video, path)
    return path


def clean_cache():
    if not os.path.isdir(CACHE_DIR):
        return
    deadline = time.time() - settings.CACHE_HOURS * 3600
    for entry in os.scandir(CACHE_DIR):
        try:
            if entry.stat().st_mtime < deadline:
                os.remove(entry.path)
        except OSError:
            continue  # QQ 端可能还在读取, 下次再删
