"""
EML Viewer - Application Styles & Themes
모던 다크 / 라이트 QSS 테마 및 웰컴 페이지 스타일.
"""

DARK = {
    "bg": "#1e1e24",
    "bg_alt": "#181920",
    "panel": "#252733",
    "panel_border": "#303342",
    "button": "#2d3142",
    "button_border": "#3d4257",
    "button_hover": "#383c50",
    "button_hover_border": "#4b526d",
    "button_pressed": "#232634",
    "text": "#e1e4e8",
    "text_strong": "#f3f4f6",
    "text_muted": "#9ca3af",
    "accent": "#3b82f6",
    "accent_strong": "#2563eb",
    "accent_soft": "#60a5fa",
    "selection": "#1e3a8a",
    "selection_text": "#ffffff",
    "hover": "#252733",
    "scroll": "#343746",
    "warn_bg": "#3a2f12",
    "warn_border": "#a16207",
    "warn_text": "#fde68a",
    "chip": "#242938",
}

LIGHT = {
    "bg": "#f3f4f6",
    "bg_alt": "#ffffff",
    "panel": "#ffffff",
    "panel_border": "#e5e7eb",
    "button": "#f9fafb",
    "button_border": "#d1d5db",
    "button_hover": "#f3f4f6",
    "button_hover_border": "#9ca3af",
    "button_pressed": "#e5e7eb",
    "text": "#374151",
    "text_strong": "#111827",
    "text_muted": "#6b7280",
    "accent": "#2563eb",
    "accent_strong": "#1d4ed8",
    "accent_soft": "#3b82f6",
    "selection": "#2563eb",
    "selection_text": "#ffffff",
    "hover": "#f3f4f6",
    "scroll": "#cbd5e1",
    "warn_bg": "#fef9c3",
    "warn_border": "#facc15",
    "warn_text": "#854d0e",
    "chip": "#eff6ff",
}

THEMES = {"dark": DARK, "light": LIGHT}

_QSS_TEMPLATE = """
/* Global Window & Fonts */
QWidget {{
    font-family: "Pretendard", "Malgun Gothic", "Segoe UI", sans-serif;
    font-size: 10pt;
    color: {text};
    background-color: {bg};
}}

/* Main Splitter */
QSplitter::handle {{ background-color: {panel_border}; width: 2px; }}
QSplitter::handle:hover {{ background-color: {accent}; }}

/* Headers & Panels */
QFrame#panelHeader {{
    background-color: {panel};
    border-bottom: 1px solid {panel_border};
}}
QLabel#panelTitle {{
    font-size: 13px;
    font-weight: 700;
    color: {text_strong};
    background: transparent;
}}
QLabel#badgeLabel {{
    background-color: {chip};
    color: {accent_soft};
    border: 1px solid {accent};
    border-radius: 6px;
    padding: 1px 8px;
    font-weight: 600;
    font-size: 11px;
}}
QLabel#pathLabel {{
    color: {text_muted};
    font-size: 11px;
    padding: 4px 10px 0 10px;
    background: transparent;
}}

/* Mail Header (subject, from, to ...) */
QFrame#mailHeader {{
    background-color: {panel};
    border-bottom: 1px solid {panel_border};
}}
QFrame#mailHeader QLabel {{ background: transparent; }}
QLabel#subjectLabel {{
    font-size: 17px;
    font-weight: 700;
    color: {text_strong};
}}
QLabel#headerKey {{
    color: {text_muted};
    font-size: 12px;
    font-weight: 600;
    padding-right: 6px;
}}
QLabel#headerValue {{
    color: {text};
    font-size: 12px;
}}
QLabel#dateLabel {{
    color: {text_muted};
    font-size: 12px;
}}

/* Remote content warning bar */
QFrame#remoteBar {{
    background-color: {warn_bg};
    border-bottom: 1px solid {warn_border};
}}
QFrame#remoteBar QLabel {{
    color: {warn_text};
    background: transparent;
    font-size: 12px;
}}

/* Attachment bar */
QFrame#attachBar {{
    background-color: {bg_alt};
    border-bottom: 1px solid {panel_border};
}}
QFrame#attachBar QLabel {{ background: transparent; color: {text_muted}; font-size: 12px; font-weight: 600; }}
QScrollArea#attachScroll, QWidget#attachChips {{ background: transparent; border: none; }}
QToolButton#attachChip {{
    background-color: {chip};
    border: 1px solid {button_border};
    border-radius: 6px;
    color: {text_strong};
    padding: 4px 22px 4px 8px;
    font-size: 12px;
}}
QToolButton#attachChip:hover {{ border-color: {accent}; background-color: {button_hover}; }}
QToolButton#attachChip::menu-button {{
    border-left: 1px solid {button_border};
    width: 16px;
}}

/* Push Buttons */
QPushButton, QToolButton {{
    background-color: {button};
    border: 1px solid {button_border};
    border-radius: 6px;
    color: {text_strong};
    padding: 4px 10px;
    font-weight: 500;
    font-size: 12px;
}}
QPushButton:hover, QToolButton:hover {{
    background-color: {button_hover};
    border-color: {button_hover_border};
}}
QPushButton:pressed, QToolButton:pressed {{ background-color: {button_pressed}; }}
QPushButton:checked {{
    background-color: {selection};
    border-color: {accent};
    color: {selection_text};
}}
QPushButton:disabled {{ color: {text_muted}; background-color: {bg_alt}; }}
QPushButton#primaryButton {{
    background-color: {accent_strong};
    border: 1px solid {accent};
    color: #ffffff;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{ background-color: #1d4ed8; border-color: {accent_soft}; }}
QPushButton#warnButton {{
    background-color: #a16207;
    border: 1px solid #ca8a04;
    color: #ffffff;
    font-weight: 600;
}}
QPushButton#warnButton:hover {{ background-color: #854d0e; }}
QPushButton#themeButton {{
    font-weight: 600;
}}

/* Line Edit / Search Input */
QLineEdit {{
    background-color: {bg_alt};
    border: 1px solid {panel_border};
    border-radius: 6px;
    padding: 6px 10px;
    color: {text_strong};
    font-size: 12px;
}}
QLineEdit:focus {{ border-color: {accent}; }}

/* Mail list */
QTreeView {{
    background-color: {bg_alt};
    alternate-background-color: {bg};
    border: none;
    color: {text};
    font-size: 12px;
    outline: none;
}}
QTreeView::item {{ height: 30px; padding: 0 4px; }}
QTreeView::item:hover {{ background-color: {hover}; }}
QTreeView::item:selected {{ background-color: {selection}; color: {selection_text}; }}
QHeaderView::section {{
    background-color: {panel};
    color: {text_muted};
    padding: 5px;
    border: none;
    border-bottom: 1px solid {panel_border};
    font-weight: 600;
    font-size: 11px;
}}

/* Source viewer */
QPlainTextEdit#sourceEditor {{
    background-color: {bg_alt};
    color: {text};
    border: none;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
    selection-background-color: #264f78;
}}

/* Menus */
QMenu {{
    background-color: {panel};
    border: 1px solid {button_border};
    padding: 4px;
}}
QMenu::item {{ padding: 6px 20px; border-radius: 4px; color: {text_strong}; }}
QMenu::item:selected {{ background-color: {accent}; color: #ffffff; }}
QMenu::separator {{ height: 1px; background: {panel_border}; margin: 4px 6px; }}

/* Status Bar */
QStatusBar {{
    background-color: {bg_alt};
    color: {text_muted};
    border-top: 1px solid {panel_border};
    font-size: 12px;
}}
QStatusBar QLabel {{ color: {text_muted}; background: transparent; padding: 0 8px; }}

/* Scrollbars */
QScrollBar:vertical {{ border: none; background: {bg_alt}; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {scroll}; min-height: 20px; border-radius: 4px; }}
QScrollBar::handle:vertical:hover {{ background: {button_hover_border}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ border: none; background: {bg_alt}; height: 8px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {scroll}; min-width: 20px; border-radius: 4px; }}
QScrollBar::handle:horizontal:hover {{ background: {button_hover_border}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* Tooltip */
QToolTip {{
    background-color: {panel};
    color: {text_strong};
    border: 1px solid {panel_border};
    padding: 6px 10px;
    border-radius: 4px;
    font-size: 12px;
}}
"""


def build_qss(theme="dark"):
    palette = THEMES.get(theme, DARK)
    return _QSS_TEMPLATE.format(**palette)


def welcome_html(theme="dark"):
    """메일을 선택하기 전 우측 화면에 표시할 안내 페이지"""
    c = THEMES.get(theme, DARK)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{{height:100%;margin:0;background:{c['bg']};color:{c['text']};
font-family:"Pretendard","Malgun Gothic","Segoe UI",sans-serif;}}
.wrap{{height:100%;display:flex;align-items:center;justify-content:center;}}
.card{{text-align:center;padding:40px 56px;border:1px dashed {c['button_border']};border-radius:16px;
background:{c['panel']};box-shadow: 0 4px 12px rgba(0,0,0,0.05);}}
h1{{font-size:22px;margin:12px 0 6px;color:{c['text_strong']};}}
p{{color:{c['text_muted']};font-size:13px;margin:4px 0;}}
.icon{{font-size:48px;}}
kbd{{background:{c['button']};border:1px solid {c['button_border']};border-radius:4px;padding:2px 6px;
font-size:12px;color:{c['text_strong']};}}
</style></head><body><div class="wrap"><div class="card">
<div class="icon">📧</div>
<h1>EML 파일을 열어주세요</h1>
<p>.eml 파일이나 폴더를 이 창에 끌어다 놓아도 됩니다.</p>
<p style="margin-top:16px"><kbd>Ctrl+O</kbd> 파일 열기 &nbsp; <kbd>Ctrl+Shift+O</kbd> 폴더 열기 &nbsp; <kbd>F6</kbd> 테마 전환</p>
</div></div></body></html>"""
