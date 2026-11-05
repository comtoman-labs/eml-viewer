"""
EML Viewer - Raw EML Source Viewer Dialog
메일 원본 MIME 소스를 확인하고 검색, 복사, 저장할 수 있는 다이얼로그.
"""

import os
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QApplication,
)

from core.attachment_store import safe_filename
from core.charset_utils import decode_bytes
from core.eml_parser import format_size


class SourceViewerDialog(QDialog):
    def __init__(self, parsed, parent=None):
        super().__init__(parent)
        self.parsed = parsed
        self.setWindowTitle(f"원본 소스 - {parsed.subject}")
        self.resize(960, 680)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # ---------------------------------------------------
        # 상단 툴바
        # ---------------------------------------------------
        toolbar = QFrame()
        toolbar.setObjectName("panelHeader")
        tool_layout = QHBoxLayout(toolbar)
        tool_layout.setContentsMargins(8, 6, 8, 6)
        tool_layout.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("🔍 소스 내 검색 (Enter: 다음)...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.returnPressed.connect(self._find_next)
        tool_layout.addWidget(self.search_edit, 1)

        self.wrap_btn = QPushButton("줄바꿈 켜기")
        self.wrap_btn.setCheckable(True)
        self.wrap_btn.setChecked(False)
        self.wrap_btn.toggled.connect(self._toggle_wrap)
        tool_layout.addWidget(self.wrap_btn)

        copy_btn = QPushButton("📋 전체 복사")
        copy_btn.setToolTip("클립보드에 원본 텍스트 전체 복사")
        copy_btn.clicked.connect(self._copy_all)
        tool_layout.addWidget(copy_btn)

        save_btn = QPushButton("💾 파일로 저장…")
        save_btn.setToolTip("원본 .eml 파일로 다른 위치에 저장")
        save_btn.clicked.connect(self._save_file)
        tool_layout.addWidget(save_btn)

        layout.addWidget(toolbar)

        # ---------------------------------------------------
        # 본문 에디터 (읽기 전용)
        # ---------------------------------------------------
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("sourceEditor")
        self.editor.setReadOnly(True)
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        # 텍스트 로드
        source_text = decode_bytes(parsed.raw)
        self.editor.setPlainText(source_text)
        layout.addWidget(self.editor, 1)

        # ---------------------------------------------------
        # 하단 상태 표시
        # ---------------------------------------------------
        bottom = QHBoxLayout()
        line_count = len(source_text.splitlines())
        info_label = QLabel(f"크기: {format_size(len(parsed.raw))} · 총 {line_count:,}줄 · UTF-8 디코딩")
        info_label.setStyleSheet("color: #9ca3af; font-size: 11px;")
        bottom.addWidget(info_label)
        bottom.addStretch(1)

        close_btn = QPushButton("닫기 (Esc)")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

    # ---------------------------------------------------
    # 이벤트 핸들러
    # ---------------------------------------------------
    def _toggle_wrap(self, checked):
        if checked:
            self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
            self.wrap_btn.setText("줄바꿈 끄기")
        else:
            self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            self.wrap_btn.setText("줄바꿈 켜기")

    def _copy_all(self):
        text = self.editor.toPlainText()
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "복사 완료", f"원본 소스 ({format_size(len(text.encode('utf-8')))})를 클립보드에 복사했습니다.")

    def _save_file(self):
        default_name = safe_filename(f"{self.parsed.subject}.eml")
        path, _ = QFileDialog.getSaveFileName(self, "EML 원본 저장", default_name, "EML 파일 (*.eml);;모든 파일 (*.*)")
        if not path:
            return
        try:
            with open(path, "wb") as f:
                f.write(self.parsed.raw)
            QMessageBox.information(self, "저장 완료", f"파일을 저장했습니다:\n{path}")
        except OSError as e:
            QMessageBox.critical(self, "저장 실패", str(e))

    def _find_next(self):
        query = self.search_edit.text()
        if not query:
            return
        flags = QTextDocument.FindFlag(0)
        found = self.editor.find(query, flags)
        if not found:
            # 문서 처음부터 다시 검색
            cursor = self.editor.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.editor.setTextCursor(cursor)
            found = self.editor.find(query, flags)
            if not found:
                self.search_edit.setStyleSheet("border-color: #ef4444;")
                return
        self.search_edit.setStyleSheet("")

