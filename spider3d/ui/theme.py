"""Style sheet for the translucent widgets drawn over the 3D view."""

STYLE = """
QFrame#panel {
    background: rgba(18, 15, 13, 215);
    border: 1px solid rgba(255, 255, 255, 28);
    border-radius: 12px;
}
QFrame#panel QWidget { background: transparent; color: #e9e2d8; font-size: 12px; }
QFrame#panel QLabel#group {
    color: #e8914a; font-size: 11px; font-weight: bold; padding-top: 8px;
}
QSlider::groove:horizontal {
    height: 4px; border-radius: 2px; background: rgba(255, 255, 255, 40);
}
QSlider::sub-page:horizontal { border-radius: 2px; background: #d96f2a; }
QSlider::handle:horizontal {
    width: 12px; height: 12px; margin: -5px 0; border-radius: 6px;
    background: #f4ece0;
}
QFrame#panel QComboBox, QFrame#panel QPushButton, QPushButton#overlay {
    background: rgba(255, 255, 255, 22); border: 1px solid rgba(255, 255, 255, 30);
    border-radius: 6px; padding: 4px 10px; color: #f1eae0;
}
QFrame#panel QPushButton:hover, QPushButton#overlay:hover {
    background: rgba(217, 111, 42, 120);
}
QPushButton#overlay { background: rgba(18, 15, 13, 170); font-size: 13px; }
QFrame#panel QComboBox QAbstractItemView {
    background: #1d1916; color: #f1eae0; selection-background-color: #a8541f;
}
QFrame#panel QCheckBox::indicator {
    width: 13px; height: 13px; border-radius: 3px;
    border: 1px solid rgba(255, 255, 255, 90);
}
QFrame#panel QCheckBox::indicator:checked { background: #d96f2a; }
QLabel#hint, QLabel#status {
    background: rgba(18, 15, 13, 150); color: #f4ede3; border-radius: 8px;
    padding: 6px 12px;
}
QLabel#hint { font-size: 14px; }
QLabel#status { font-size: 11px; color: #cfc5b8; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 6px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,60); border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""
