from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QFontMetrics, QTextOption
from PyQt6.QtWidgets import QTextEdit, QWidget, QVBoxLayout, QLabel, QHBoxLayout, QPushButton, QFrame, QSizePolicy


class AutoExpandingTextEdit(QTextEdit):
    submitted = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMaximumHeight(200)
        self.setMinimumHeight(44)
        self.document().contentsChanged.connect(self._adjust_height)
        self.setPlaceholderText("Mesajınızı yazın...")
        self.setAcceptDrops(False)
        self.setTabChangesFocus(True)

    def _adjust_height(self):
        doc_height = int(self.document().size().height()) + self.document().documentMargin() * 2 + 4
        max_h = self.maximumHeight()
        new_h = max(self.minimumHeight(), min(doc_height, max_h))
        self.setFixedHeight(new_h)
        if doc_height > max_h:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        else:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Return and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class MessageBubble(QFrame):
    def __init__(self, text, is_user=False, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(4)

        role_label = QLabel("Siz" if is_user else "YerelAI")
        role_label.setStyleSheet(f"""
            font-size: 12px;
            font-weight: 700;
            color: {'#6a8abb' if not is_user else '#aabbcc'};
            background: transparent;
        """)
        if is_user:
            role_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(role_label)

        self.text_label = QLabel(text)
        self.text_label.setWordWrap(True)
        self.text_label.setTextFormat(Qt.TextFormat.PlainText)
        self.text_label.setStyleSheet(f"""
            font-size: 14px;
            color: #e0e0e0;
            line-height: 1.5;
            background: transparent;
            padding: 4px 0;
        """)
        self.text_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        if is_user:
            self.text_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.text_label)

        if is_user:
            self.setStyleSheet("""
                MessageBubble {
                    background: transparent;
                    border: none;
                }
            """)
        else:
            self.setStyleSheet("""
                MessageBubble {
                    background-color: #2a2a40;
                    border: 1px solid #3a3a5a;
                    border-radius: 12px;
                }
            """)

    def set_text(self, text):
        self.text_label.setText(text)


class FileAttachment(QFrame):
    removed = pyqtSignal(object)

    def __init__(self, filepath, parent=None):
        super().__init__(parent)
        self.filepath = filepath
        self.setStyleSheet("""
            FileAttachment {
                background-color: #2a2a44;
                border: 1px solid #3a3a5a;
                border-radius: 8px;
                padding: 6px 10px;
            }
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        name = QLabel(filepath.split("/")[-1].split("\\")[-1])
        name.setStyleSheet("font-size: 12px; color: #aabbcc; background: transparent;")
        layout.addWidget(name)

        remove_btn = QPushButton("✕")
        remove_btn.setFixedSize(20, 20)
        remove_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #ff6b6b;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover { color: #ff4444; }
        """)
        remove_btn.clicked.connect(lambda: self.removed.emit(self))
        layout.addWidget(remove_btn)
