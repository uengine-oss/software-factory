"""화면 · 로그에서 구글 문서 주소와 ID를 숨긴다."""
import re

RESOURCE_URL = re.compile(
    r"https?://(?:docs\.google\.com/(?:spreadsheets|document|presentation)/[^\s<>\"']+"
    r"|(?:sheets|www)\.googleapis\.com/(?:v4/spreadsheets|drive/v[23]/files)/[^\s<>\"']+"
    r"|drive\.google\.com/[^\s<>\"']+)")


def redact(text):
    return RESOURCE_URL.sub("[구글 문서 주소 가림]", str(text))
