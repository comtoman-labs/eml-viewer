"""
EML Viewer - Main Entry Point
Gmail 등에서 다운로드한 .eml 파일을 보는 PySide6 데스크톱 뷰어.

사용법:
    python main.py                  # 빈 화면으로 시작
    python main.py "메일.eml"        # 파일 바로 열기 (탐색기 '연결 프로그램' 지원)
    python main.py "D:\\메일폴더"     # 폴더 열기
"""

import ctypes
import os
import sys

# Windows 작업 표시줄 아이콘 분리 표시
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("emlviewer.viewer.app.1.0")
except Exception:
    pass

# 프로젝트 루트를 sys.path에 추가 (PyInstaller 빌드 대응)
if getattr(sys, "frozen", False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui.web_engine import register_scheme  # QtWebEngine 모듈은 QApplication보다 먼저 import
from ui.styles import build_qss
from ui.main_window import MainWindow


def main():
    # eml:// 내부 스킴은 QApplication 생성 전에 등록해야 함
    register_scheme()

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName("EML Viewer")
    app.setOrganizationName("EmlViewer")

    # Windows에서 QFont pointSize <= 0 경고 방지
    app_font = app.font()
    if app_font.pointSize() <= 0:
        app_font.setPointSize(10)
        app.setFont(app_font)

    app.setStyleSheet(build_qss("dark"))

    icon_candidates = [
        os.path.join(BASE_DIR, "icon.ico"),
        os.path.join(os.path.dirname(sys.executable), "icon.ico"),
    ]
    for ic in icon_candidates:
        if os.path.isfile(ic):
            app.setWindowIcon(QIcon(ic))
            break

    initial_path = sys.argv[1] if len(sys.argv) > 1 else None
    window = MainWindow(initial_path=initial_path)
    if not app.windowIcon().isNull():
        window.setWindowIcon(app.windowIcon())
    window.showMaximized()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
