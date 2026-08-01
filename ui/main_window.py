from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QWidget,
)

from app.conversation import new_conversation, save_conversation
from ui.chat_panel import ChatPanel
from ui.sidebar import Sidebar
from ui.voice_chat import VoiceChatWidget


class MainWindow(QMainWindow):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.voice_chat = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("YerelAI - AI Asistan")
        self.setMinimumSize(900, 600)
        self.resize(1200, 800)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        self.splitter = splitter

        self.sidebar = Sidebar()
        self.sidebar.conversation_selected.connect(self._on_conversation_selected)
        self.sidebar.new_chat_requested.connect(self._on_new_chat)
        splitter.addWidget(self.sidebar)

        self.chat_panel = ChatPanel(
            model_name=self.config.get("model_name", ""),
            vision_enabled=self.config.get("vision_enabled", False),
            file_reading_enabled=self.config.get("file_reading_enabled", False),
        )
        self.chat_panel.voice_mode_requested.connect(self._open_voice_chat)
        self.chat_panel.conversation_saved.connect(self.sidebar.refresh)
        splitter.addWidget(self.chat_panel)

        splitter.setSizes([260, 940])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter)

        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("""
            QStatusBar {
                background-color: #16162a;
                border-top: 1px solid #2a2a44;
                color: #8888aa;
                font-size: 12px;
            }
        """)
        self.status_bar.showMessage(f"Model: {self.config.get('model_name', 'Yüklenmedi')}")
        self.setStatusBar(self.status_bar)

    def _on_conversation_selected(self, cid):
        self.chat_panel.load_conversation(cid)

    def _on_new_chat(self):
        self.chat_panel.start_new_conversation()

    def _open_voice_chat(self):
        if self.voice_chat and self.voice_chat.isVisible():
            # already visible, bring to front (though it's embedded)
            self.voice_chat.raise_()
            self.voice_chat.activateWindow()
            return

        self.voice_chat = VoiceChatWidget(
            model_name=self.config.get("model_name", ""),
            conversation=self.chat_panel.conversation,
            parent=self,
            embedded=True,
        )
        self.voice_chat.closed.connect(self._on_voice_chat_closed)
        # replace chat panel with voice chat in splitter
        self.splitter.widget(1).hide()  # hide chat panel
        self.splitter.replaceWidget(1, self.voice_chat)
        self.voice_chat.show()
        self.voice_chat.start()

    def _on_voice_chat_closed(self):
        self.chat_panel._rebuild_messages()
        if self.voice_chat:
            self.splitter.replaceWidget(1, self.chat_panel)
            self.chat_panel.show()
            self.voice_chat.deleteLater()
        self.voice_chat = None

    def closeEvent(self, event):
        if self.chat_panel.conversation["messages"]:
            save_conversation(self.chat_panel.conversation)
        if self.voice_chat:
            self.voice_chat._hangup()
        event.accept()
