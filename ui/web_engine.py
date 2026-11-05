"""
EML Viewer - Web Engine Security Layer
메일 HTML을 안전하게 표시하기 위한 QtWebEngine 설정 모음.

- eml:// 내부 스킴: 본문 HTML과 cid 인라인 이미지를 메모리에서 바로 제공
  (setHtml의 2MB 제한을 피하고, 메일마다 고유 token으로 리소스를 분리)
- 외부 리소스 차단: http/https 요청은 사용자가 허용한 메일에서만 통과 (추적 픽셀 방지)
- JavaScript / 플러그인 / 로컬 파일 접근 비활성화, 시크릿(off-the-record) 프로필 사용
- 링크 클릭은 앱 내부 이동 대신 기본 브라우저로 열기
"""

import threading
import uuid
from urllib.parse import unquote

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestJob,
    QWebEngineUrlScheme,
    QWebEngineUrlSchemeHandler,
)
from PySide6.QtWidgets import QApplication

from core.eml_parser import normalize_cid
from core.html_builder import SCHEME

SCHEME_BYTES = SCHEME.encode("ascii")
SAFE_SCHEMES = {SCHEME, "data", "blob", "about"}
REMOTE_SCHEMES = {"http", "https", "ws", "wss", "ftp"}
EXTERNAL_LINK_SCHEMES = {"http", "https", "mailto", "ftp", "tel"}


# =======================================================
# 메일별 리소스 저장소 (token -> MailResources)
# =======================================================
class MailResources:
    """하나의 메일 화면이 사용하는 문서/이미지 묶음"""

    def __init__(self):
        self.token = uuid.uuid4().hex
        self.documents = {}  # "/body.html" -> bytes
        self.images = {}  # 정규화된 cid -> (mime, bytes)
        self.allow_remote = False

    def set_document(self, path, html_text):
        self.documents["/" + path.lstrip("/")] = html_text.encode("utf-8")

    def add_image(self, key, mime, data):
        self.images[normalize_cid(key)] = (mime or "application/octet-stream", data)

    def lookup(self, path):
        if path in self.documents:
            return "text/html;charset=utf-8", self.documents[path]
        if path.startswith("/cid/"):
            return self.images.get(normalize_cid(unquote(path[5:])))
        return None


_REGISTRY = {}
_REGISTRY_LOCK = threading.Lock()


def register_resources(res):
    with _REGISTRY_LOCK:
        _REGISTRY[res.token] = res
    return res


def unregister_resources(res):
    if res is None:
        return
    with _REGISTRY_LOCK:
        _REGISTRY.pop(res.token, None)


def _get_resources(token):
    with _REGISTRY_LOCK:
        return _REGISTRY.get(token)


# =======================================================
# 스킴 핸들러 & 요청 인터셉터
# =======================================================
def register_scheme():
    """eml:// 스킴 등록 - 반드시 QApplication 생성 전에 호출해야 합니다."""
    scheme = QWebEngineUrlScheme(SCHEME_BYTES)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    QWebEngineUrlScheme.registerScheme(scheme)


class EmlSchemeHandler(QWebEngineUrlSchemeHandler):
    def requestStarted(self, job):
        url = job.requestUrl()
        res = _get_resources(url.host().lower())
        found = res.lookup(url.path(QUrl.ComponentFormattingOption.FullyEncoded)) if res else None
        if not found:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        mime, data = found
        buffer = QBuffer(job)
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(mime.encode("ascii")), buffer)


class RemoteBlocker(QWebEngineUrlRequestInterceptor):
    """외부 네트워크 요청 차단기 (IO 스레드에서 호출됨)"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.notifier = _BlockNotifier()

    def interceptRequest(self, info):
        url = info.requestUrl()
        scheme = url.scheme().lower()
        if scheme in SAFE_SCHEMES:
            return
        first = info.firstPartyUrl()
        token = first.host().lower() if first.scheme().lower() == SCHEME else ""
        res = _get_resources(token) if token else None
        if scheme in REMOTE_SCHEMES and res is not None and res.allow_remote:
            return
        info.block(True)
        if token and scheme in REMOTE_SCHEMES:
            self.notifier.blocked.emit(token, url.toString())


class _BlockNotifier(QObject):
    # IO 스레드 -> UI 스레드로 차단 이벤트 전달 (Queued 연결)
    blocked = Signal(str, str)


# =======================================================
# 공용 프로필 (시크릿 모드)
# =======================================================
_PROFILE = None
_HANDLER = None
_BLOCKER = None


def get_profile():
    global _PROFILE, _HANDLER, _BLOCKER
    if _PROFILE is not None:
        return _PROFILE

    profile = QWebEngineProfile(QApplication.instance())  # 이름 없는 프로필 = off-the-record
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)

    _HANDLER = EmlSchemeHandler(profile)
    profile.installUrlSchemeHandler(SCHEME_BYTES, _HANDLER)
    _BLOCKER = RemoteBlocker(profile)
    profile.setUrlRequestInterceptor(_BLOCKER)

    attr = QWebEngineSettings.WebAttribute
    settings = profile.settings()
    for key, value in (
        (attr.JavascriptEnabled, False),
        (attr.JavascriptCanOpenWindows, False),
        (attr.JavascriptCanAccessClipboard, False),
        (attr.PluginsEnabled, False),
        (attr.PdfViewerEnabled, False),
        (attr.LocalContentCanAccessFileUrls, False),
        (attr.LocalContentCanAccessRemoteUrls, False),
        (attr.LocalStorageEnabled, False),
        (attr.AutoLoadIconsForPage, False),
        (attr.HyperlinkAuditingEnabled, False),
        (attr.DnsPrefetchEnabled, False),
        (attr.WebGLEnabled, False),
        (attr.NavigateOnDropEnabled, False),
        (attr.ErrorPageEnabled, False),
        (attr.AutoLoadImages, True),
        (attr.PrintElementBackgrounds, True),
    ):
        settings.setAttribute(key, value)

    _PROFILE = profile
    return profile


def block_notifier():
    get_profile()
    return _BLOCKER.notifier


# =======================================================
# 페이지 (네비게이션 정책)
# =======================================================
class MailPage(QWebEnginePage):
    def __init__(self, parent=None):
        super().__init__(get_profile(), parent)

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        scheme = url.scheme().lower()
        if nav_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
            if scheme == SCHEME:
                return True  # 같은 문서 내 앵커(#) 이동
            if scheme in EXTERNAL_LINK_SCHEMES:
                QDesktopServices.openUrl(url)
            return False
        if is_main_frame:
            # meta refresh 등으로 외부 사이트로 이동하는 것 차단
            return scheme in SAFE_SCHEMES
        return True  # 하위 프레임 리소스는 RemoteBlocker가 판단

    def createWindow(self, _window_type):
        # target="_blank" 링크 -> 임시 페이지에서 URL만 받아 외부 브라우저로 전달
        return _ExternalLinkPage(self)

    def javaScriptConsoleMessage(self, *_args):
        pass


class _ExternalLinkPage(QWebEnginePage):
    def __init__(self, parent):
        super().__init__(get_profile(), parent)

    def acceptNavigationRequest(self, url, _nav_type, _is_main_frame):
        if url.scheme().lower() in EXTERNAL_LINK_SCHEMES:
            QDesktopServices.openUrl(url)
        self.deleteLater()
        return False

