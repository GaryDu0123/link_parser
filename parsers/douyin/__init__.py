from re import Match

from ...exception import ParseException
from ..base import BaseParser, handle
from ..data import Platform
from ..utils import split_title
from .aweme import decoder


class DouyinParser(BaseParser):
    platform = Platform(name="douyin", display_name="抖音")

    def __init__(self):
        super().__init__()
        self.headers.update(
            {
                "Origin": "https://open.douyin.com",
                "Referer": "https://open.douyin.com/",
            }
        )

    # https://v.douyin.com/_2ljF4AmKL8
    @handle("v.douyin", r"v\.douyin\.com/[a-zA-Z0-9_\-]+")
    @handle("jx.douyin", r"jx\.douyin\.com/[a-zA-Z0-9_\-]+")
    async def _parse_short_link(self, searched: Match):
        return await self.parse_with_redirect(f"https://{searched.group(0)}")

    # https://www.douyin.com/video/7521023890996514083
    # https://www.douyin.com/note/7469411074119322899
    @handle("douyin", r"douyin\.com/[a-z]+/(?P<aweme_id>\d+)")
    @handle("iesdouyin", r"iesdouyin\.com/share/[a-z]+/(?P<aweme_id>\d+)")
    @handle("m.douyin", r"m\.douyin\.com/share/[a-z]+/(?P<aweme_id>\d+)")
    # https://jingxuan.douyin.com/m/video/7574300896016862490?app=yumme&utm_source=copy_link
    @handle("jingxuan.douyin", r"jingxuan\.douyin\.com/m/[a-z]+/(?P<aweme_id>\d+)")
    async def _parse_douyin(self, searched: Match):
        return await self.parse_aweme(searched.group("aweme_id"))

    async def parse_aweme(self, aweme_id: str):
        async with self.client(headers=self.headers, follow_redirects=True) as client:
            response = await client.get(
                "https://www.douyin.com/aweme/v1/web/aweme/detail/",
                params={"aweme_id": aweme_id, "aid": "6383"},
            )
            response.raise_for_status()
        if not response.content:
            raise ParseException("抖音没有返回数据, 可能被风控")
        aweme = decoder.decode(response.content).aweme_detail
        if aweme is None:
            raise ParseException("作品已删除或不可见")

        # 没有单独的标题, 用文案的第一行
        title, text = split_title(aweme.share_info.text)
        result = self.result(author=aweme.author.nickname, title=title, text=text)
        # 实况图只取静态图, 不发送其中的短视频
        if aweme.images:
            result.contents.extend(self.create_images([i.url_list[-1] for i in aweme.images if i.url_list]))
            result.link = f"https://www.douyin.com/note/{aweme_id}"
        elif aweme.video:
            video = aweme.video
            result.contents.append(self.create_video(video.play_addr.url, video.cover_url, video.duration / 1000))
            result.cover_first = True
            result.link = f"https://www.douyin.com/video/{aweme_id}"
        return result
