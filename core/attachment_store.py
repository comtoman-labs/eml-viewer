"""
EML Viewer - Attachment Store
첨부파일 저장 / 임시 열기 / 위험 확장자 판별 헬퍼.
"""

import os
import re
import tempfile
import uuid

# 열기 전에 반드시 경고해야 하는 실행형 확장자
RISKY_EXTENSIONS = {
    ".exe", ".com", ".bat", ".cmd", ".scr", ".pif", ".msi", ".msp", ".dll", ".cpl",
    ".js", ".jse", ".vbs", ".vbe", ".wsf", ".wsh", ".hta", ".ps1", ".psm1",
    ".lnk", ".reg", ".jar", ".appref-ms", ".iso", ".img", ".vhd", ".vhdx",
    ".docm", ".xlsm", ".pptm",
}

_INVALID_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

TEMP_ROOT = os.path.join(tempfile.gettempdir(), "eml-viewer")


def safe_filename(name, default="attachment"):
    """Windows에서 저장 가능한 안전한 파일명으로 변환 (경로 조작 문자 제거)"""
    name = (name or "").replace("\\", "/").split("/")[-1]
    name = _INVALID_CHARS_RE.sub("_", name).strip().strip(".")
    if not name:
        name = default
    stem, ext = os.path.splitext(name)
    if stem.upper() in _RESERVED_NAMES:
        name = f"_{stem}{ext}"
    if len(name) > 180:
        name = stem[: 180 - len(ext)] + ext
    return name


def unique_path(folder, filename):
    """같은 이름이 있으면 '이름 (1).확장자' 형태로 겹치지 않는 경로 반환"""
    base = safe_filename(filename)
    stem, ext = os.path.splitext(base)
    candidate = os.path.join(folder, base)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{stem} ({counter}){ext}")
        counter += 1
    return candidate


def save_attachment(attachment, path):
    with open(path, "wb") as f:
        f.write(attachment.data)
    return path


def save_all(attachments, folder):
    """첨부파일 전체를 폴더에 저장하고 저장된 경로 목록 반환"""
    saved = []
    for att in attachments:
        saved.append(save_attachment(att, unique_path(folder, att.filename)))
    return saved


def write_temp_copy(attachment):
    """'열기'용 임시 파일 생성 (%TEMP%/eml-viewer/<랜덤>/파일명)"""
    folder = os.path.join(TEMP_ROOT, uuid.uuid4().hex[:12])
    os.makedirs(folder, exist_ok=True)
    return save_attachment(attachment, os.path.join(folder, safe_filename(attachment.filename)))


def is_risky(filename):
    return os.path.splitext(filename or "")[1].lower() in RISKY_EXTENSIONS


def attachment_icon(filename, content_type=""):
    """첨부파일 종류별 이모지 아이콘"""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".pdf":
        return "📕"
    if content_type.startswith("image/") or ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"):
        return "🖼️"
    if ext in (".zip", ".7z", ".rar", ".alz", ".egg", ".tar", ".gz"):
        return "🗜️"
    if ext in (".doc", ".docx", ".hwp", ".hwpx", ".txt", ".rtf"):
        return "📝"
    if ext in (".xls", ".xlsx", ".csv"):
        return "📊"
    if ext in (".ppt", ".pptx"):
        return "📽️"
    if ext == ".eml" or content_type == "message/rfc822":
        return "✉️"
    if is_risky(filename):
        return "⚠️"
    return "📄"

