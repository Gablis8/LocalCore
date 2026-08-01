DARK_THEME = """
QMainWindow, QWidget {
    background-color: #1a1a2e;
    color: #e0e0e0;
    font-family: 'Segoe UI', 'Arial', sans-serif;
}

QLabel {
    color: #e0e0e0;
    background: transparent;
}

QPushButton {
    background-color: #3a3a5c;
    color: #e0e0e0;
    border: 1px solid #4a4a6a;
    border-radius: 8px;
    padding: 8px 18px;
    font-size: 13px;
    min-height: 24px;
}
QPushButton:hover {
    background-color: #4a4a7a;
    border-color: #6a6a9a;
}
QPushButton:pressed {
    background-color: #2a2a4a;
}
QPushButton:disabled {
    background-color: #2a2a3a;
    color: #6a6a7a;
}

QTextEdit, QPlainTextEdit {
    background-color: #2a2a3e;
    color: #e0e0e0;
    border: 1px solid #3a3a5a;
    border-radius: 10px;
    padding: 10px 14px;
    font-size: 14px;
    selection-background-color: #4a6a9a;
}
QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #5a7aaa;
}

QScrollBar:vertical {
    background: #1a1a2e;
    width: 8px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #3a3a5a;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #5a5a7a;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #1a1a2e;
    height: 8px;
    border: none;
}
QScrollBar::handle:horizontal {
    background: #3a3a5a;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QListWidget {
    background-color: #1e1e34;
    border: none;
    border-radius: 8px;
    outline: none;
}
QListWidget::item {
    padding: 10px 14px;
    border-radius: 6px;
    color: #c0c0d0;
    border-bottom: 1px solid #2a2a44;
}
QListWidget::item:hover {
    background-color: #2a2a4a;
}
QListWidget::item:selected {
    background-color: #3a4a7a;
    color: #ffffff;
}

QLineEdit {
    background-color: #2a2a3e;
    color: #e0e0e0;
    border: 1px solid #3a3a5a;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
}
QLineEdit:focus {
    border-color: #5a7aaa;
}

QCheckBox {
    color: #c0c0d0;
    spacing: 10px;
    font-size: 13px;
}
QCheckBox::indicator {
    width: 20px;
    height: 20px;
    border-radius: 4px;
    border: 2px solid #4a4a6a;
    background: #2a2a3e;
}
QCheckBox::indicator:checked {
    background-color: #4a7aaa;
    border-color: #5a8abb;
}

QRadioButton {
    color: #c0c0d0;
    spacing: 10px;
    font-size: 13px;
}
QRadioButton::indicator {
    width: 20px;
    height: 20px;
    border-radius: 10px;
    border: 2px solid #4a4a6a;
    background: #2a2a3e;
}
QRadioButton::indicator:checked {
    background-color: #4a7aaa;
    border-color: #5a8abb;
}

QProgressBar {
    background-color: #2a2a3e;
    border: 1px solid #3a3a5a;
    border-radius: 8px;
    text-align: center;
    color: #e0e0e0;
    font-size: 12px;
    height: 22px;
}
QProgressBar::chunk {
    background-color: #4a7aaa;
    border-radius: 6px;
}

QSplitter::handle {
    background-color: #2a2a44;
    width: 2px;
}

QMenu {
    background-color: #2a2a3e;
    border: 1px solid #3a3a5a;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 8px 30px 8px 14px;
    border-radius: 4px;
    color: #e0e0e0;
}
QMenu::item:selected {
    background-color: #3a4a7a;
}
"""

WELCOME_LABEL = """
font-size: 22px;
font-weight: 600;
color: #ffffff;
margin-bottom: 10px;
"""

DESCRIPTION_LABEL = """
font-size: 14px;
color: #a0a0b0;
line-height: 1.5;
"""

CARD_STYLE = """
QFrame {
    background-color: #2a2a40;
    border: 1px solid #3a3a5a;
    border-radius: 12px;
    padding: 16px;
}
QFrame:hover {
    border-color: #5a7aaa;
    background-color: #2e2e48;
}
QFrame[selected="true"] {
    border-color: #5a8abb;
    background-color: #2a3a50;
}
"""
