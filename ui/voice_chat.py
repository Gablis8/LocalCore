import math
import threading
import time

import numpy as np
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QRadialGradient
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.conversation import save_conversation
from app.ollama_manager import chat_stream
from app.stt import MicrophoneStream, SpeechRecognizer
from app.tts import TTSEngine

SYSTEM_PROMPT_VOICE = "Sen yardımsever, doğal ve akıcı Türkçe konuşan bir AI asistanısın. Kullanıcıya kısa, öz ve net yanıtlar verirsin. Sesli sohbet modundasın, bu yüzden yanıtların konuşmaya uygun uzunlukta ve doğal olsun."


class AnimatedSphere(QWidget):
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(200, 200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._angle = 0
        self._colors = [
            QColor(74, 122, 170),
            QColor(100, 80, 180),
            QColor(60, 160, 200),
            QColor(140, 80, 160),
        ]
        self._listening = False
        self._speaking = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(50)

    def set_listening(self, active):
        self._listening = active
        if active:
            self._colors = [
                QColor(60, 200, 100),
                QColor(40, 180, 140),
                QColor(80, 220, 80),
                QColor(100, 200, 120),
            ]
        else:
            self._colors = [
                QColor(74, 122, 170),
                QColor(100, 80, 180),
                QColor(60, 160, 200),
                QColor(140, 80, 160),
            ]

    def set_speaking(self, active):
        self._speaking = active
        if active:
            self._colors = [
                QColor(220, 100, 60),
                QColor(200, 60, 100),
                QColor(240, 140, 40),
                QColor(200, 80, 80),
            ]
        elif not self._listening:
            self._colors = [
                QColor(74, 122, 170),
                QColor(100, 80, 180),
                QColor(60, 160, 200),
                QColor(140, 80, 160),
            ]

    def _animate(self):
        self._angle = (self._angle + 2) % 360
        self.update()

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        cx = w // 2
        cy = h // 2
        r = min(w, h) // 2 - 20

        if r < 10:
            r = 10

        painter.setPen(Qt.PenStyle.NoPen)

        for i in range(8):
            theta = math.radians(self._angle + i * 45)
            wave = math.sin(math.radians(self._angle * 2 + i * 60)) * 0.3 + 0.7
            cr = int(r * (0.5 + 0.5 * wave))
            ox = cx + int(math.cos(theta) * r * 0.2)
            oy = cy + int(math.sin(theta) * r * 0.2)

            ci = i % len(self._colors)
            c = self._colors[ci]
            alpha = int(80 + 60 * wave)
            c.setAlpha(alpha)
            gradient = QRadialGradient(ox, oy, cr)
            gradient.setColorAt(0.0, c.lighter(130))
            gradient.setColorAt(0.5, c)
            c_dark = QColor(c)
            c_dark.setAlpha(alpha - 40)
            gradient.setColorAt(1.0, c_dark)

            painter.setBrush(gradient)
            painter.drawEllipse(ox - cr, oy - cr, cr * 2, cr * 2)

        glow = QRadialGradient(cx, cy, r * 0.8)
        if self._listening:
            glow.setColorAt(0.0, QColor(60, 200, 100, 60))
        elif self._speaking:
            glow.setColorAt(0.0, QColor(220, 100, 60, 60))
        else:
            glow.setColorAt(0.0, QColor(74, 122, 170, 40))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(glow)
        painter.drawEllipse(cx - r, cy - r, r * 2, r * 2)

        status_text = "Dinliyor..." if self._listening else ("Konuşuyor..." if self._speaking else "Hazır")
        painter.setPen(QColor(200, 200, 220))
        font = QFont("Segoe UI", 14, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, status_text)


class VoiceChatWidget(QWidget):
    closed = pyqtSignal()
    _ui_update = pyqtSignal(str, str)  # type, value

    def __init__(self, model_name, conversation, parent=None, embedded=False):
        super().__init__(parent)
        self.model_name = model_name
        self.conversation = conversation
        self._running = False
        self._mic_active = True
        self._stt = None
        self._tts = TTSEngine()
        self._mic_stream = None
        self._listen_thread = None
        self._messages = [{"role": "system", "content": SYSTEM_PROMPT_VOICE}]
        for m in conversation["messages"]:
            if m["content"]:
                self._messages.append({"role": m["role"], "content": m["content"]})

        self._ui_update.connect(self._on_ui_update)

        if not embedded:
            self.setWindowTitle("Sesli Sohbet - YerelAI")
            self.setMinimumSize(500, 600)
        self.setStyleSheet("VoiceChatWidget { background-color: #0e0e1e; }")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)

        layout.addStretch()

        self.sphere = AnimatedSphere()
        self.sphere.setFixedSize(280, 280)
        self.sphere.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sphere.clicked.connect(self._on_sphere_clicked)
        layout.addWidget(self.sphere, alignment=Qt.AlignmentFlag.AlignCenter)

        self.status_label = QLabel("Hazır — Mikrofon düğmesine basarak konuşun")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 14px; color: #a0a0b0; background: transparent;")
        layout.addWidget(self.status_label)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(20)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.mic_toggle_btn = QPushButton("🎤 Mikrofonu Kapat")
        self.mic_toggle_btn.setFixedSize(200, 50)
        self.mic_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_toggle_btn.setStyleSheet("""
            QPushButton {
                background-color: #3a5a3a;
                color: white;
                border: none;
                border-radius: 12px;
                font-size: 15px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #4a7a4a; }
        """)
        self.mic_toggle_btn.clicked.connect(self._toggle_mic)
        btn_layout.addWidget(self.mic_toggle_btn)

        self.hangup_btn = QPushButton("✕ Aramayı Sonlandır")
        self.hangup_btn.setFixedSize(180, 48)
        self.hangup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hangup_btn.setStyleSheet("""
            QPushButton {
                background-color: #5a2a2a;
                color: white;
                border: none;
                border-radius: 12px;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #7a3a3a; }
        """)
        self.hangup_btn.clicked.connect(self._hangup)
        btn_layout.addWidget(self.hangup_btn)

        layout.addLayout(btn_layout)
        layout.addSpacing(30)

    def _on_ui_update(self, utype, value):
        if utype == "status":
            self.status_label.setText(value)
        elif utype == "listening":
            self.sphere.set_listening(value == "true")
        elif utype == "speaking":
            self.sphere.set_speaking(value == "true")

    def _ui_status(self, text):
        self._ui_update.emit("status", text)

    def _ui_listening(self, active):
        self._ui_update.emit("listening", "true" if active else "false")

    def _ui_speaking(self, active):
        self._ui_update.emit("speaking", "true" if active else "false")

    def _on_sphere_clicked(self):
        self._tts.stop()
        if not self._mic_active:
            return
        self._ui_speaking(False)
        self._ui_listening(True)
        self._ui_status("Dinliyor... (konuşma kesildi)")

    def start(self):
        self._running = True
        try:
            self._stt = SpeechRecognizer(model_size="base", device="cpu", compute_type="int8")
        except Exception as e:
            self._ui_status(f"STT yüklenemedi: {e}")
            return

        if not self._tts.is_ready():
            self._ui_status("Ses motoru hazırlanıyor...")
            ok = self._tts.setup_voice(status_cb=lambda s: None)
            if not ok:
                self._ui_status("TTS kurulamadı, sadece metin modu.")
            else:
                self._ui_status("Hazır — konuşmaya başlayabilirsiniz.")

        self._start_listening()

    def _start_listening(self):
        if not self._mic_active or not self._running:
            return
        try:
            self._mic_stream = MicrophoneStream()
            self._mic_stream.start()
            self._ui_listening(True)
            self._ui_status("Dinliyor...")
            self._listen_thread = threading.Thread(target=self._listen_loop, daemon=True)
            self._listen_thread.start()
        except Exception as e:
            self._ui_status(f"Mikrofon hatası: {e}")

    def _listen_loop(self):
        voiced_frames = []
        triggered = False
        silent_frames = 0
        # compute max silent frames based on chunk duration
        chunk_dur = getattr(self._mic_stream, 'chunk_duration', 0.2)
        max_silent_frames = int(0.8 / chunk_dur) if chunk_dur > 0 else 4  # about 0.8 sec silence
        while self._running and self._mic_active:
            if not self._mic_stream:
                time.sleep(0.01)
                continue
            audio_chunk = self._mic_stream.get_audio_and_clear()
            if len(audio_chunk) == 0:
                time.sleep(0.01)
                continue
            energy = np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2))
            if energy > 300:  # voice detected
                if not triggered:
                    triggered = True
                    voiced_frames = []
                voiced_frames.append(audio_chunk)
                silent_frames = 0
                self._ui_listening(True)
                self._ui_status("Dinliyor...")
            else:
                if triggered:
                    silent_frames += 1
                    voiced_frames.append(audio_chunk)  # include some silence for tail
                    if silent_frames > max_silent_frames:
                        # end of utterance
                        triggered = False
                        self._ui_listening(False)
                        self._ui_speaking(True)
                        self._ui_status("Anlaşılıyor...")
                        audio_data = np.concatenate(voiced_frames, axis=0)
                        try:
                            text = self._stt.transcribe_numpy(audio_data, language="tr")
                            if text.strip():
                                self._ui_status(f"Siz: {text[:80]}...")
                                self._process_voice_input(text)
                        except Exception as e:
                            self._ui_status(f"Ses tanıma hatası: {e}")
                        finally:
                            self._ui_speaking(False)
                            if self._mic_active and self._running:
                                self._ui_listening(True)
                                self._ui_status("Dinliyor...")
                        # reset
                        voiced_frames = []
            time.sleep(0.01)

    def _process_voice_input(self, text):
        self._messages.append({"role": "user", "content": text})
        self.conversation["messages"].append({"role": "user", "content": text})

        full_response = ""
        self._ui_status("Yanıt oluşturuluyor...")
        try:
            for chunk in chat_stream(self.model_name, self._messages):
                full_response += chunk
                self._ui_status(f"Yanıt: {full_response[:80]}...")

            self._messages.append({"role": "assistant", "content": full_response})
            self.conversation["messages"].append({"role": "assistant", "content": full_response})

            save_conversation(self.conversation)

            if full_response.strip():
                self._ui_listening(False)
                self._ui_speaking(True)
                self._ui_status("Konuşuyor...")
                success = self._tts.speak(full_response)
                if not success:
                    self._ui_status("TTS başlatılamadı")
                else:
                    while self._tts.is_playing() and self._running:
                        time.sleep(0.1)

        except Exception as e:
            self._ui_status(f"Hata: {e}")
        finally:
            self._ui_speaking(False)
            if self._mic_active and self._running:
                self._ui_listening(True)

    def _toggle_mic(self):
        self._mic_active = not self._mic_active
        if self._mic_active:
            self.mic_toggle_btn.setText("🎤 Mikrofonu Kapat")
            self.mic_toggle_btn.setStyleSheet("""
                QPushButton {
                    background-color: #3a5a3a; color: white; border: none;
                    border-radius: 12px; font-size: 15px; font-weight: 600;
                }
                QPushButton:hover { background-color: #4a7a4a; }
            """)
            self._ui_status("Dinliyor...")
            self._start_listening()
        else:
            self.mic_toggle_btn.setText("🎤 Mikrofonu Aç")
            self.mic_toggle_btn.setStyleSheet("""
                QPushButton {
                    background-color: #5a3a3a; color: white; border: none;
                    border-radius: 12px; font-size: 15px; font-weight: 600;
                }
                QPushButton:hover { background-color: #7a4a4a; }
            """)
            if self._mic_stream:
                self._mic_stream.stop()
                self._mic_stream = None
            self._ui_listening(False)
            self._tts.stop()
            self._ui_status("Mikrofon kapalı")

    def _hangup(self):
        self._running = False
        self._tts.stop()
        if self._mic_stream:
            self._mic_stream.stop()
            self._mic_stream = None
        self.closed.emit()
        self.close()
