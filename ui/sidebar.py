from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.conversation import (
    list_conversations,
    new_conversation,
    rename_conversation,
    delete_conversation,
)


class Sidebar(QFrame):
    conversation_selected = pyqtSignal(str)
    new_chat_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.conversations = []
        self.setFixedWidth(260)
        self.setStyleSheet("""
            Sidebar {
                background-color: #16162a;
                border-right: 1px solid #2a2a44;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(8)

        header = QLabel("Sohbet Geçmişi")
        header.setStyleSheet("font-size: 15px; font-weight: 700; color: #ffffff; padding: 4px 0;")
        layout.addWidget(header)

        new_btn = QPushButton("+ Yeni Sohbet")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.setStyleSheet("""
            QPushButton {
                background-color: #3a4a6a;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #4a5a7a; }
        """)
        new_btn.clicked.connect(self.new_chat_requested.emit)
        layout.addWidget(new_btn)

        self.list_widget = QListWidget()
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                padding: 10px 12px;
                border-radius: 8px;
                color: #c0c0d0;
                border-bottom: 1px solid #222238;
                font-size: 13px;
            }
            QListWidget::item:hover {
                background-color: #22223a;
            }
            QListWidget::item:selected {
                background-color: #2a3a5a;
                color: #ffffff;
            }
        """)
        layout.addWidget(self.list_widget)

        self.refresh()

    def refresh(self):
        self.list_widget.clear()
        self.conversations = list_conversations()
        for conv in self.conversations:
            item = QListWidgetItem(conv["title"])
            item.setData(Qt.ItemDataRole.UserRole, conv["id"])
            self.list_widget.addItem(item)

    def _on_item_clicked(self, item):
        cid = item.data(Qt.ItemDataRole.UserRole)
        self.conversation_selected.emit(cid)

    def _show_context_menu(self, pos):
        item = self.list_widget.itemAt(pos)
        if not item:
            return
        cid = item.data(Qt.ItemDataRole.UserRole)

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #22223a;
                border: 1px solid #3a3a5a;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 8px 20px;
                border-radius: 4px;
                color: #e0e0e0;
                font-size: 13px;
            }
            QMenu::item:selected { background-color: #3a4a7a; }
        """)

        rename_action = menu.addAction("Yeniden Adlandır")
        delete_action = menu.addAction("Sil")

        action = menu.exec(self.list_widget.mapToGlobal(pos))
        if action == rename_action:
            self._rename_conversation(cid, item)
        elif action == delete_action:
            self._delete_conversation(cid)

    def _rename_conversation(self, cid, item):
        new_name, ok = QInputDialog.getText(self, "Yeniden Adlandır", "Yeni ad:", text=item.text())
        if ok and new_name.strip():
            conv = rename_conversation(cid, new_name.strip())
            if conv:
                item.setText(conv["title"])

    def _delete_conversation(self, cid):
        delete_conversation(cid)
        self.refresh()
