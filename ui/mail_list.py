"""
EML Viewer - Mail List Panel
좌측 메일 목록: 폴더 안의 .eml 파일을 백그라운드에서 스캔해 제목/보낸 사람/날짜/크기로 표시합니다.
"""

import os

from PySide6.QtCore import QItemSelectionModel, QSortFilterProxyModel, Qt, QThread, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from core.eml_parser import MailSummary, format_size, parse_summary

PATH_ROLE = Qt.ItemDataRole.UserRole + 1
SORT_ROLE = Qt.ItemDataRole.UserRole + 2

COL_ATTACH, COL_SUBJECT, COL_SENDER, COL_DATE, COL_SIZE = range(5)
HEADERS = ["📎", "제목", "보낸 사람", "날짜", "크기"]


class ScanWorker(QThread):
    """폴더 내 .eml 요약 정보를 백그라운드에서 수집"""

    scanned = Signal(int, list)  # (generation, [MailSummary])

    def __init__(self, folder, generation, parent=None):
        super().__init__(parent)
        self.folder = folder
        self.generation = generation

    def run(self):
        results = []
        try:
            entries = [e for e in os.scandir(self.folder) if e.is_file() and e.name.lower().endswith(".eml")]
        except OSError:
            entries = []
        for entry in entries:
            if self.isInterruptionRequested():
                return
            try:
                results.append(parse_summary(entry.path))
            except Exception as e:  # 손상된 파일도 목록에는 표시
                results.append(
                    MailSummary(path=entry.path, subject=f"(읽기 실패) {entry.name}", sender="", error=str(e))
                )
        self.scanned.emit(self.generation, results)


class MailFilterProxy(QSortFilterProxyModel):
    """제목 / 보낸 사람 / 파일명 통합 검색"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.needle = ""

    def set_needle(self, text):
        self.needle = (text or "").strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        needle = self.needle
        if not needle:
            return True
        model = self.sourceModel()
        for col in (COL_SUBJECT, COL_SENDER):
            if needle in (model.index(source_row, col, source_parent).data() or "").lower():
                return True
        path = model.index(source_row, COL_SUBJECT, source_parent).data(PATH_ROLE) or ""
        return needle in os.path.basename(path).lower()


class MailListPanel(QWidget):
    mailSelected = Signal(str)
    openFileRequested = Signal()
    openFolderRequested = Signal()
    statusMessage = Signal(str)
    toggleThemeRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.folder = ""
        self._generation = 0
        self._worker = None
        self._pending_select = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_header())

        self.path_label = QLabel("폴더를 열어주세요")
        self.path_label.setObjectName("pathLabel")
        layout.addWidget(self.path_label)

        search_wrap = QWidget()
        search_layout = QHBoxLayout(search_wrap)
        search_layout.setContentsMargins(8, 6, 8, 8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 제목, 보낸 사람, 파일명 검색…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._on_search)
        search_layout.addWidget(self.search)
        layout.addWidget(search_wrap)

        self.model = QStandardItemModel(0, len(HEADERS), self)
        self.model.setHorizontalHeaderLabels(HEADERS)
        self.proxy = MailFilterProxy(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(SORT_ROLE)

        self.tree = QTreeView()
        self.tree.setModel(self.proxy)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSortingEnabled(True)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.sortByColumn(COL_DATE, Qt.SortOrder.DescendingOrder)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(COL_ATTACH, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(COL_SUBJECT, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_SENDER, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_DATE, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_SIZE, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(COL_ATTACH, 30)
        header.resizeSection(COL_SENDER, 120)
        header.resizeSection(COL_DATE, 118)
        header.resizeSection(COL_SIZE, 64)
        self.tree.selectionModel().currentRowChanged.connect(self._on_current_changed)
        layout.addWidget(self.tree, 1)

    def _build_header(self):
        frame = QFrame()
        frame.setObjectName("panelHeader")
        row = QHBoxLayout(frame)
        row.setContentsMargins(10, 8, 8, 8)
        row.setSpacing(6)
        title = QLabel("📬 메일 목록")
        title.setObjectName("panelTitle")
        row.addWidget(title)
        self.count_badge = QLabel("0")
        self.count_badge.setObjectName("badgeLabel")
        row.addWidget(self.count_badge)
        row.addStretch(1)

        open_file = QPushButton("📄 파일")
        open_file.setObjectName("primaryButton")
        open_file.setToolTip("EML 파일 열기 (Ctrl+O)")
        open_file.clicked.connect(self.openFileRequested)
        open_folder = QPushButton("📁 폴더")
        open_folder.setToolTip("EML 폴더 열기 (Ctrl+Shift+O)")
        open_folder.clicked.connect(self.openFolderRequested)
        refresh = QPushButton("🔄")
        refresh.setToolTip("목록 새로고침 (F5)")
        refresh.clicked.connect(self.refresh)

        self.theme_btn = QPushButton("🌙 Dark")
        self.theme_btn.setObjectName("themeButton")
        self.theme_btn.setToolTip("Light 모드로 전환 (F6)")
        self.theme_btn.clicked.connect(self.toggleThemeRequested)

        for b in (open_file, open_folder, refresh, self.theme_btn):
            row.addWidget(b)
        return frame

    # ---------------------------------------------------
    # 공개 API
    # ---------------------------------------------------
    def load_folder(self, folder, select_path=None):
        folder = os.path.normpath(folder)
        self.folder = folder
        self._pending_select = os.path.normcase(os.path.normpath(select_path)) if select_path else None
        self.path_label.setText(folder)
        self.path_label.setToolTip(folder)
        self._generation += 1
        if self._worker is not None and self._worker.isRunning():
            self._worker.requestInterruption()
        self._worker = ScanWorker(folder, self._generation, self)
        self._worker.scanned.connect(self._on_scanned)
        self._worker.start()
        self.statusMessage.emit(f"폴더 스캔 중: {folder}")

    def refresh(self):
        if self.folder:
            self.load_folder(self.folder, select_path=self.current_path())

    def current_path(self):
        index = self.tree.currentIndex()
        if not index.isValid():
            return None
        return index.siblingAtColumn(COL_SUBJECT).data(PATH_ROLE)

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def set_theme(self, theme):
        if theme == "dark":
            self.theme_btn.setText("🌙 Dark")
            self.theme_btn.setToolTip("Light 모드로 전환 (F6)")
        else:
            self.theme_btn.setText("☀️ Light")
            self.theme_btn.setToolTip("Dark 모드로 전환 (F6)")

    def shutdown(self):
        if self._worker is not None and self._worker.isRunning():
            self._worker.requestInterruption()
            self._worker.wait(2000)

    # ---------------------------------------------------
    # 내부 동작
    # ---------------------------------------------------
    def _on_scanned(self, generation, summaries):
        if generation != self._generation:
            return  # 더 최근에 요청된 폴더가 있으면 무시
        self.tree.selectionModel().blockSignals(True)
        self.model.removeRows(0, self.model.rowCount())
        for s in summaries:
            self.model.appendRow(self._make_row(s))
        self.tree.selectionModel().blockSignals(False)
        self.tree.sortByColumn(self.tree.header().sortIndicatorSection(), self.tree.header().sortIndicatorOrder())
        self.count_badge.setText(str(len(summaries)))
        self.statusMessage.emit(f"메일 {len(summaries)}개 · {self.folder}")
        self._select_initial()

    def _make_row(self, s):
        attach = QStandardItem("📎" if s.has_attachment else "")
        attach.setData(1 if s.has_attachment else 0, SORT_ROLE)
        attach.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        subject = QStandardItem(s.subject)
        subject.setData(s.path, PATH_ROLE)
        subject.setData(s.subject.lower(), SORT_ROLE)
        subject.setToolTip(f"{s.subject}\n{s.path}" + (f"\n⚠️ {s.error}" if s.error else ""))

        sender = QStandardItem(s.sender)
        sender.setData(s.sender.lower(), SORT_ROLE)
        sender.setToolTip(s.sender)

        date = QStandardItem(s.date_display)
        date.setData(s.timestamp, SORT_ROLE)

        size = QStandardItem(format_size(s.size))
        size.setData(s.size, SORT_ROLE)
        size.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return [attach, subject, sender, date, size]

    def _select_initial(self):
        target_row = 0 if self.proxy.rowCount() else -1
        if self._pending_select:
            for row in range(self.proxy.rowCount()):
                path = self.proxy.index(row, COL_SUBJECT).data(PATH_ROLE) or ""
                if os.path.normcase(os.path.normpath(path)) == self._pending_select:
                    target_row = row
                    break
        self._pending_select = None
        if target_row >= 0:
            index = self.proxy.index(target_row, COL_SUBJECT)
            self.tree.selectionModel().setCurrentIndex(
                index,
                QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows,
            )
            self.tree.scrollTo(index)

    def _on_current_changed(self, current, _previous):
        if not current.isValid():
            return
        path = current.siblingAtColumn(COL_SUBJECT).data(PATH_ROLE)
        if path:
            self.mailSelected.emit(path)

    def _on_search(self, text):
        self.proxy.set_needle(text)
