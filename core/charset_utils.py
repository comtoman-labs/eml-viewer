"""
EML Viewer - Charset Utilities
한글 메일에서 자주 쓰이는 비표준 charset 별칭 보정 및 깨짐 없는 디코딩 헬퍼.
"""

import codecs
import re
from email.header import decode_header

# 메일 클라이언트들이 사용하는 비표준/구형 charset 이름 -> 파이썬 코덱 매핑
_CHARSET_ALIASES = {
    "ks_c_5601-1987": "cp949",
    "ks_c_5601": "cp949",
    "ksc5601": "cp949",
    "ksc_5601": "cp949",
    "euc-kr": "cp949",  # EUC-KR 상위 호환(확장 완성형 '똠', '햏' 등)까지 커버
    "euc_kr": "cp949",
    "euckr": "cp949",
    "x-windows-949": "cp949",
    "windows-949": "cp949",
    "unicode-1-1-utf-7": "utf-7",
    "utf8": "utf-8",
    "x-unknown": "utf-8",
    "unknown-8bit": "utf-8",
    "us-ascii": "utf-8",  # ASCII 선언이지만 실제로는 8bit가 섞여 있는 메일 대비
    "ascii": "utf-8",
}

_FALLBACK_CHARSETS = ("utf-8", "cp949")
_SURROGATE_RE = re.compile("[\udc80-\udcff]")
_FOLDING_RE = re.compile(r"\r?\n(?=[ \t])")


def normalize_charset(charset):
    """charset 이름을 파이썬 코덱 이름으로 정규화 (알 수 없으면 None)"""
    if not charset:
        return None
    name = str(charset).strip().strip("\"'").lower()
    name = _CHARSET_ALIASES.get(name, name)
    try:
        return codecs.lookup(name).name
    except LookupError:
        return None


def decode_bytes(data, charset=None):
    """
    바이트를 문자열로 안전하게 디코딩합니다.
    선언된 charset -> UTF-8 -> CP949 순서로 엄격 디코딩을 시도하고,
    모두 실패하면 선언된 charset(없으면 UTF-8)으로 깨진 글자만 치환합니다.
    """
    if not data:
        return ""
    declared = normalize_charset(charset)
    candidates = []
    for cs in (declared, *_FALLBACK_CHARSETS):
        if cs and cs not in candidates:
            candidates.append(cs)
    for cs in candidates:
        try:
            return data.decode(cs)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode(declared or "utf-8", errors="replace")


def has_surrogates(text):
    """BytesParser가 남긴 surrogateescape 문자(8bit 원본 바이트) 포함 여부"""
    return bool(text) and bool(_SURROGATE_RE.search(text))


def restore_8bit(text):
    """surrogateescape로 보존된 8bit 원본 바이트를 복원해서 다시 디코딩 (EUC-KR raw 헤더 대응)"""
    if not has_surrogates(text):
        return text
    raw = text.encode("utf-8", errors="surrogateescape")
    return decode_bytes(raw)


def decode_header_value(value):
    """
    메일 헤더 원본 문자열을 사람이 읽을 수 있는 문자열로 변환합니다.
    - 접힌 줄(folding) 펼치기
    - 인코딩 없이 8bit로 들어온 한글(EUC-KR/UTF-8) 복원
    - RFC 2047 encoded-word(=?UTF-8?B?...?=, =?ks_c_5601-1987?B?...?=) 디코딩
    """
    if value is None:
        return ""
    text = _FOLDING_RE.sub("", str(value))
    text = restore_8bit(text)
    if "=?" not in text:
        return text.strip()
    try:
        parts = decode_header(text)
    except Exception:
        return text.strip()
    out = []
    for chunk, cs in parts:
        if isinstance(chunk, bytes):
            out.append(decode_bytes(chunk, cs))
        else:
            out.append(chunk)
    return "".join(out).strip()

