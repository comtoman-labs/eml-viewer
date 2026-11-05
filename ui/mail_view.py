"""
EML Viewer - Mail View Panel
우측 메일 보기 영역: 헤더(제목/보낸 사람/받는 사람/날짜) + 외부 이미지 차단 안내 + 첨부파일 + 본문.
"""

from PySide6.QtCore import QMarginsF, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPageLayout, QPageSize
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.attachment_store import safe_filename
from core.html_builder import (
    build_html_body,
    build_print_document,
    build_text_body,
    count_remote_refs,
    resource_url,
)
from ui.attachment_bar import AttachmentBar
from ui.source_dialog import SourceViewerDialog
from ui.styles import welcome_html
from ui.web_engine import MailPage, MailResources, block_notifier, register_resources, unregister_resources


class MailWebView(QWebEngineView):
    """보안 정책이 적용된 페이지 + 최소한의 컨텍스트 메뉴만 제공하는 웹뷰"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPage(MailPage(self))
        self.setAcceptDrops(False)

    def contextMenuEvent(self, event):
        page = self.page()
        wa = QWebEnginePage.WebAction
        allowed = [wa.Copy, wa.CopyLinkToClipboard, wa.CopyImageToClipboard, wa.SelectAll]
        request = self.lastContextMenuRequest()
        menu = QMenu(self)
        for action_id in allowed:
            action = page.action(action_id)
            if action.isEnabled():
                menu.addAction(action)
        link = request.linkUrl() if request else QUrl()
        if link.isValid() and link.scheme().lower() in ("http", "https", "mailto"):
            menu.addSeparator()
            menu.addAction("🌐 브라우저에서 링크 열기", lambda u=QUrl(link): QDesktopServices.openUrl(u))
        if not menu.isEmpty():
            menu.exec(event.globalPos())


class MailViewPanel(QWidget):
    statusMessage = Signal(str)
    openMessageRequested = Signal(object)  # Attachment (첨부된 .eml)

    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self.theme = theme
        self._parsed = None
        self._res = None
        self._mode = "html"
        self._blocked = 0
        self._static_remote = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_header())
        layout.addWidget(self._build_remote_bar())

        self.attach_bar = AttachmentBar()
        self.attach_bar.statusMessage.connect(self.statusMessage)
        self.attach_bar.openMessageRequested.connect(self.openMessageRequested)
        layout.addWidget(self.attach_bar)

        self.view = MailWebView(self)
        layout.addWidget(self.view, 1)

        block_notifier().blocked.connect(self._on_remote_blocked)
        self.clear()

    # ---------------------------------------------------
    # 화면 구성
    # ---------------------------------------------------
    def _build_header(self):
        self.header = QFrame()
        self.header.setObjectName("mailHeader")
        outer = QVBoxLayout(self.header)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.subject_label = QLabel()
        self.subject_label.setObjectName("subjectLabel")
        self.subject_label.setWordWrap(True)
        self.subject_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        top.addWidget(self.subject_label, 1)

        self.tool_layout = QHBoxLayout()
        self.tool_layout.setSpacing(6)

        self.pdf_btn = QPushButton("🖨️ PDF 저장")
        self.pdf_btn.setToolTip("메일을 헤더 포함 A4 PDF로 저장 (Ctrl+P)")
        self.pdf_btn.clicked.connect(self.export_pdf)
        self.tool_layout.addWidget(self.pdf_btn)

        self.source_btn = QPushButton("🔍 원본 소스")
        self.source_btn.setToolTip("EML 원본 MIME 소스 조회 (Ctrl+U)")
        self.source_btn.clicked.connect(self.view_source)
        self.tool_layout.addWidget(self.source_btn)

        self.text_btn = QPushButton("📝 텍스트로 보기")
        self.text_btn.setCheckable(True)
        self.text_btn.setToolTip("HTML / 텍스트 보기 전환 (Ctrl+T)")
        self.text_btn.toggled.connect(self._on_text_toggled)
        self.tool_layout.addWidget(self.text_btn)
        top.addLayout(self.tool_layout)
        top.setAlignment(self.tool_layout, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self._rows = {}
        for row, (key, title) in enumerate((("from", "보낸 사람"), ("to", "받는 사람"), ("cc", "참조"), ("bcc", "숨은 참조"))):
            k = QLabel(title)
            k.setObjectName("headerKey")
            k.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
            v = QLabel()
            v.setObjectName("headerValue")
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(k, row, 0)
            grid.addWidget(v, row, 1)
            self._rows[key] = (k, v)
        self.date_label = QLabel()
        self.date_label.setObjectName("dateLabel")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.date_label, 0, 2)
        grid.setColumnStretch(1, 1)
        outer.addLayout(grid)
        return self.header

    def _build_remote_bar(self):
        self.remote_bar = QFrame()
        self.remote_bar.setObjectName("remoteBar")
        row = QHBoxLayout(self.remote_bar)
        row.setContentsMargins(16, 6, 12, 6)
        row.setSpacing(8)
        self.remote_label = QLabel()
        row.addWidget(self.remote_label, 1)
        self.remote_btn = QPushButton("🖼️ 이미지 표시")
        self.remote_btn.setObjectName("warnButton")
        self.remote_btn.setToolTip("이 메일의 외부 이미지를 불러옵니다 (Ctrl+I)")
        self.remote_btn.clicked.connect(self.allow_remote_images)
        row.addWidget(self.remote_btn)
        self.remote_bar.hide()
        return self.remote_bar

    # ---------------------------------------------------
    # 공개 API
    # ---------------------------------------------------
    @property
    def parsed(self):
        return self._parsed

    def clear(self):
        self._parsed = None
        self._release_resources()
        self.header.hide()
        self.remote_bar.hide()
        self.attach_bar.set_attachments([])
        self.view.setHtml(welcome_html(self.theme))

    def show_error(self, path, error):
        self.clear()
        self.header.show()
        self.subject_label.setText("⚠️ 메일을 열 수 없습니다")
        for key, (k, v) in self._rows.items():
            visible = key == "from"
            k.setVisible(visible)
            v.setVisible(visible)
        self._rows["from"][0].setText("파일")
        self._rows["from"][1].setText(f"{path}\n{error}")
        self.date_label.clear()
        self.text_btn.setEnabled(False)

    def show_email(self, parsed):
        self._parsed = parsed
        self._release_resources()
        self._res = register_resources(MailResources())
        for key, att in parsed.inline_parts.items():
            self._res.add_image(key, att.content_type, att.data)

        self._fill_header(parsed)
        self.attach_bar.set_attachments(parsed.visible_attachments)

        has_html = bool(parsed.html)
        self.text_btn.blockSignals(True)
        self.text_btn.setChecked(not has_html)
        self.text_btn.setEnabled(has_html)
        self.text_btn.blockSignals(False)
        self._mode = "html" if has_html else "text"
        self._render()

    def toggle_text_mode(self):
        if self.text_btn.isEnabled():
            self.text_btn.toggle()

    def view_source(self):
        if not self._parsed:
            return
        dlg = SourceViewerDialog(self._parsed, self)
        dlg.exec()

    def export_pdf(self):
        if not self._parsed or not self._res:
            return
        default_name = safe_filename(f"{self._parsed.subject}.pdf")
        path, _ = QFileDialog.getSaveFileName(
            self, "PDF로 메일 저장", default_name, "PDF 문서 (*.pdf);;모든 파일 (*.*)"
        )
        if not path:
            return

        self.statusMessage.emit("PDF 생성 중...")

        # 인쇄용 전용 페이지 (헤더 정보 블록 + 본문 합성)
        print_doc = build_print_document(self._parsed, self._res.token, self._mode)
        print_page = MailPage(self)
        self._print_page = print_page  # 가비지 컬렉션 방지

        layout = QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(12, 12, 12, 12),
            QPageLayout.Unit.Millimeter,
        )

        def on_loaded(ok):
            if not ok:
                self.statusMessage.emit("PDF 인쇄 페이지 로드 실패")
                self._print_page = None
                return
            print_page.printToPdf(path, layout)

        def on_finished(out_path, success):
            self._print_page = None
            if success:
                self.statusMessage.emit(f"PDF 저장 완료: {out_path}")
                reply = QMessageBox.question(
                    self,
                    "PDF 저장 완료",
                    f"PDF 저장이 완료되었습니다.\n{out_path}\n\n파일을 바로 여시겠습니까?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if reply == QMessageBox.StandardButton.Yes:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(out_path))
            else:
                QMessageBox.critical(self, "PDF 저장 실패", "PDF 파일을 생성하지 못했습니다.")
                self.statusMessage.emit("PDF 저장 실패")

        print_page.loadFinished.connect(on_loaded)
        print_page.pdfPrintingFinished.connect(on_finished)
        self._res.set_document("print.html", print_doc)
        print_page.load(QUrl(resource_url(self._res.token, "print.html")))

    def allow_remote_images(self):
        if self._res is None or self._res.allow_remote:
            return
        self._res.allow_remote = True
        self._render()
        self.statusMessage.emit("외부 이미지를 표시합니다 (이 메일에만 적용)")

    def apply_theme(self, theme):
        self.theme = theme
        if self._parsed is None:
            self.view.setHtml(welcome_html(theme))
        elif self._mode == "text":
            self._render()

    # ---------------------------------------------------
    # 내부 동작
    # ---------------------------------------------------
    def _release_resources(self):
        unregister_resources(self._res)
        self._res = None

    def _fill_header(self, parsed):
        self.header.show()
        self.subject_label.setText(parsed.subject)
        self._rows["from"][0].setText("보낸 사람")
        values = {
            "from": parsed.sender,
            "to": parsed.to,
            "cc": parsed.cc,
            "bcc": parsed.bcc,
        }
        for key, (k, v) in self._rows.items():
            text = ", ".join(a.display() for a in values[key])
            k.setVisible(bool(text) or key in ("from", "to"))
            v.setVisible(bool(text) or key in ("from", "to"))
            v.setText(text or "-")
        self.date_label.setText(parsed.date_display)

    def _render(self):
        parsed, res = self._parsed, self._res
        if parsed is None or res is None:
            return
        if self._mode == "html":
            res.set_document("body.html", build_html_body(parsed, res.token))
            path = "body.html"
            self._static_remote = 0 if res.allow_remote else count_remote_refs(parsed.html)
        else:
            res.set_document("text.html", build_text_body(parsed, theme=self.theme))
            path = "text.html"
            self._static_remote = 0
        self._blocked = 0
        self._update_remote_bar()
        self.view.load(QUrl(resource_url(res.token, path)))

    def _on_text_toggled(self, checked):
        self._mode = "text" if checked else "html"
        self._render()

    def _on_remote_blocked(self, token, _url):
        if self._res is not None and token == self._res.token and self._mode == "html":
            self._blocked += 1
            self._update_remote_bar()

    def _update_remote_bar(self):
        count = max(self._blocked, self._static_remote)
        if count <= 0 or self._res is None or self._res.allow_remote:
            self.remote_bar.hide()
            return
        self.remote_label.setText(
            f"🛡️ 외부 이미지 {count}개를 차단했습니다. 발신자가 메일 열람 여부를 추적하는 것을 막아줍니다."
        )
        self.remote_bar.show()

