import re
from html import unescape
from re import Match
from typing import Optional

from bs4 import BeautifulSoup
from httpx import URL

from ..exception import ParseException
from .base import BaseParser, handle
from .data import Platform
from .utils import compact, make_card

_META = re.compile(r'<meta property="og:(title|description|image)" content="([^"]*)"')
_NICKNAME = re.compile(r'var nickname = htmlDecode\("([^"]*)"\)')
_MIGRATED = re.compile(r"transferTargetLink = '(https?://mp\.weixin\.qq\.com/s[^']+)'")
_BLOCK_END = re.compile(r"<br[^>]*>|</(?:p|div|section|h\d|li|blockquote)>")


def _decode(text: str) -> str:
    """页面中的特殊字符写成 \\x0a 或 HTML 实体"""
    text = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), text)
    return compact(unescape(text))


def _article_text(page: str) -> str:
    start = page.find('id="js_content"')
    if start < 0:
        return ""
    article = page[page.rfind("<", 0, start):page.find("<script", start)]
    return compact(BeautifulSoup(_BLOCK_END.sub("\n", article), "html.parser").get_text())


def _clean_link(url: str) -> str:
    """长链接只留下找到文章必需的参数"""
    params = URL(url).params
    if "__biz" not in params:
        return url
    return "https://mp.weixin.qq.com/s?" + "&".join(
        f"{name}={params[name]}" for name in ("__biz", "mid", "idx", "sn") if name in params
    )


def _visible_text(page: str) -> str:
    """页面开头的文字, 用于在日志中查看原因"""
    soup = BeautifulSoup(page, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    return " ".join(soup.get_text(" ").split())[:100] or "空白页面"


class WeixinParser(BaseParser):
    platform = Platform(name="weixin", display_name="公众号")

    # https://mp.weixin.qq.com/s/AiwkEQS4z-eltG5hCSKSSg
    # https://mp.weixin.qq.com/s?__biz=xxx&mid=xxx&idx=1&sn=xxx
    @handle("mp.weixin.qq.com/s", r"mp\.weixin\.qq\.com/s(?:/[0-9A-Za-z_-]+|\?[0-9A-Za-z_\-=&%;.~+]+)")
    async def _parse(self, searched: Match):
        url = f"https://{unescape(searched.group(0))}"
        async with self.client(headers=self.headers, follow_redirects=True) as client:
            for _ in range(2):  # 偶尔会返回没有内容的页面
                page = await self._get_page(client, url)
                if _META.search(page) or self._failure(page):
                    break
            migrated = _MIGRATED.search(page)
            if migrated:
                page = await self._get_page(client, unescape(migrated.group(1)))

        meta = {name: _decode(content) for name, content in _META.findall(page)}
        if not meta.get("title"):
            raise ParseException(f"公众号: {self._failure(page) or '页面中没有文章: ' + _visible_text(page)}")
        nickname = _NICKNAME.search(page)
        result = self.result(
            card=make_card(
                f"标题：{meta['title']}",
                f"公众号：{_decode(nickname.group(1))}" if nickname else None,
                desc=meta.get("description") or _article_text(page),
            ),
            link=_clean_link(url),
            cover_first=True,
        )
        if meta.get("image"):
            result.contents.append(self.create_image(meta["image"]))
        return result

    @staticmethod
    async def _get_page(client, url: str) -> str:
        response = await client.get(url.replace("http://", "https://", 1))
        response.raise_for_status()
        return response.text

    @staticmethod
    def _failure(page: str) -> Optional[str]:
        for reason in ("环境异常", "已被发布者删除", "此内容因违规无法查看", "该公众号已迁移", "参数错误"):
            if reason in page:
                return reason
        return None
