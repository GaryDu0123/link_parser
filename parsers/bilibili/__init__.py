import json
import re
from datetime import datetime, timezone
from re import Match
from typing import List, Optional

from hoshino import logger

from ... import settings
from ...exception import ParseException
from ..base import BaseParser, handle
from ..data import ParseResult, Platform
from ..utils import beijing_time, can_send_video, join, make_card, number, truncate
from . import models
from .api import HEADERS, BilibiliApi

_API = "https://api.bilibili.com"
_LIVE_API = "https://api.live.bilibili.com"

# 分 P: 链接后面的 ?p=2
_PAGE = r"(?:\S*?[?&]p=(?P<page>\d{1,4}))?"
_BVID = r"(?P<bvid>BV[0-9A-Za-z]{10})"

_SEASON_TYPES = {1: "番剧", 2: "电影", 3: "纪录片", 4: "国创", 5: "电视剧", 7: "综艺"}
_LIVE_STATUS = {0: "未开播", 1: "直播中", 2: "轮播中"}


def _labeled(text: str) -> str:
    """1828.1万追番 -> 追番：1828.1万"""
    return re.sub(r"^([\d.]+[万亿]?)(\D+)$", r"\2：\1", text)


class BilibiliParser(BaseParser):
    platform = Platform(name="bilibili", display_name="哔哩哔哩")

    def __init__(self):
        super().__init__()
        self.headers = HEADERS.copy()
        self.api = BilibiliApi(self.client)

    def create_image(self, url: str):
        url = url.replace("http://", "https://", 1)
        # 原图经常有几 MB, 让 B 站转成 jpg 并限制宽度; 动图要保留原图
        if ".hdslb.com/" in url and "@" not in url and not url.endswith(".gif"):
            url += "@1600w.jpg"
        return super().create_image(url)

    # https://b23.tv/1QV8IaP
    @handle("b23.tv", r"b23\.tv/[0-9A-Za-z]+")
    @handle("bili", r"bili(?:22|23|33|2233)\.cn/[0-9A-Za-z]+")
    async def _parse_short_link(self, searched: Match):
        return await self.parse_with_redirect(f"https://{searched.group(0)}")

    # ---------- 视频 ----------

    # https://www.bilibili.com/video/BV18RUQzTEgC?p=2
    @handle("/BV", r"bilibili\.com(?:/zh-Hans)?(?:/video|/s/video)?/" + _BVID + _PAGE)
    # https://www.bilibili.com/list/watchlater?bvid=BV18RUQzTEgC
    @handle("bvid=", r"bilibili\.com/\S*?[?&]bvid=" + _BVID + _PAGE)
    # 整条消息只有 BV 号, 后面可以加分 P
    @handle("BV", r"^\s*" + _BVID + r"(?:\s+(?P<page>\d{1,4}))?\s*$")
    async def _parse_bv(self, searched: Match):
        return await self.parse_video(int(searched.group("page") or 1), bvid=searched.group("bvid"))

    # https://www.bilibili.com/video/av170001
    @handle("/av", r"bilibili\.com(?:/video)?/av(?P<aid>\d+)" + _PAGE)
    @handle("av", r"^\s*av(?P<aid>\d{5,})(?:\s+(?P<page>\d{1,4}))?\s*$")
    async def _parse_av(self, searched: Match):
        return await self.parse_video(int(searched.group("page") or 1), aid=searched.group("aid"))

    async def parse_video(self, page: int = 1, **video_id) -> ParseResult:
        info = await self.api.get(f"{_API}/x/web-interface/view", models.VideoInfo, **video_id)
        if info.redirect_url:
            matched = self.match(info.redirect_url)
            if matched and matched[0].startswith("/bangumi"):
                return await self.parse(*matched)

        index = page - 1 if 1 <= page <= len(info.pages) else 0
        link = f"https://www.bilibili.com/video/av{info.aid}"
        if len(info.pages) > 1:
            link += f"?p={index + 1}"
        result = self.result(author=info.owner.name, card=self._video_card(info, index), link=link, cover_first=True)
        url = await self._get_video_url(info.bvid, info.pages[index]) if info.pages else None
        if url is None:
            result.contents.append(self.create_image(info.pic))
        else:
            result.contents.append(self.create_video(url, info.pic, info.pages[index].duration))
        return result

    @staticmethod
    def _video_card(info: models.VideoInfo, index: int) -> str:
        stat = info.stat
        date = beijing_time(datetime.fromtimestamp(info.pubdate, timezone.utc))
        return make_card(
            f"标题：{info.title}",
            f"小标题：P{index + 1}/{len(info.pages)} {info.pages[index].part}" if len(info.pages) > 1 else None,
            join(f"UP：{info.owner.name}", f"日期：{date}"),
            join(f"播放：{number(stat.view)}", f"弹幕：{number(stat.danmaku)}", f"收藏：{number(stat.favorite)}"),
            join(f"点赞：{number(stat.like)}", f"硬币：{number(stat.coin)}", f"评论：{number(stat.reply)}"),
            desc=info.desc,
        )

    async def _get_video_url(self, bvid: str, part: models.VideoPage) -> Optional[str]:
        """不超过大小限制的最高清晰度; 无法观看时返回 None"""
        if not can_send_video(self.platform, part.duration):
            return ""  # 不会下载, 不用获取地址
        url = None
        for quality in ({"qn": 64, "high_quality": 1}, {"qn": 16}):  # 720P, 360P
            try:
                # platform=html5 返回音视频合一的 mp4, 不需要登录和 ffmpeg
                play = await self.api.get(f"{_API}/x/player/playurl", models.PlayUrl,
                                          bvid=bvid, cid=part.cid, platform="html5", **quality)
            except ParseException as e:
                logger.info(f"无法获取 {bvid} 的视频, 可能需要付费或充电: {e}")
                return url
            if not play.durl:
                return url
            url = play.durl[0].url
            if play.durl[0].size <= settings.MAX_VIDEO_MB * 1024 * 1024:
                break
        return url

    # ---------- 番剧、电影和课程 ----------

    # https://www.bilibili.com/bangumi/play/ep733316
    # https://www.bilibili.com/bangumi/play/ss28747
    @handle("/bangumi/play", r"bilibili\.com/bangumi/play/(?P<kind>ep|ss)(?P<id>\d+)")
    async def _parse_bangumi(self, searched: Match):
        kind, _id = searched.group("kind", "id")
        return await self.parse_season(**{"ep_id" if kind == "ep" else "season_id": _id})

    # https://www.bilibili.com/bangumi/media/md28223043
    @handle("/bangumi/media", r"bilibili\.com/bangumi/media/md(?P<id>\d+)")
    async def _parse_media(self, searched: Match):
        review = await self.api.get(f"{_API}/pgc/review/user", models.MediaReview, media_id=searched.group("id"))
        return await self.parse_season(season_id=review.media.season_id)

    async def parse_season(self, **season_id) -> ParseResult:
        """番剧有版权限制, 只发送信息和封面"""
        season = await self.api.get(f"{_API}/pgc/view/web/season", models.Season, **season_id)
        episode = next((e for e in season.episodes if str(e.id) == str(season_id.get("ep_id"))), None)
        title = (episode.share_copy if episode else "") or season.season_title or season.title
        kind = _SEASON_TYPES.get(season.type)
        styles = "、".join(season.styles)
        return self.result(
            card=make_card(
                f"标题：{title}",
                join(f"类型：{kind}" if kind else None, f"风格：{styles}" if styles else None),
                join(
                    f"评分：{season.rating.score}" if season.rating else None,
                    f"播放：{number(season.stat.views)}" if season.stat else None,
                    _labeled(season.stat.follow_text) if season.stat else None,
                ),
                f"更新：{season.new_ep.desc}" if season.new_ep and season.new_ep.desc else None,
                desc=season.evaluate,
            ),
            cover_first=True,
            link="https://www.bilibili.com/bangumi/play/"
                 + (f"ep{episode.id}" if episode else f"ss{season.season_id}"),
            contents=self.create_images([(episode.cover if episode else "") or season.cover]),
        )

    # https://www.bilibili.com/cheese/play/ss556
    @handle("/cheese/play", r"bilibili\.com/cheese/play/(?P<kind>ep|ss)(?P<id>\d+)")
    async def _parse_course(self, searched: Match):
        kind, _id = searched.group("kind", "id")
        course = await self.api.get(f"{_API}/pugv/view/web/season", models.Course,
                                    **{"ep_id" if kind == "ep" else "season_id": _id})
        return self.result(
            card=make_card(
                f"标题：{course.title}",
                f"UP：{course.up_info.uname}" if course.up_info else None,
                join("类型：课程", f"课时：{course.ep_count}", _labeled(course.stat.play_desc) if course.stat else None),
                desc=course.subtitle,
            ),
            cover_first=True,
            link=f"https://www.bilibili.com/cheese/play/{kind}{_id}",
            contents=self.create_images([course.cover]),
        )

    # ---------- 直播 ----------

    # https://live.bilibili.com/23585383
    @handle("live.bilibili.com", r"live\.bilibili\.com/(?:blanc/|h5/)?(?P<room_id>\d+)")
    async def _parse_live(self, searched: Match):
        room = await self.api.get(f"{_LIVE_API}/room/v1/Room/get_info", models.LiveRoom,
                                  room_id=searched.group("room_id"))
        anchor = await self.api.get(f"{_LIVE_API}/live_user/v1/Master/info", models.AnchorInfo, uid=room.uid)
        # 直播中优先显示实时画面
        images = [room.keyframe, room.user_cover] if room.live_status == 1 else [room.user_cover, room.keyframe]
        return self.result(
            card=make_card(
                f"标题：{room.title}",
                f"主播：{anchor.info.uname}",
                join(
                    f"状态：{_LIVE_STATUS.get(room.live_status, '未知')}",
                    f"分区：{room.parent_area_name}/{room.area_name}" if room.area_name else None,
                    f"人气：{number(room.online)}" if room.online else None,
                ),
            ),
            cover_first=True,
            link=f"https://live.bilibili.com/{searched.group('room_id')}",
            contents=self.create_images([i for i in images if i][:1]),
        )

    # ---------- 动态和专栏 ----------

    # https://t.bilibili.com/1120105154190770281
    @handle("t.bilibili.com", r"(?<![\w-])t\.bilibili\.com/(?:h5/dynamic/detail/)?(?P<id>\d+)(?P<old>\?(?:\S*&)?type=2\b)?")
    # https://www.bilibili.com/opus/998440765151510535
    @handle("/opus/", r"bilibili\.com/opus/(?P<id>\d+)")
    # https://m.bilibili.com/dynamic/1120105154190770281
    @handle("/dynamic/", r"bilibili\.com/dynamic/(?P<id>\d+)")
    async def _parse_dynamic(self, searched: Match):
        # 旧版图文动态的链接带有 type=2, 其中的数字不是动态 id
        if searched.groupdict().get("old"):
            return await self.parse_dynamic(rid=searched.group("id"), type=2)
        return await self.parse_dynamic(id=searched.group("id"))

    async def parse_dynamic(self, **dynamic_id) -> ParseResult:
        dynamic = await self.api.get(f"{_API}/x/polymer/web-dynamic/v1/detail", models.Dynamic,
                                     features="itemOpusStyle", **dynamic_id)
        result = await self._collect_dynamic(dynamic.item)
        if not result.link:
            result.link = f"https://t.bilibili.com/{dynamic.item.id_str}"
        return result

    async def _collect_dynamic(self, item: models.DynamicItem) -> ParseResult:
        author = item.modules.module_author
        content = item.modules.module_dynamic or models.DynamicContent()
        text = content.desc.text if content.desc else ""
        major = content.major or {}
        kind = major.get("type", "")[len("MAJOR_TYPE_"):].lower()
        body = major.get(kind) or {}

        if kind == "archive":
            result = await self.parse_video(bvid=body["bvid"])
            if text:
                result.card = f"动态：{truncate(text)}\n{result.card}"
            return result
        if kind == "live_rcmd":
            body = json.loads(body["content"])["live_play_info"]

        summary = (body.get("summary") or {}).get("text") or body.get("desc") or ""
        result = self.result(
            author=author.name if author else None,
            title=body.get("title"),
            # 内容被删除时只有 tips
            text=text or summary.replace("[图片]", "") or body.get("tips"),
            contents=self.create_images(self._dynamic_images(body)),
        )
        if item.orig:
            result.repost = await self._collect_dynamic(item.orig)
        return result

    @staticmethod
    def _dynamic_images(body: dict) -> List[str]:
        if body.get("pics"):
            return [p["url"] for p in body["pics"]]
        if body.get("items"):
            return [p["src"] for p in body["items"]]
        return body.get("covers") or ([body["cover"]] if body.get("cover") else [])

    # https://www.bilibili.com/read/cv523868
    @handle("/read/", r"bilibili\.com/read/(?:cv|mobile/|(?:mobile|native)\?(?:\S*?&)?id=)(?P<id>\d+)")
    async def _parse_article(self, searched: Match):
        _id = searched.group("id")
        # 正文只能从新版的图文动态中取得。B 站随机让一部分访问跳转到新版, 所以多试几次
        for _ in range(5):
            async with self.client(headers=self.ios_headers, follow_redirects=True) as client:
                async with client.stream("GET", f"https://www.bilibili.com/read/cv{_id}/") as response:
                    matched = self.match(str(response.url))
            if matched and matched[0] == "/opus/":
                result = await self.parse(*matched)
                break
        else:
            article = await self.api.get(f"{_API}/x/article/viewinfo", models.Article, id=_id)
            result = self.result(author=article.author_name, title=article.title,
                                 contents=self.create_images(article.origin_image_urls))
        result.link = f"https://www.bilibili.com/read/cv{_id}"
        return result

    # ---------- 收藏夹、合集、系列 ----------

    # https://space.bilibili.com/396886341/favlist?fid=311147541
    @handle("/favlist", r"bilibili\.com/\d+/favlist\?(?:\S*?&)?fid=(?P<id>\d+)")
    # https://www.bilibili.com/medialist/detail/ml311147541
    @handle("list/", r"bilibili\.com/(?:medialist/detail|medialist/play|list)/ml(?P<id>\d+)")
    async def _parse_favorite(self, searched: Match):
        favorite = await self.api.get(f"{_API}/x/v3/fav/resource/list", models.Favorite,
                                      media_id=searched.group("id"), ps=10, pn=1)
        info = favorite.info
        return self._collect_list("收藏夹", info.title, info.upper.name, info.media_count, "", info.cover,
                                  favorite.medias, f"https://www.bilibili.com/list/ml{searched.group('id')}")

    # https://space.bilibili.com/8047632/lists/413472?type=season
    @handle("/lists/", r"space\.bilibili\.com/(?P<mid>\d+)/lists/(?P<id>\d+)(?:\?(?:\S*?&)?type=(?P<type>\w+))?")
    # https://space.bilibili.com/8047632/channel/collectiondetail?sid=413472
    @handle("/channel/", r"space\.bilibili\.com/(?P<mid>\d+)/channel/(?P<type>series|collection)detail"
                         r"\?(?:\S*?&)?sid=(?P<id>\d+)")
    async def _parse_collection(self, searched: Match):
        mid, _id = searched.group("mid", "id")
        kind = "series" if searched.group("type") == "series" else "season"
        if kind == "series":
            meta = (await self.api.get(f"{_API}/x/series/series", models.Series, series_id=_id)).meta
            videos = await self.api.get(f"{_API}/x/series/archives", models.SeriesVideos,
                                        mid=mid, series_id=_id, pn=1, ps=10)
        else:
            videos = await self.api.get(f"{_API}/x/polymer/web-space/seasons_archives_list", models.Collection,
                                        mid=mid, season_id=_id, page_num=1, page_size=10)
            meta = videos.meta
        owner = await self.api.get(f"{_API}/x/web-interface/card", models.UserCard, mid=mid)
        return self._collect_list("合集", meta.name, owner.card.name, meta.total, meta.description, meta.cover,
                                  videos.archives, f"https://space.bilibili.com/{mid}/lists/{_id}?type={kind}")

    def _collect_list(self, kind: str, title: str, author: str, total: int, desc: str, cover: str,
                      videos: Optional[List[models.ListedVideo]], link: str) -> ParseResult:
        title = title[len("合集·"):] if title.startswith("合集·") else title
        titles = "\n".join(f"{i}. {v.title}" for i, v in enumerate(videos or [], 1))
        return self.result(
            card=make_card(
                make_card(f"{kind}：{title}", join(f"UP：{author}", f"视频数：{total}"), desc=desc),
                truncate(titles),
            ),
            link=link,
            cover_first=True,
            contents=self.create_images([cover] if cover else []),
        )

    # ---------- 用户和音频 ----------

    # https://space.bilibili.com/396886341
    # https://m.bilibili.com/space/3546835503286361
    @handle("space.bilibili.com", r"space\.bilibili\.com/(?P<mid>\d+)(?!\d|/favlist|/lists/|/channel/)")
    @handle("bilibili.com/space", r"bilibili\.com/space/(?P<mid>\d+)")
    async def _parse_user(self, searched: Match):
        user = await self.api.get(f"{_API}/x/web-interface/card", models.UserCard, mid=searched.group("mid"))
        return self.result(
            card=make_card(
                f"UP：{user.card.name}",
                join(f"粉丝：{number(user.follower)}", f"获赞：{number(user.like_num)}", f"投稿：{user.archive_count}"),
                f"签名：{user.card.sign}" if user.card.sign else None,
            ),
            cover_first=True,
            link=f"https://space.bilibili.com/{searched.group('mid')}",
            contents=self.create_images([user.card.face]),
        )

    # https://www.bilibili.com/audio/au13598
    @handle("/audio/", r"bilibili\.com/audio/au(?P<id>\d+)")
    async def _parse_audio(self, searched: Match):
        audio = await self.api.get("https://www.bilibili.com/audio/music-service-c/web/song/info", models.Audio,
                                   sid=searched.group("id"))
        stat = audio.statistic or models.AudioStat()
        return self.result(
            card=make_card(
                f"标题：{audio.title}",
                f"UP：{audio.author or audio.uname}",
                join("类型：音频", f"播放：{number(stat.play)}", f"收藏：{number(stat.collect)}"),
                desc=audio.intro,
            ),
            cover_first=True,
            link=f"https://www.bilibili.com/audio/au{searched.group('id')}",
            contents=self.create_images([audio.cover] if audio.cover else []),
        )
