import asyncio
from datetime import datetime
from re import Match
from typing import List, Optional

from httpx import AsyncClient, HTTPError
from msgspec import MsgspecError, Struct
from msgspec.json import Decoder

from hoshino import logger

from ..exception import ParseException
from .base import BaseParser, handle
from .data import Platform
from .utils import beijing_time, join, make_card, number

_API = "https://www.youtube.com/youtubei/v1"
_CLIENT = {"clientName": "WEB", "clientVersion": "2.20241201.00.00", "hl": "zh-CN"}
_ID = r"(?P<id>[0-9A-Za-z_-]{11})(?![0-9A-Za-z_-])"


class VideoDetails(Struct):
    title: str = ""
    author: str = ""
    viewCount: Optional[int] = None
    shortDescription: str = ""


class MicroformatRenderer(Struct):
    publishDate: str = ""
    likeCount: Optional[int] = None
    """作者隐藏点赞数时没有"""


class Microformat(Struct):
    playerMicroformatRenderer: MicroformatRenderer


class PlayabilityStatus(Struct):
    reason: str = ""


class Player(Struct):
    videoDetails: Optional[VideoDetails] = None
    microformat: Optional[Microformat] = None
    playabilityStatus: Optional[PlayabilityStatus] = None


# ---------- 评论数在评论区的标题里 ----------

class Run(Struct):
    text: str


class Text(Struct):
    runs: List[Run] = []


class PanelTitle(Struct):
    contextualInfo: Optional[Text] = None


class PanelHeader(Struct):
    engagementPanelTitleHeaderRenderer: Optional[PanelTitle] = None


class PanelSection(Struct):
    panelIdentifier: Optional[str] = None
    header: Optional[PanelHeader] = None


class Panel(Struct):
    engagementPanelSectionListRenderer: Optional[PanelSection] = None


class WatchPage(Struct):
    engagementPanels: List[Panel] = []


class Embed(Struct):
    title: Optional[str] = None
    author_name: str = ""


player_decoder = Decoder(Player, strict=False)
page_decoder = Decoder(WatchPage)
embed_decoder = Decoder(Embed)


class YouTubeParser(BaseParser):
    """只有文字和封面: 下载视频需要 yt-dlp, 它已经不支持 Python 3.8"""

    platform = Platform(name="youtube", display_name="YouTube")

    # https://www.youtube.com/watch?v=dQw4w9WgXcQ
    # https://www.youtube.com/shorts/xxxxxxxxxxx
    @handle("youtube.com/", r"youtube\.com/(?:watch\?(?:[^\s#]*?&)?v=|shorts/|live/)" + _ID)
    # https://youtu.be/dQw4w9WgXcQ
    @handle("youtu.be/", r"youtu\.be/" + _ID)
    async def _parse(self, searched: Match):
        video_id = searched.group("id")
        async with self.client(headers=self.headers) as client:
            player, comments, cover = await asyncio.gather(
                self._get_player(client, video_id),
                self._get_comments(client, video_id),
                self._get_cover(client, video_id),
            )
        video = player.videoDetails
        info = player.microformat.playerMicroformatRenderer if player.microformat else MicroformatRenderer()
        # Python 3.8 不认识表示 UTC 的 Z
        published = info.publishDate.replace("Z", "+00:00")
        date = beijing_time(datetime.fromisoformat(published)) if published else None
        stats = (
            ("播放", number(video.viewCount) if video.viewCount is not None else None),
            ("点赞", number(info.likeCount) if info.likeCount is not None else None),
            ("评论", comments),
        )
        return self.result(
            author=video.author,
            card=make_card(
                f"标题：{video.title}",
                join(f"频道：{video.author}", f"日期：{date}" if date else None),
                join(*(f"{name}：{value}" for name, value in stats if value)),
                desc=video.shortDescription,
            ),
            link=f"https://youtu.be/{video_id}",
            cover_first=True,
            contents=self.create_images([cover]),
        )

    @staticmethod
    async def _request(client: AsyncClient, name: str, video_id: str) -> bytes:
        response = await client.post(
            f"{_API}/{name}?prettyPrint=false", json={"context": {"client": _CLIENT}, "videoId": video_id}
        )
        response.raise_for_status()
        return response.content

    async def _get_player(self, client: AsyncClient, video_id: str) -> Player:
        player = player_decoder.decode(await self._request(client, "player", video_id))
        if player.videoDetails and player.videoDetails.title:
            return player
        # 要求登录时没有视频信息, 改用只有标题和作者的接口
        response = await client.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
        )
        embed = embed_decoder.decode(response.content) if response.status_code == 200 else Embed()
        if not embed.title:
            reason = player.playabilityStatus.reason if player.playabilityStatus else ""
            raise ParseException(f"YouTube: {video_id} {reason or '无法观看'}")
        return Player(VideoDetails(embed.title, embed.author_name))

    async def _get_comments(self, client: AsyncClient, video_id: str) -> Optional[str]:
        """评论数, 例如 246万; 关闭评论时没有"""
        try:
            page = page_decoder.decode(await self._request(client, "next", video_id))
        except (HTTPError, MsgspecError) as e:
            logger.info(f"无法获取 YouTube {video_id} 的评论数: {e!r}")
            return None
        for panel in page.engagementPanels:
            section = panel.engagementPanelSectionListRenderer
            if section and section.panelIdentifier == "engagement-panel-comments-section" and section.header:
                title = section.header.engagementPanelTitleHeaderRenderer
                if title and title.contextualInfo:
                    return "".join(run.text for run in title.contextualInfo.runs)
        return None

    @staticmethod
    async def _get_cover(client: AsyncClient, video_id: str) -> str:
        """部分视频没有高清封面"""
        url = f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg"
        try:
            response = await client.head(url)
            if response.status_code == 200:
                return url
        except HTTPError:
            pass
        return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
