import asyncio
import time
from typing import Dict, List, Tuple

import httpx
from aiocqhttp.exceptions import NetworkError
from nonebot import Message

from hoshino import Service, config
from hoshino.typing import CQEvent, HoshinoBot

from . import message, settings
from .download import clean_cache, fetch_image, fetch_video
from .exception import DownloadException, ParseException, TooLargeException
from .matcher import Link, find_link
from .parsers import ParseResult, VideoContent
from .parsers.utils import can_send_video

sv_help = """
在群里发送下列平台的作品链接或分享卡片, 会自动发出文字、图片和视频:
B站、抖音、小红书、微博、快手、X(推特)、贴吧、公众号、米游社、Steam、YouTube
B站还支持 BV 号、番剧、直播、动态、专栏、收藏夹、合集和用户主页
""".strip()

sv = Service("link-parser", help_=sv_help, bundle="通用", enable_on_default=True)

# 限制同时处理的链接数, 避免占满带宽
_working = asyncio.Semaphore(3)
_recent: Dict[Tuple[int, str], float] = {}


def _is_repeated(group_id: int, link: str) -> bool:
    now = time.time()
    for key in [k for k, t in _recent.items() if now - t > settings.REPEAT_SECONDS]:
        del _recent[key]
    repeated = (group_id, link) in _recent
    _recent[(group_id, link)] = now
    return repeated


async def _submit(sending) -> bool:
    """返回消息是否已经交给 QQ 端"""
    try:
        await sending
        return True
    except NetworkError as e:
        # QQ 端没有及时响应, 但消息很可能已经发出, 重发会造成刷屏
        sv.logger.warning(f"消息已提交, 但没有等到 QQ 端的响应: {e!r}")
        return True
    except Exception as e:
        sv.logger.warning(f"消息发送失败: {e!r}")
        return False


async def _fetch_images(images: list) -> List[bytes]:
    results = await asyncio.gather(*(fetch_image(i) for i in images), return_exceptions=True)
    for e in results:
        if isinstance(e, Exception):
            sv.logger.warning(f"图片下载失败: {e}")
    return [r for r in results if isinstance(r, bytes)]


async def _send_images(bot: HoshinoBot, ev: CQEvent, images: List[bytes]):
    names = config.NICKNAME
    name = names if isinstance(names, str) else next(iter(names), "bot")
    nodes = message.forward_nodes(images, name, ev.self_id)
    if not await _submit(bot.send_group_forward_msg(self_id=ev.self_id, group_id=ev.group_id, messages=nodes)):
        # QQ 端不支持合并转发时, 改为一条普通消息
        await _submit(bot.send(ev, Message([message.image_segment(i) for i in images])))


async def _send_video(bot: HoshinoBot, ev: CQEvent, video: VideoContent):
    # 发不出视频时不在群里提示
    try:
        path = await fetch_video(video)
    except TooLargeException as e:
        sv.logger.info(f"视频太大, 不发送: {e}")
        return
    except DownloadException as e:
        sv.logger.warning(f"视频下载失败: {e}")
        return
    if not await _submit(bot.send(ev, Message(message.video_segment(path)))):
        sv.logger.error("如果 QQ 端和 bot 不在同一台电脑, 请把 settings.py 中的 VIDEO_BY 改为 \"base64\"")


async def _send_result(bot: HoshinoBot, ev: CQEvent, result: ParseResult, show_link: bool):
    images = message.images_of(result)
    videos = message.videos_of(result)
    notes = []
    if result.sensitive and not settings.SEND_SENSITIVE and (images or videos):
        notes.append("含有敏感内容，只显示文字")
        images, videos = [], []

    if len(images) > settings.MAX_IMAGES:
        notes.append(f"共 {len(images)} 张图片，只显示前 {settings.MAX_IMAGES} 张")
        images = images[:settings.MAX_IMAGES]

    pictures = await _fetch_images(images)
    if len(pictures) <= settings.DIRECT_IMAGES:
        preview, forward = pictures, []
    else:
        preview, forward = pictures[:1], pictures
    if not preview:
        preview = await _fetch_images([v.cover for v in videos[:1] if v.cover])

    text = [message.text_segment(message.render_text(result, notes, show_link))]
    pictures = [message.image_segment(i) for i in preview]
    segments = pictures + text if result.cover_first else text + pictures
    if not await _submit(bot.send(ev, Message(segments))) and preview:
        await _submit(bot.send(ev, Message(text)))
    if forward:
        await _send_images(bot, ev, forward)
    to_send = [v for v in videos if can_send_video(result.platform, v.duration)]
    for video in to_send[:settings.MAX_VIDEOS]:
        await _send_video(bot, ev, video)


async def _handle(bot: HoshinoBot, ev: CQEvent, link: Link):
    try:
        result = await link.parse()
    except (ParseException, httpx.HTTPError) as e:
        # 不在群里提示, 避免打扰聊天
        sv.logger.warning(f"{link.text} 解析失败: {e!r}")
        return
    await _send_result(bot, ev, result, link.show_link)


@sv.on_message("group")
async def parse_link(bot: HoshinoBot, ev: CQEvent):
    if ev.user_id == ev.self_id:
        return
    link = find_link(ev.message)
    if not link or _is_repeated(ev.group_id, link.text):
        return
    sv.logger.info(f"群 {ev.group_id} 的 {ev.user_id} 发送了 {link.text}")
    async with _working:
        await _handle(bot, ev, link)


@sv.scheduled_job("interval", hours=1)
async def clean_cache_job():
    clean_cache()
