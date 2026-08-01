import base64
import os
import threading

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.conversation import load_conversation, new_conversation, save_conversation
from app.file_handler import get_file_summary, read_text_file
from app.ollama_manager import chat_stream, chat_with_image
from ui.components import AutoExpandingTextEdit, FileAttachment, MessageBubble

SYSTEM_PROMPT = "Sen yardımsever, doğal ve akıcı Türkçe konuşan bir AI asistanısın. Kullanıcıya kısa, öz ve net yanıtlar verirsin. Gereksiz tekrardan kaçınırsın. Resim ve dosya içeriğini analiz edebilirsin."


class ChatPanel(QFrame):
    voice_mode_requested = pyqtSignal()
    conversation_saved = pyqtSignal()
    _stream_update = pyqtSignal(str)

    def __init__(self, model_name="", vision_enabled=False, file_reading_enabled=False, parent=None):
        super().__init__(parent)
        self.model_name = model_name
        self.vision_enabled = vision_enabled
        self.file_reading_enabled = file_reading_enabled
        self.conversation = new_conversation()
        self.is_processing = False
        self._current_image = None
        self._current_files = []
        self._last_bubble = None
        self._pending_image = None
        self.setAcceptDrops(True)

        self._stream_update.connect(self._on_stream_update)

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.messages_widget = QWidget()
        self.messages_widget.setStyleSheet("background: transparent;")
        self.messages_layout = QVBoxLayout(self.messages_widget)
        self.messages_layout.setContentsMargins(24, 20, 24, 20)
        self.messages_layout.setSpacing(16)
        self.messages_layout.addStretch()

        self.scroll_area.setWidget(self.messages_widget)
        layout.addWidget(self.scroll_area, 1)

        input_container = QFrame()
        input_container.setStyleSheet("""
            QFrame {
                background-color: #1a1a2e;
                border-top: 1px solid #2a2a44;
            }
        """)
        input_layout = QVBoxLayout(input_container)
        input_layout.setContentsMargins(20, 10, 20, 14)
        input_layout.setSpacing(8)

        self.files_bar = QFrame()
        self.files_bar.setStyleSheet("background: transparent;")
        self.files_bar_layout = QHBoxLayout(self.files_bar)
        self.files_bar_layout.setContentsMargins(0, 0, 0, 0)
        self.files_bar_layout.setSpacing(6)
        self.files_bar_layout.addStretch()
        self.files_bar.hide()
        input_layout.addWidget(self.files_bar)

        row = QHBoxLayout()
        row.setSpacing(8)

        attach_btn = QPushButton("📎")
        attach_btn.setFixedSize(40, 40)
        attach_btn.setToolTip("Dosya ekle")
        attach_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        attach_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid #3a3a5a;
                border-radius: 10px;
                font-size: 20px;
                padding: 0px;
                text-align: center;
            }
            QPushButton:hover { background-color: #2a2a42; border-color: #5a5a7a; }
        """)
        attach_btn.clicked.connect(self._attach_file)
        row.addWidget(attach_btn)

        self.text_input = AutoExpandingTextEdit()
        self.text_input.submitted.connect(self.submit_message)
        self.text_input.setStyleSheet("""
            QTextEdit {
                background-color: #2a2a3e;
                color: #e0e0e0;
                border: 1px solid #3a3a5a;
                border-radius: 12px;
                padding: 10px 16px;
                font-size: 14px;
                selection-background-color: #4a6a9a;
            }
            QTextEdit:focus { border-color: #5a7aaa; }
        """)
        row.addWidget(self.text_input)

        self.send_btn = QPushButton("➤")
        self.send_btn.setFixedSize(40, 40)
        self.send_btn.setToolTip("Gönder")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a7aaa;
                border: none;
                border-radius: 10px;
                font-size: 20px;
                padding: 0px;
                text-align: center;
                color: white;
            }
            QPushButton:hover { background-color: #5a8abb; }
            QPushButton:disabled { background-color: #3a4a5a; color: #8888aa; }
        """)
        self.send_btn.clicked.connect(self.submit_message)
        row.addWidget(self.send_btn)

        self.mic_btn = QPushButton("🎤")
        self.mic_btn.setFixedSize(40, 40)
        self.mic_btn.setToolTip("Sesli sohbet")
        self.mic_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid #3a3a5a;
                border-radius: 10px;
                font-size: 20px;
                padding: 0px;
                text-align: center;
            }
            QPushButton:hover { background-color: #2a2a42; border-color: #5a5a7a; }
        """)
        self.mic_btn.clicked.connect(self.voice_mode_requested.emit)
        row.addWidget(self.mic_btn)

        input_layout.addLayout(row)
        layout.addWidget(input_container)

    def set_model(self, model_name):
        self.model_name = model_name

    def load_conversation(self, cid):
        conv = load_conversation(cid)
        if conv:
            self.conversation = conv
            self._rebuild_messages()

    def _rebuild_messages(self):
        while self.messages_layout.count():
            item = self.messages_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.messages_layout.addStretch()
        self._last_bubble = None

        for msg in self.conversation["messages"]:
            is_user = msg["role"] == "user"
            content = msg.get("content", "")
            bubble = MessageBubble(content, is_user=is_user)
            self.messages_layout.insertWidget(self.messages_layout.count() - 1, bubble)
            if not is_user:
                self._last_bubble = bubble

    def _add_message(self, text, is_user=False):
        bubble = MessageBubble(text, is_user=is_user)
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, bubble)
        if not is_user:
            self._last_bubble = bubble
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        QTimer.singleShot(50, lambda: self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        ))

    def _on_stream_update(self, text):
        if self._last_bubble:
            self._last_bubble.set_text(text)
            self._scroll_to_bottom()

    def submit_message(self):
        if self.is_processing:
            return

        text = self.text_input.toPlainText().strip()
        if not text and not self._current_image and not self._current_files:
            return

        self.text_input.clear()
        self.is_processing = True
        self.send_btn.setEnabled(False)

        content = text

        file_context = ""
        for fp in self._current_files:
            ftype, fdata = get_file_summary(fp)
            if ftype == "text":
                file_context += f"\n\n[Dosya: {os.path.basename(fp)}]\n{fdata[:2000]}"

        if file_context:
            content += file_context

        self._pending_image = self._current_image

        if self._current_image:
            self._add_message(f"{text} [Görsel eklendi]", is_user=True)
            self.conversation["messages"].append({"role": "user", "content": text or "Bu görseli analiz et."})
        else:
            self._add_message(content, is_user=True)
            self.conversation["messages"].append({"role": "user", "content": content})

        self._current_image = None
        self._current_files = []
        self.files_bar.hide()

        self._add_message("...", is_user=False)
        self.conversation["messages"].append({"role": "assistant", "content": ""})

        threading.Thread(target=self._get_response, daemon=True).start()

    def _get_response(self):
        try:
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            for m in self.conversation["messages"]:
                if m["role"] == "assistant" and not m["content"]:
                    continue
                messages.append({"role": m["role"], "content": m["content"]})

            full_response = ""
            image_data = None
            if self._pending_image:
                with open(self._pending_image, "rb") as img_f:
                    image_data = base64.b64encode(img_f.read()).decode("utf-8")
                self._pending_image = None

            if image_data and self.vision_enabled:
                stream = chat_with_image(self.model_name, messages, image_data)
            else:
                stream = chat_stream(self.model_name, messages)

            for chunk in stream:
                full_response += chunk
                self.conversation["messages"][-1]["content"] = full_response
                self._stream_update.emit(full_response)

            save_conversation(self.conversation)
            self.conversation_saved.emit()

        except Exception as e:
            error_text = f"Bir hata oluştu: {e}"
            self.conversation["messages"][-1]["content"] = error_text
            self._stream_update.emit(error_text)
        finally:
            self.is_processing = False
            self.send_btn.setEnabled(True)

    def _attach_file(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Dosya Seç", "",
            "Desteklenen Dosyalar (*.txt *.pdf *.docx *.pptx *.png *.jpg *.jpeg *.gif *.bmp *.webp);;Tüm Dosyalar (*)"
        )
        for fp in files:
            self._add_file(fp)

    def _add_file(self, fp):
        ext = os.path.splitext(fp)[1].lower()
        img_exts = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}

        if ext in img_exts:
            self._current_image = fp
        else:
            self._current_files.append(fp)

        att = FileAttachment(fp)
        att.removed.connect(self._remove_file)
        self.files_bar_layout.insertWidget(self.files_bar_layout.count() - 1, att)
        self.files_bar.show()

    def _remove_file(self, attachment):
        attachment.deleteLater()
        if attachment.filepath in self._current_files:
            self._current_files.remove(attachment.filepath)
        if attachment.filepath == self._current_image:
            self._current_image = None
        if not self._current_files and not self._current_image:
            self.files_bar.hide()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self._add_file(url.toLocalFile())
        event.acceptProposedAction()

    def start_new_conversation(self):
        self.conversation = new_conversation()
        self._rebuild_messages()
