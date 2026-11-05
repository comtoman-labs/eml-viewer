"""
EML Viewer - Attachment Bar
메일 본문 위에 첨부파일 칩 목록을 표시하고 열기/저장 기능을 제공합니다.
"""

import os

from PySide6.QtCore import QStandardPaths, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
    QWidget,
)

from core import attachment_store
from core.eml_parser import format_size

MAX_CHIP_NAME = 42


def _elide(name, limit=MAX_CHIP_NAME):
    if len(name) <= limit:
        return name
    stem, ext = os.path.splitext(name)
    keep = max(8, limit - len(ext) - 1)
    return stem[:keep] + "…" + ext


class AttachmentBar(QFrame):
    statusMessage = Signal(str)
    openMessageRequested = Signal(object)  # Attachment (첨부된 .eml)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("attachBar")
        self._attachments = []
        self._last_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

        self.title = QLabel("📎 첨부 0개")
        layout.addWidget(self.title)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("attachScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setFixedHeight(40)
        self.chips = QWidget()
        self.chips.setObjectName("attachChips")
        self.chips_layout = QHBoxLayout(self.chips)
        self.chips_layout.setContentsMargins(0, 0, 0, 0)
        self.chips_layout.setSpacing(6)
        self.chips_layout.addStretch(1)
        self.scroll.setWidget(self.chips)
        layout.addWidget(self.scroll, 1)

        self.save_all_btn = QPushButton("💾 모두 저장")
        self.save_all_btn.setToolTip("첨부파일 전체를 폴더에 저장")
        self.save_all_btn.clicked.connect(self.save_all)
        layout.addWidget(self.save_all_btn)

        self.hide()

    # ---------------------------------------------------
    def set_attachments(self, attachments):
        self._attachments = list(attachments)
        while self.chips_layout.count() > 1:
            item = self.chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for att in self._attachments:
            self.chips_layout.insertWidget(self.chips_layout.count() - 1, self._make_chip(att))

        total = sum(a.size for a in self._attachments)
        self.title.setText(f"📎 첨부 {len(self._attachments)}개 ({format_size(total)})")
        self.save_all_btn.setVisible(len(self._attachments) > 1)
        self.setVisible(bool(self._attachments))

    def _make_chip(self, att):
        icon = attachment_store.attachment_icon(att.filename, att.content_type)
        chip = QToolButton()
        chip.setObjectName("attachChip")
        chip.setText(f"{icon} {_elide(att.filename)}  ·  {format_size(att.size)}")
        chip.setToolTip(f"{att.filename}\n{att.content_type} · {format_size(att.size)}\n클릭: 열기 / ▾: 더보기")
        chip.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        chip.setCursor(Qt.CursorShape.PointingHandCursor)

        menu = QMenu(chip)
        menu.addAction("📂 열기", lambda a=att: self.open_attachment(a))
        menu.addAction("💾 다른 이름으로 저장…", lambda a=att: self.save_attachment(a))
        chip.setMenu(menu)
        chip.clicked.connect(lambda _=False, a=att: self.open_attachment(a))
        return chip

    # ---------------------------------------------------
    def open_attachment(self, att):
        if attachment_store.is_risky(att.filename):
            answer = QMessageBox.warning(
                self,
                "실행 파일 경고",
                f"'{att.filename}'은(는) 실행될 수 있는 파일 형식입니다.\n"
                "보낸 사람을 신뢰할 수 없다면 열지 마세요.\n\n그래도 여시겠습니까?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            path = attachment_store.write_temp_copy(att)
        except OSError as e:
            QMessageBox.critical(self, "열기 실패", f"임시 파일을 만들 수 없습니다.\n{e}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self.statusMessage.emit(f"첨부파일 열기: {att.filename}")

    def save_attachment(self, att):
        default = os.path.join(self._last_dir, attachment_store.safe_filename(att.filename))
        path, _ = QFileDialog.getSaveFileName(self, "첨부파일 저장", default)
        if not path:
            return
        try:
            attachment_store.save_attachment(att, path)
        except OSError as e:
            QMessageBox.critical(self, "저장 실패", str(e))
            return
        self._last_dir = os.path.dirname(path)
        self.statusMessage.emit(f"저장 완료: {path}")

    def save_all(self):
        if not self._attachments:
            return
        folder = QFileDialog.getExistingDirectory(self, "첨부파일을 저장할 폴더 선택", self._last_dir)
        if not folder:
            return
        try:
            saved = attachment_store.save_all(self._attachments, folder)
        except OSError as e:
            QMessageBox.critical(self, "저장 실패", str(e))
            return
        self._last_dir = folder
        self.statusMessage.emit(f"첨부파일 {len(saved)}개 저장 완료: {folder}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

