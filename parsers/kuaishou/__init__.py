import re

from httpx import URL

from ...exception import ParseException
from ..base import BaseParser, handle
from ..data import Platform
from ..utils import split_title
from . import states


class KuaiShouParser(BaseParser):
    platform = Platform(name="kuaishou", display_name="快手")

    def __init__(self):
        super().__init__()
        self.ios_headers["Referer"] = "https://v.kuaishou.com/"

    # https://v.kuaishou.com/2yAnzeZ
    @handle("v.kuaishou", r"v\.kuaishou\.com/[A-Za-z\d._?%&+\-=/#]+")
    # https://v.m.chenzhongtech.com/fw/photo/3xburnkmj3auazc
    @handle("chenzhongtech", r"(?:v\.m\.)?chenzhongtech\.com/fw/[A-Za-z\d._?%&+\-=/#]+")
    async def _parse_v_kuaishou(self, searched: re.Match):
        url = f"https://{searched.group(0)}"
        result = await self.parse_page(await self.get_redirect_url(url, self.ios_headers))
        result.link = url.split("?")[0]
        return result

    # https://www.kuaishou.com/short-video/3xhjgcmir24m4nm
    # 电脑版页面里没有作品数据, 换成手机版
    @handle("kuaishou.com/short-video", r"kuaishou\.com/short-video/(?P<photo_id>[A-Za-z\d_-]+)")
    async def _parse_short_video(self, searched: re.Match):
        photo_id = searched.group("photo_id")
        result = await self.parse_page(f"https://v.m.chenzhongtech.com/fw/photo/{photo_id}")
        result.link = f"https://www.kuaishou.com/short-video/{photo_id}"
        return result

    async def parse_page(self, real_url: str):
        # 只访问快手自己的页面, 避免跳转到其他地址
        host = URL(real_url).host
        if not re.search(r"(^|\.)(kuaishou|chenzhongtech|gifshow)\.com$", host):
            raise ParseException(f"跳转到了未知的地址: {host}")
        # /fw/long-video/ 返回结果不一样, 统一替换为 /fw/photo/ 请求
        real_url = real_url.replace("/fw/long-video/", "/fw/photo/")

        async with self.client(headers=self.ios_headers) as client:
            response = await client.get(real_url)
            response.raise_for_status()
        matched = re.search(r"window\.INIT_STATE\s*=\s*(.*?)</script>", response.text, re.S)
        if not matched:
            raise ParseException("页面中没有作品数据, 可能已删除或被风控")
        data_map = states.decoder.decode(matched.group(1).strip().rstrip(";"))
        photo = next((d.photo for d in data_map.values() if d.photo), None)
        if photo is None:
            raise ParseException("页面中没有视频或图片")

        # 没有单独的标题, 用文案的第一行
        title, text = split_title(photo.caption)
        result = self.result(author=photo.name, title=title, text=text)
        if photo.img_urls:
            result.contents.extend(self.create_images(photo.img_urls))
        elif photo.video_url:
            result.contents.append(self.create_video(photo.video_url, photo.cover_url, photo.duration / 1000))
            result.cover_first = True
        return result
