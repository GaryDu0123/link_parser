"""用真实链接检查解析是否正常, 不会发送任何 QQ 消息。在 HoshinoBot 的根目录运行:

python hoshino/modules/link_parser/tools/check_links.py            检查 links.txt 中的全部链接
python hoshino/modules/link_parser/tools/check_links.py 链接 ...    检查指定的链接
"""
import asyncio
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.getcwd())

import hoshino  # noqa: E402

hoshino.config.MODULES_ON = set()
hoshino.init()

from nonebot import Message, MessageSegment  # noqa: E402

from hoshino.modules.link_parser import message  # noqa: E402
from hoshino.modules.link_parser.download import fetch_image, fetch_video  # noqa: E402
from hoshino.modules.link_parser.matcher import find_link  # noqa: E402
from hoshino.modules.link_parser.parsers.utils import can_send_video  # noqa: E402


def image_type(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"\x89PNG":
        return "png"
    if data[:3] == b"GIF":
        return "gif"
    if data[8:12] == b"WEBP":
        return "webp"
    return f"未知格式 {data[:16]!r}"


async def describe(fetch, media, show) -> str:
    try:
        return show(await fetch(media))
    except Exception as e:
        return f"失败 {e!r}"


async def _skipped() -> str:
    return "视频超过时长限制或已在设置中关闭, 不发送"


async def check(url: str) -> bool:
    lines = [f"=== {url}"]
    ok = False
    try:
        link = find_link(Message(MessageSegment.text(url)))
        if not link:
            raise ValueError("没有识别出链接")
        result = await link.parse()
        lines[0] += f"（{result.platform.display_name}）"
        lines.append(message.render_text(result, [], show_link=True))
        images = message.images_of(result)
        videos = message.videos_of(result)
        media = await asyncio.gather(
            *(describe(fetch_image, i, lambda d: f"图片 {image_type(d)} {len(d) // 1024} KB") for i in images),
            *(describe(fetch_image, v.cover, lambda d: f"封面 {image_type(d)} {len(d) // 1024} KB")
              for v in videos if v.cover),
            *(describe(fetch_video, v, lambda p: f"视频 {os.path.getsize(p) / 1024 / 1024:.1f} MB")
              if can_send_video(result.platform, v.duration) else _skipped() for v in videos),
        )
        lines += [f"  [{m}]" for m in media]
        lines += [f"  [时长 {timedelta(seconds=int(v.duration))}]" for v in videos if v.duration]
        ok = bool(result.card or result.text or result.title or result.repost or media) and not any(m.startswith("失败") for m in media)
    except Exception as e:
        lines.append(f"  解析失败: {e!r}")
    lines.append("  => " + ("正常" if ok else "有问题"))
    print("\n".join(lines), flush=True)
    return ok


async def main():
    urls = sys.argv[1:]
    if not urls:
        with open(os.path.join(os.path.dirname(__file__), "links.txt"), encoding="utf-8") as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    results = await asyncio.gather(*map(check, urls))
    print(f"\n{sum(results)}/{len(results)} 个链接正常")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.get_event_loop().run_until_complete(main())
