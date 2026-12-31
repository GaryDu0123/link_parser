from math import ceil
from re import Match
from time import time
from uuid import uuid4

from bs4 import BeautifulSoup

from ...exception import ParseException
from ..base import BaseParser, handle
from ..data import Platform
from . import article, common, show


class WeiBoParser(BaseParser):
    platform = Platform(name="weibo", display_name="微博")

    def __init__(self):
        super().__init__()
        self.headers.update(
            {
                "accept": (
                    "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
                    "image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9"
                ),
                "referer": "https://weibo.com/",
            }
        )

    # https://weibo.com/tv/show/1034:5007449447661594?mid=5007452630158934
    @handle("weibo.com/tv", r"weibo\.com/tv/show/\d{4}:\d+\?mid=(?P<mid>\d+)")
    async def _parse_weibo_tv(self, searched: Match):
        return await self.parse_weibo_id(self._mid2id(searched.group("mid")))

    # https://video.weibo.com/show?fid=1034:5145615399845897
    @handle("video.weibo", r"video\.weibo\.com/show\?fid=(?P<fid>\d+:\d+)")
    async def _parse_video_weibo(self, searched: Match):
        return await self.parse_fid(searched.group("fid"))

    # https://m.weibo.cn/status/5234367615996775
    # https://m.weibo.cn/detail/4976424138313924
    # https://m.weibo.cn/{uid}\d+/{wid}[0-9a-zA-Z]+/qq
    @handle("m.weibo.cn", r"weibo\.cn/(?:status|detail|\d+)/(?P<wid>[0-9a-zA-Z]+)")
    # https://weibo.com/7207262816/P5kWdcfDe
    @handle("weibo.com", r"weibo\.com/\d+/(?P<wid>[0-9a-zA-Z]+)")
    async def _parse_m_weibo_cn(self, searched: Match):
        return await self.parse_weibo_id(searched.group("wid"))

    # https://mapp.api.weibo.cn/fx/233911ddcc6bffea835a55e725fb0ebc.html
    @handle("mapp.api.weibo", r"mapp\.api\.weibo\.cn/fx/[0-9A-Za-z]+\.html")
    async def _parse_mapp_api_weibo(self, searched: Match):
        return await self.parse_with_redirect(f"https://{searched.group(0)}")

    # https://weibo.com/ttarticle/p/show?id=2309404962180771742222
    # https://weibo.com/ttarticle/x/m/show#/id=2309404962180771742222
    @handle("weibo.com/ttarticle", r"id=(?P<id>\d+)")
    # https://card.weibo.com/article/m/show/id/2309404962180771742222
    @handle("weibo.com/article", r"/id/(?P<id>\d+)")
    async def _parse_article(self, searched: Match):
        return await self.parse_article(searched.group("id"))

    async def parse_article(self, _id: str):
        async with self.client(headers=self.headers) as client:
            response = await client.get(
                "https://card.weibo.com/article/m/aj/detail",
                params={"_rid": str(uuid4()), "id": _id, "_t": int(time() * 1000)},
            )
            response.raise_for_status()
        detail = article.decoder.decode(response.content)
        if detail.msg != "success":
            raise ParseException(f"微博文章请求失败: {detail.msg}")

        result = self.result(title=detail.data.title, author=detail.data.userinfo.screen_name,
                             link=f"https://card.weibo.com/article/m/show/id/{_id}")
        for element in BeautifulSoup(detail.data.content, "html.parser").find_all(["p", "img"]):
            if element.name == "p":
                text = element.get_text(strip=True).replace("\u200b", "")  # 去除零宽空格
                if text:
                    result.graphics.append(text)
            elif element.get("src"):
                result.graphics.append(self.create_image(element["src"]))
        return result

    async def parse_fid(self, fid: str):
        """解析 show (带 fid)"""
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            **self.headers,
            "referer": f"https://h5.video.weibo.com/show/{fid}",
        }
        async with self.client(headers=headers) as client:
            response = await client.post(
                f"https://h5.video.weibo.com/api/component?page=/show/{fid}",
                content='data={"Component_Play_Playinfo":{"oid":"' + fid + '"}}',
            )
            response.raise_for_status()
        info = show.decoder.decode(response.content).data.Component_Play_Playinfo
        return self.result(
            author=info.reward.user.name,
            # 没有标题的视频, 接口会用 "某某的微博视频" 代替
            title=None if info.title.endswith("的微博视频") else info.title,
            text=info.clean_text,
            contents=[self.create_video(info.video_url, info.cover_url, info.duration_time)],
            link=f"https://video.weibo.com/show?fid={fid}",
        )

    async def parse_weibo_id(self, weibo_id: str):
        """解析微博 id (无 Cookie + 伪装 XHR + 不跟随重定向)"""
        headers = {
            **self.headers,
            "accept": "application/json, text/plain, */*",
            "referer": f"https://m.weibo.cn/detail/{weibo_id}",
            "origin": "https://m.weibo.cn",
            "x-requested-with": "XMLHttpRequest",
            "mweibo-pwa": "1",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        async with self.client(headers=headers) as client:
            # 加时间戳参数, 减少被缓存命中的概率
            response = await client.get(f"https://m.weibo.cn/statuses/show?id={weibo_id}&_={int(time() * 1000)}")
        if response.status_code != 200:
            raise ParseException(f"微博返回 HTTP {response.status_code}, 可能被风控")
        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type:
            raise ParseException(f"微博没有返回数据, 可能被风控或内容不可见({content_type})")
        weibo = common.decoder.decode(response.content)
        if weibo.data is None:
            raise ParseException(f"微博不存在或不可见: {weibo.msg}")
        result = self._collect_result(weibo.data)
        result.link = f"https://m.weibo.cn/status/{weibo_id}"
        return result

    def _collect_result(self, data: common.WeiboData):
        result = self.result(
            title=data.title,
            text=data.text_content,
            author=data.user.screen_name if data.user else None,
        )
        if data.video_url:
            result.contents.append(self.create_video(data.video_url, data.cover_url, data.duration))
        result.contents.extend(self.create_images(data.image_urls))
        if data.retweeted_status:
            result.repost = self._collect_result(data.retweeted_status)
        return result

    @staticmethod
    def _base62_encode(number: int) -> str:
        alphabet = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if number == 0:
            return "0"
        result = ""
        while number > 0:
            result = alphabet[number % 62] + result
            number //= 62
        return result

    def _mid2id(self, mid: str) -> str:
        """将微博 mid 转换为 id: 从右往左每 7 位一组, 各自转为 base62"""
        mid = mid[::-1]
        size = ceil(len(mid) / 7)
        result = []
        for i in range(size):
            s = self._base62_encode(int(mid[i * 7: (i + 1) * 7][::-1]))
            # 除最高位的一组外, 不足 4 位时补零
            result.append(s.rjust(4, "0") if i < size - 1 else s)
        return "".join(reversed(result))
