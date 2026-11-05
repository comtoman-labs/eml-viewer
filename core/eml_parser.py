"""
EML Viewer - EML Parser
.eml(RFC 822 / MIME) 파일을 헤더, 본문(HTML/텍스트), 첨부파일, 인라인 이미지로 분해합니다.
파이썬 표준 라이브러리 `email` 패키지만 사용합니다.
"""

import mimetypes
import os
from dataclasses import dataclass, field
from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime

from core.charset_utils import decode_bytes, decode_header_value

# 목록 화면용 요약 정보를 읽을 때 앞부분만 읽는 크기 (헤더는 보통 수 KB 이내)
SUMMARY_READ_BYTES = 256 * 1024

WEEKDAYS_KO = ("월", "화", "수", "목", "금", "토", "일")


# =======================================================
# 데이터 클래스
# =======================================================
@dataclass
class Address:
    name: str
    email: str

    def display(self):
        if self.name and self.email and self.name != self.email:
            return f"{self.name} <{self.email}>"
        return self.name or self.email

    def short(self):
        return self.name or self.email


@dataclass
class Attachment:
    filename: str
    content_type: str
    data: bytes
    content_id: str = ""
    content_location: str = ""
    is_inline: bool = False

    @property
    def size(self):
        return len(self.data)

    @property
    def is_message(self):
        return self.content_type == "message/rfc822" or self.filename.lower().endswith(".eml")


@dataclass
class ParsedEmail:
    path: str
    raw: bytes
    subject: str = ""
    sender: list = field(default_factory=list)
    to: list = field(default_factory=list)
    cc: list = field(default_factory=list)
    bcc: list = field(default_factory=list)
    reply_to: list = field(default_factory=list)
    date: datetime = None
    message_id: str = ""
    html: str = None
    text: str = None
    attachments: list = field(default_factory=list)
    inline_parts: dict = field(default_factory=dict)

    @property
    def visible_attachments(self):
        """본문에 삽입된 인라인 이미지를 제외한 실제 첨부파일"""
        return [a for a in self.attachments if not a.is_inline]

    @property
    def date_display(self):
        return format_date(self.date)

    @property
    def sender_email(self):
        return self.sender[0].email.lower() if self.sender else ""


@dataclass
class MailSummary:
    path: str
    subject: str
    sender: str
    date: datetime = None
    has_attachment: bool = False
    size: int = 0
    error: str = ""

    @property
    def date_display(self):
        return format_date(self.date, with_weekday=False)

    @property
    def timestamp(self):
        if self.date is None:
            return 0.0
        try:
            return self.date.timestamp()
        except (OverflowError, OSError, ValueError):
            return 0.0


# =======================================================
# 공용 헬퍼
# =======================================================
def format_date(dt, with_weekday=True):
    """메일 날짜를 로컬 시간대 기준 'YYYY-MM-DD (요일) HH:MM' 형식으로 변환"""
    if dt is None:
        return ""
    try:
        local = dt.astimezone() if dt.tzinfo else dt
    except (OverflowError, OSError, ValueError):
        local = dt
    if with_weekday:
        return f"{local:%Y-%m-%d} ({WEEKDAYS_KO[local.weekday()]}) {local:%H:%M}"
    return f"{local:%Y-%m-%d %H:%M}"


def format_size(num):
    """바이트 크기를 사람이 읽기 쉬운 단위로 변환"""
    size = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024
    return f"{num} B"


def normalize_cid(value):
    """Content-ID / cid: 참조를 비교 가능한 형태로 정규화 (<abc@d> -> abc@d)"""
    return (value or "").strip().strip("<>").strip().lower()


def _raw_headers(msg):
    """헤더 원본 값을 소문자 이름 기준 dict(list)로 수집 (policy의 자동 디코딩을 거치지 않음)"""
    headers = {}
    for name, value in msg.raw_items():
        headers.setdefault(name.lower(), []).append(value)
    return headers


def _first(headers, name):
    values = headers.get(name)
    return values[0] if values else ""


def _parse_addresses(raw_values):
    """주소 헤더 원본에서 (이름, 이메일) 목록 생성 - 이름의 encoded-word/8bit 한글도 복원"""
    result = []
    if not raw_values:
        return result
    # 주소 분리는 디코딩 전에 수행 (인코딩된 이름 안의 쉼표로 주소가 잘못 쪼개지는 것 방지)
    unfolded = [str(v).replace("\r\n", "").replace("\n", "") for v in raw_values]
    for name, addr in getaddresses(unfolded):
        name = decode_header_value(name).strip().strip("'\"").strip()
        addr = decode_header_value(addr).strip()
        if not name and not addr:
            continue
        result.append(Address(name=name, email=addr))
    return result


def _parse_date(raw_value):
    if not raw_value:
        return None
    try:
        return parsedate_to_datetime(decode_header_value(raw_value))
    except (TypeError, ValueError, IndexError):
        return None


def _part_filename(part, index):
    """첨부파일 이름 추출 (RFC 2231 / RFC 2047 / 8bit 한글 대응, 없으면 자동 생성)"""
    name = None
    try:
        name = part.get_filename()
    except Exception:
        name = None
    if name:
        name = decode_header_value(name)
    if not name:
        ctype = part.get_content_type()
        ext = mimetypes.guess_extension(ctype) or ".bin"
        if ctype == "message/rfc822":
            ext = ".eml"
        name = f"attachment-{index}{ext}"
    return name


def _decode_text_part(part):
    payload = part.get_payload(decode=True) or b""
    return decode_bytes(payload, part.get_content_charset())


# =======================================================
# 파서 본체
# =======================================================
def parse_eml(path):
    """파일 경로에서 EML을 읽어 ParsedEmail로 반환"""
    with open(path, "rb") as f:
        raw = f.read()
    return parse_bytes(raw, path=path)


def parse_bytes(raw, path=""):
    """EML 원본 바이트를 ParsedEmail로 변환"""
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    headers = _raw_headers(msg)

    parsed = ParsedEmail(path=path, raw=raw)
    parsed.subject = decode_header_value(_first(headers, "subject")) or "(제목 없음)"
    parsed.sender = _parse_addresses(headers.get("from"))
    parsed.to = _parse_addresses(headers.get("to"))
    parsed.cc = _parse_addresses(headers.get("cc"))
    parsed.bcc = _parse_addresses(headers.get("bcc"))
    parsed.reply_to = _parse_addresses(headers.get("reply-to"))
    parsed.date = _parse_date(_first(headers, "date"))
    parsed.message_id = decode_header_value(_first(headers, "message-id"))

    html_parts, text_parts = [], []
    _walk(msg, parsed, html_parts, text_parts)

    parsed.html = "\n".join(html_parts) if html_parts else None
    parsed.text = "\n\n".join(text_parts) if text_parts else None

    # 본문 HTML에서 실제로 참조되는 이미지만 '인라인'으로 분류 (나머지는 첨부 목록에 노출)
    html_lower = (parsed.html or "").lower()
    for att in parsed.attachments:
        cid = normalize_cid(att.content_id)
        loc = att.content_location.lower()
        referenced = (cid and f"cid:{cid}" in html_lower) or (loc and loc in html_lower)
        if cid:
            parsed.inline_parts[cid] = att
        if loc:
            parsed.inline_parts.setdefault(loc, att)
        att.is_inline = bool(referenced)
    return parsed


def _walk(part, parsed, html_parts, text_parts):
    ctype = part.get_content_type()

    # 메일 안에 첨부된 메일(message/rfc822)은 내부로 들어가지 않고 통째로 첨부 취급
    if ctype == "message/rfc822":
        parsed.attachments.append(_message_attachment(part, len(parsed.attachments) + 1))
        return

    if part.is_multipart():
        for sub in part.iter_parts():
            _walk(sub, parsed, html_parts, text_parts)
        return

    disposition = part.get_content_disposition()
    has_name = bool(part.get_param("filename", header="content-disposition") or part.get_param("name"))
    is_body_text = ctype in ("text/html", "text/plain") and disposition != "attachment" and not has_name

    if is_body_text:
        content = _decode_text_part(part)
        (html_parts if ctype == "text/html" else text_parts).append(content)
        return

    index = len(parsed.attachments) + 1
    parsed.attachments.append(
        Attachment(
            filename=_part_filename(part, index),
            content_type=ctype,
            data=part.get_payload(decode=True) or b"",
            content_id=decode_header_value(part.get("Content-ID", "")),
            content_location=decode_header_value(part.get("Content-Location", "")),
        )
    )


def _message_attachment(part, index):
    """message/rfc822 파트를 .eml 첨부파일로 변환"""
    data = b""
    inner_subject = ""
    try:
        inner = part.get_payload(0)
        data = inner.as_bytes(policy=policy.default.clone(linesep="\r\n"))
        inner_subject = decode_header_value(inner.get("Subject", ""))
    except Exception:
        payload = part.get_payload(decode=True)
        data = payload if isinstance(payload, bytes) else b""

    filename = None
    try:
        filename = part.get_filename()
    except Exception:
        filename = None
    if filename:
        filename = decode_header_value(filename)
    else:
        filename = f"{inner_subject or f'attached-message-{index}'}.eml"
    if not filename.lower().endswith(".eml"):
        filename += ".eml"
    return Attachment(filename=filename, content_type="message/rfc822", data=data)


# =======================================================
# 목록 화면용 경량 요약
# =======================================================
def parse_summary(path):
    """폴더 목록 표시용: 파일 앞부분의 헤더만 읽어서 제목/보낸이/날짜/첨부 여부를 반환"""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(SUMMARY_READ_BYTES)
    msg = BytesParser(policy=policy.default).parsebytes(head, headersonly=True)
    headers = _raw_headers(msg)

    senders = _parse_addresses(headers.get("from"))
    ctype = _first(headers, "content-type").lower()
    return MailSummary(
        path=path,
        subject=decode_header_value(_first(headers, "subject")) or "(제목 없음)",
        sender=senders[0].short() if senders else "",
        date=_parse_date(_first(headers, "date")),
        # multipart/mixed 최상위 구조는 일반적으로 첨부파일이 있는 메일
        has_attachment="multipart/mixed" in ctype,
        size=size,
    )
