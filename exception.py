class ParseException(Exception):
    """解析失败"""


class DownloadException(Exception):
    """图片或视频下载失败"""


class TooLargeException(DownloadException):
    """文件超过大小限制"""
