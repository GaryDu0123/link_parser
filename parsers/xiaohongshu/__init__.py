import re
from urllib.parse import unquote

from hoshino import logger

from ... import settings
from ...exception import ParseException
from ..base import BaseParser, handle
from ..data import Platform
from . import discovery, explore

# 页面里的数据是 JavaScript 而非 JSON, 需要替换字符串以外的 undefined 和空的 Set、Map
_STRING_OR_JS_VALUE = re.compile(r'"(?:[^"\\]|\\.)*"|\bundefined\b|\b(?:new\s+)?(?:Set|Map)\(\[\]\)')


def _to_json(js: str) -> str:
    def replace(m):
        value = m.group(0)
        if value.startswith('"'):
            return value
        return "null" if value == "undefined" else "[]"

    return _STRING_OR_JS_VALUE.sub(replace, js)


def _clean_text(text: str) -> str:
    """去掉话题标记、[微笑R] 这样的表情代码和零宽字符"""
    return re.sub(r"\[话题\](?=#)|\[\w{1,6}R\]|\ufeff", "", text)


def _error_message(url: str) -> str:
    # 例如 "当前笔记暂时无法浏览", 在海外会多跳转一次, 参数被编码两遍
    matched = re.search(r"error_msg=([^&]+)", unquote(unquote(url)))
    return matched.group(1) if matched else "未说明原因"


class XiaoHongShuParser(BaseParser):
    platform = Platform(name="xiaohongshu", display_name="小红书")

    def __init__(self):
        super().__init__()
        self.headers["accept"] = (
            "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
            "image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7"
        )
        self.ios_headers.update(
            {
                "origin": "https://www.xiaohongshu.com",
                "x-requested-with": "XMLHttpRequest",
                "sec-fetch-site": "same-origin",
                "sec-fetch-mode": "cors",
                "sec-fetch-dest": "empty",
            }
        )

    def _with_cookie(self, headers):
        return {**headers, "cookie": settings.XHS_COOKIE} if settings.XHS_COOKIE else headers

    @handle("xhslink", r"xhslink\.(com|cn)/[A-Za-z0-9._?%&+=/#@-]+")
    async def _parse_short_link(self, searched: re.Match):
        url = f"https://{searched.group(0)}"
        result = await self.parse_with_redirect(url, self.ios_headers)
        result.link = url.split("?")[0]
        return result

    # https://www.xiaohongshu.com/explore/68feefe40000000007030c4a?xsec_token=...&xsec_source=pc_feed
    # https://www.xiaohongshu.com/discovery/item/68e8e3fa00000000030342ec?app_platform=android&...&xsec_token=...
    @handle("xiaohongshu.com", r"(explore|discovery/item)/(?P<query>(?P<xhs_id>[0-9a-zA-Z]+)\?[A-Za-z0-9._%&+=/#@-]+)")
    # 在海外访问时会跳转到 rednote.com
    @handle("rednote.com", r"(explore|discovery/item)/(?P<query>(?P<xhs_id>[0-9a-zA-Z]+)\?[A-Za-z0-9._%&+=/#@-]+)")
    async def _parse_common(self, searched: re.Match):
        query, xhs_id = searched.group("query", "xhs_id")
        try:
            result = await self.parse_explore(f"https://www.xiaohongshu.com/explore/{query}", xhs_id)
        except Exception as e:
            logger.info(f"小红书 explore 页面解析失败, 改用 discovery 页面: {e!r}")
            result = await self.parse_discovery(f"https://www.xiaohongshu.com/discovery/item/{query}")
        # 没有 xsec_token 时无法打开; 其余参数含有分享者的信息
        params = re.findall(r"(?<=[?&])xsec_(?:token|source)=[^&#]*", query)
        result.link = f"https://www.xiaohongshu.com/{searched.group(1)}/{xhs_id}?{'&'.join(params)}"
        return result

    async def parse_explore(self, url: str, xhs_id: str):
        state = explore.decoder.decode(await self._get_initial_state(url, self.headers))
        detail = state.note.noteDetailMap.get(xhs_id)
        if not detail or not detail.note.user:
            raise ParseException("笔记已删除或不可见")
        return self._collect_result(detail.note, detail.note.cover_url)

    async def parse_discovery(self, url: str):
        state = discovery.decoder.decode(await self._get_initial_state(url, self.ios_headers))
        note = state.noteData.data.noteData
        if not note:
            raise ParseException("笔记已删除或不可见")
        return self._collect_result(note, state.cover_url)

    def _collect_result(self, note, cover_url):
        result = self.result(
            author=note.nickname,
            title=note.title,
            text=_clean_text(note.desc),
        )
        stream = note.video.stream if note.type == "video" and note.video else None
        if stream:
            result.contents.append(self.create_video(stream.masterUrl, cover_url, stream.duration / 1000))
        else:
            result.contents.extend(self.create_images(note.image_urls))
        return result

    async def _get_initial_state(self, url: str, headers) -> str:
        async with self.client(headers=self._with_cookie(headers), follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()
        if "/404" in response.url.path:
            raise ParseException(f"小红书不显示这篇笔记: {_error_message(str(response.url))}")
        matched = re.search(r"window\.__INITIAL_STATE__=(.*?)</script>", response.text, re.S)
        if not matched:
            raise ParseException("分享链接失效或内容已删除")
        return _to_json(matched.group(1))
