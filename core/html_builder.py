"""
EML Viewer - HTML Builder
메일 본문을 QWebEngineView에 표시할 HTML 문서로 변환합니다.
- cid: 인라인 이미지 참조를 내부 스킴(eml://<token>/cid/...) URL로 치환
- 문자 인코딩 선언을 UTF-8로 통일
- 텍스트 메일을 읽기 좋은 HTML로 변환 (URL 자동 링크)
"""

import html
import re
from html.parser import HTMLParser
from urllib.parse import quote, unquote

from core.eml_parser import format_size, normalize_cid

SCHEME = "eml"

_CID_RE = re.compile(r"""\bcid:([^"'\s>)]+)""", re.IGNORECASE)
_META_CHARSET_RE = re.compile(r"<meta\b[^>]*charset[^>]*>", re.IGNORECASE)
_DOCTYPE_RE = re.compile(r"^\s*(?:\ufeff)?(<!doctype[^>]*>)?", re.IGNORECASE)
_BODY_OPEN_RE = re.compile(r"<body\b[^>]*>", re.IGNORECASE)
_URL_RE = re.compile(r"https?://(?:(?!&lt;|&gt;|&quot;|&#x27;)[^\s<>\"'])+", re.IGNORECASE)
_REMOTE_PATTERNS = (
    re.compile(r"""\b(?:src|background|poster|srcset)\s*=\s*["']?\s*(?:https?:)?//""", re.IGNORECASE),
    re.compile(r"""url\(\s*["']?\s*(?:https?:)?//""", re.IGNORECASE),
    re.compile(r"""<link\b[^>]*\bhref\s*=\s*["']?\s*(?:https?:)?//""", re.IGNORECASE),
)

# 메일 HTML은 대부분 흰 배경을 가정하고 작성되므로 기본 배경을 고정
_BASE_STYLE = "<style>html{background:#ffffff;color-scheme:light;}</style>"

TEXT_CSS_DARK = """
html { background: #181920; color-scheme: dark; }
body {
    margin: 0;
    padding: 20px 28px;
    color: #e1e4e8;
    font-family: "Pretendard", "Malgun Gothic", "Segoe UI", sans-serif;
    font-size: 14px;
    line-height: 1.7;
}
pre { white-space: pre-wrap; word-break: break-word; font-family: inherit; margin: 0; }
a { color: #60a5fa; }
.quote { color: #9ca3af; }
"""

TEXT_CSS_LIGHT = """
html { background: #ffffff; color-scheme: light; }
body {
    margin: 0;
    padding: 20px 28px;
    color: #1f2328;
    font-family: "Pretendard", "Malgun Gothic", "Segoe UI", sans-serif;
    font-size: 14px;
    line-height: 1.7;
}
pre { white-space: pre-wrap; word-break: break-word; font-family: inherit; margin: 0; }
a { color: #2563eb; }
.quote { color: #6b7280; }
"""

TEXT_CSS = TEXT_CSS_LIGHT


def resource_url(token, path):
    """내부 스킴 URL 생성 (예: eml://<token>/cid/image001.jpg)"""
    return f"{SCHEME}://{token}/{path.lstrip('/')}"


def _ensure_utf8_meta(doc):
    """기존 charset 선언을 제거하고 문서 맨 앞(doctype 뒤)에 UTF-8 선언 삽입"""
    doc = _META_CHARSET_RE.sub("", doc)
    match = _DOCTYPE_RE.match(doc)
    insert_at = match.end() if match else 0
    head = doc[:insert_at]
    return f'{head}<meta charset="utf-8">{_BASE_STYLE}{doc[insert_at:]}'


def rewrite_cid_refs(doc, token):
    """cid:xxx 참조를 eml://<token>/cid/xxx 로 치환"""

    def _replace(match):
        cid = normalize_cid(unquote(match.group(1)))
        return resource_url(token, "cid/" + quote(cid, safe=""))

    return _CID_RE.sub(_replace, doc)


def count_remote_refs(doc):
    """HTML 안에서 외부(http/https) 리소스를 불러오는 참조 개수 (추적 이미지 차단 안내용)"""
    if not doc:
        return 0
    return sum(len(p.findall(doc)) for p in _REMOTE_PATTERNS)


def build_html_body(parsed, token):
    """HTML 메일 본문을 표시용 문서로 변환"""
    doc = parsed.html or ""
    doc = rewrite_cid_refs(doc, token)
    return _ensure_utf8_meta(doc)


def _linkify(escaped_line):
    def _replace(match):
        url = match.group(0)
        trail = ""
        while url and url[-1] in ".,;:!?)]":
            trail = url[-1] + trail
            url = url[:-1]
        return f'<a href="{url}">{url}</a>{trail}'

    return _URL_RE.sub(_replace, escaped_line)


def text_to_html(text, theme="dark"):
    """텍스트 본문을 HTML <pre>로 변환 (URL 자동 링크, '>' 인용문 흐리게)"""
    css = TEXT_CSS_DARK if theme == "dark" else TEXT_CSS_LIGHT
    lines = []
    for line in (text or "").replace("\r\n", "\n").split("\n"):
        escaped = _linkify(html.escape(line))
        if line.lstrip().startswith(">"):
            escaped = f'<span class="quote">{escaped}</span>'
        lines.append(escaped)
    body = "\n".join(lines)
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<style>{css}</style></head><body><pre>{body}</pre></body></html>"
    )


class _TextExtractor(HTMLParser):
    """HTML -> 텍스트 변환기 (텍스트 파트가 없는 HTML 전용 메일의 텍스트 보기용)"""

    _BLOCK_TAGS = {"p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "blockquote", "hr"}
    _SKIP_TAGS = {"style", "script", "head", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP_TAGS:
            self._skip += 1
        elif tag == "br":
            self.parts.append("\n")
        elif tag in self._BLOCK_TAGS:
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append("\t")

    def handle_endtag(self, tag):
        if tag in self._SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(doc):
    parser = _TextExtractor()
    try:
        parser.feed(doc or "")
        parser.close()
    except Exception:
        return re.sub(r"<[^>]+>", "", doc or "")
    text = "".join(parser.parts).replace("\xa0", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def get_plain_text(parsed):
    """텍스트 보기용 본문 (텍스트 파트가 없으면 HTML에서 추출)"""
    if parsed.text:
        return parsed.text
    if parsed.html:
        return html_to_text(parsed.html)
    return ""


def build_text_body(parsed, theme="dark"):
    return text_to_html(get_plain_text(parsed), theme=theme)


# =======================================================
# 인쇄 / PDF용 문서 (메일 헤더 블록 포함)
# =======================================================
def _addr_list(addresses):
    return ", ".join(html.escape(a.display()) for a in addresses)


def build_print_header(parsed):
    """인쇄/PDF 상단에 들어갈 메일 정보 블록 (메일 CSS 영향 최소화를 위해 인라인 스타일만 사용)"""
    label = "padding:2px 12px 2px 0;color:#6b7280;white-space:nowrap;vertical-align:top;font-weight:600;"
    value = "padding:2px 0;color:#111827;word-break:break-all;"
    rows = [("보낸 사람", _addr_list(parsed.sender)), ("받는 사람", _addr_list(parsed.to))]
    if parsed.cc:
        rows.append(("참조", _addr_list(parsed.cc)))
    rows.append(("날짜", html.escape(parsed.date_display)))
    atts = parsed.visible_attachments
    if atts:
        names = ", ".join(f"{html.escape(a.filename)} ({format_size(a.size)})" for a in atts)
        rows.append(("첨부", names))
    row_html = "".join(
        f'<tr><td style="{label}">{k}</td><td style="{value}">{v}</td></tr>' for k, v in rows
    )
    return (
        '<div style="font-family:\'Pretendard\',\'Malgun Gothic\',\'Segoe UI\',sans-serif;'
        "font-size:13px;line-height:1.5;color:#111827;background:#ffffff;"
        'border-bottom:2px solid #d1d5db;margin:0 0 16px 0;padding:0 0 12px 0;">'
        f'<div style="font-size:20px;font-weight:700;margin:0 0 10px 0;">{html.escape(parsed.subject)}</div>'
        f'<table style="border-collapse:collapse;font-size:13px;">{row_html}</table></div>'
    )


def build_print_document(parsed, token, mode):
    """메일 정보 블록 + 본문을 합친 인쇄용 문서"""
    body_doc = build_html_body(parsed, token) if mode == "html" else build_text_body(parsed)
    header = build_print_header(parsed)
    match = _BODY_OPEN_RE.search(body_doc)
    if match:
        return body_doc[: match.end()] + header + body_doc[match.end():]
    meta = '<meta charset="utf-8">'
    idx = body_doc.find(meta)
    if idx >= 0:
        cut = idx + len(meta)
        return body_doc[:cut] + header + body_doc[cut:]
    return header + body_doc

