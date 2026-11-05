"""
EML Viewer - Main Window
좌측 메일 목록 + 우측 메일 보기 분할 화면, 단축키, 드래그&드롭 처리.
"""

import os

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QLabel, QMainWindow, QMessageBox, QSplitter, QWidget

from core.eml_parser import format_size, parse_eml
from ui.mail_list import MailListPanel
from ui.mail_view import MailViewPanel

APP_NAME = "EML Viewer"


class MainWindow(QMainWindow):
    def __init__(self, initial_path=None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1500, 920)
        self._last_dir = os.path.expanduser("~")
        self.current_theme = "dark"

        self.list_panel = MailListPanel()
        self.view_panel = MailViewPanel(theme=self.current_theme)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.list_panel)
        self.splitter.addWidget(self.view_panel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([460, 1040])
        self.splitter.setChildrenCollapsible(False)
        self.setCentralWidget(self.splitter)

        self.status_label = QLabel("준비")
        self.file_label = QLabel("")
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.file_label)

        self.list_panel.mailSelected.connect(self.show_mail)
        self.list_panel.openFileRequested.connect(self.open_file_dialog)
        self.list_panel.openFolderRequested.connect(self.open_folder_dialog)
        self.list_panel.toggleThemeRequested.connect(self.toggle_theme)
        self.list_panel.statusMessage.connect(self.set_status)
        self.view_panel.statusMessage.connect(self.set_status)

        self._create_actions()

        # 웹뷰 위에 떨어뜨린 파일까지 받기 위해 앱 전체 이벤트 필터 사용
        from PySide6.QtWidgets import QApplication

        QApplication.instance().installEventFilter(self)

        if initial_path:
            QTimer.singleShot(0, lambda: self.open_path(initial_path))

    # ---------------------------------------------------
    # 단축키
    # ---------------------------------------------------
    def _create_actions(self):
        def add(text, shortcut, slot):
            action = QAction(text, self)
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            action.triggered.connect(slot)
            self.addAction(action)
            return action

        add("파일 열기", "Ctrl+O", self.open_file_dialog)
        add("폴더 열기", "Ctrl+Shift+O", self.open_folder_dialog)
        add("새로고침", "F5", self.list_panel.refresh)
        add("검색", "Ctrl+F", self.list_panel.focus_search)
        add("텍스트 보기 전환", "Ctrl+T", self.view_panel.toggle_text_mode)
        add("외부 이미지 표시", "Ctrl+I", self.view_panel.allow_remote_images)
        add("PDF로 저장", "Ctrl+P", self.view_panel.export_pdf)
        add("원본 소스 보기", "Ctrl+U", self.view_panel.view_source)
        add("테마 전환", "F6", self.toggle_theme)

    # ---------------------------------------------------
    # 열기
    # ---------------------------------------------------
    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "EML 파일 열기", self._start_dir(), "EML 파일 (*.eml);;모든 파일 (*.*)"
        )
        if path:
            self.open_path(path)

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "EML 폴더 열기", self._start_dir())
        if folder:
            self.open_path(folder)

    def open_path(self, path):
        path = os.path.abspath(path)
        if os.path.isdir(path):
            self._last_dir = path
            self.list_panel.load_folder(path)
        elif os.path.isfile(path):
            self._last_dir = os.path.dirname(path)
            self.list_panel.load_folder(self._last_dir, select_path=path)
        else:
            QMessageBox.warning(self, "열기 실패", f"경로를 찾을 수 없습니다.\n{path}")

    def _start_dir(self):
        return self.list_panel.folder or self._last_dir

    def show_mail(self, path):
        try:
            parsed = parse_eml(path)
        except Exception as e:
            self.view_panel.show_error(path, e)
            self.set_status(f"메일 파싱 실패: {e}")
            return
        self.view_panel.show_email(parsed)
        self.setWindowTitle(f"{parsed.subject} - {APP_NAME}")
        self.file_label.setText(f"{os.path.basename(path)} · {format_size(len(parsed.raw))}")

    def set_status(self, message):
        self.status_label.setText(message)

    def toggle_theme(self):
        from PySide6.QtWidgets import QApplication
        from ui.styles import build_qss

        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        app = QApplication.instance()
        if app:
            app.setStyleSheet(build_qss(self.current_theme))
        self.list_panel.set_theme(self.current_theme)
        self.view_panel.apply_theme(self.current_theme)
        theme_name = "Light" if self.current_theme == "light" else "Dark"
        self.set_status(f"테마 전환: {theme_name} 모드")

    # ---------------------------------------------------
    # 드래그 & 드롭
    # ---------------------------------------------------
    @staticmethod
    def _dropped_paths(mime):
        if not mime or not mime.hasUrls():
            return []
        paths = []
        for url in mime.urls():
            local = url.toLocalFile()
            if local and (os.path.isdir(local) or local.lower().endswith(".eml")):
                paths.append(local)
        return paths

    def eventFilter(self, obj, event):
        etype = event.type()
        if etype in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            if isinstance(obj, QWidget) and obj.window() is self:
                paths = self._dropped_paths(event.mimeData())
                if paths:
                    event.acceptProposedAction()
                    if etype == QEvent.Type.Drop:
                        self.open_path(paths[0])
                    return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        self.list_panel.shutdown()
        super().closeEvent(event)
