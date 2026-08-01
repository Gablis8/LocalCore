from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.config import MODEL_OPTIONS
from app.ollama_manager import ensure_ollama, pull_model


class InstallWorker(QThread):
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    step = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, model_name, vision_enabled, file_enabled):
        super().__init__()
        self.model_name = model_name
        self.vision_enabled = vision_enabled
        self.file_enabled = file_enabled

    def run(self):
        self.step.emit("ollama")
        self.status.emit("Ollama kontrol ediliyor...")
        self.progress.emit(0)

        if not ensure_ollama(self.progress.emit, self.status.emit):
            self.finished_signal.emit(False, "Ollama kurulumu başarısız oldu.")
            return

        self.step.emit("model")
        self.status.emit("Model indiriliyor...")
        self.progress.emit(0)

        try:
            if not pull_model(self.model_name, self.progress.emit, self.status.emit):
                self.finished_signal.emit(False, f"Model indirilemedi: {self.model_name}")
                return
        except Exception as e:
            self.finished_signal.emit(False, f"Model hatası: {e}")
            return

        if self.vision_enabled:
            self.step.emit("vision")
            self.status.emit("Görsel model indiriliyor...")
            self.progress.emit(0)
            try:
                pull_model("llava:7b", self.progress.emit, self.status.emit)
            except Exception as e:
                self.status.emit(f"Görsel model uyarı: {e}")

        self.step.emit("done")
        self.progress.emit(100)
        self.status.emit("Kurulum tamamlandı!")
        self.finished_signal.emit(True, "")


class OnboardingWizard(QWidget):
    completed = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.install_worker = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("YerelAI - Kurulum")
        self.setMinimumSize(700, 600)
        self.setStyleSheet("""
            QWidget { background-color: #1a1a2e; color: #e0e0e0; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(20)

        title = QLabel("YerelAI - Kurulum Sihirbazı")
        title.setStyleSheet("font-size: 26px; font-weight: 700; color: #ffffff;")
        layout.addWidget(title)

        desc = QLabel(
            "YerelAI, tamamen bilgisayarınızda çalışan bir yapay zeka asistanıdır. "
            "Kullanmaya başlamak için gerekli bileşenleri kuralım."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("font-size: 14px; color: #a0a0b0;")
        layout.addWidget(desc)

        layout.addSpacing(10)

        model_label = QLabel("Donanım seviyenize uygun modeli seçin:")
        model_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #ffffff;")
        layout.addWidget(model_label)

        self.model_group = QButtonGroup(self)
        model_layout = QVBoxLayout()
        model_layout.setSpacing(10)

        self.model_buttons = {}
        for key, opt in MODEL_OPTIONS.items():
            card = QFrame()
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setStyleSheet("""
                QFrame {
                    background-color: #2a2a40;
                    border: 1px solid #3a3a5a;
                    border-radius: 12px;
                    padding: 14px 18px;
                }
                QFrame:hover { border-color: #5a7aaa; background-color: #2e2e48; }
            """)
            card_layout = QVBoxLayout(card)
            card_layout.setSpacing(4)

            rb = QRadioButton(opt["label"])
            rb.setStyleSheet("font-size: 14px; font-weight: 600; color: #ffffff; spacing: 8px;")
            self.model_group.addButton(rb)
            self.model_buttons[key] = rb
            card_layout.addWidget(rb)

            desc_label = QLabel(opt["description"])
            desc_label.setStyleSheet("font-size: 12px; color: #8888aa; margin-left: 28px;")
            card_layout.addWidget(desc_label)

            model_layout.addWidget(card)

        layout.addLayout(model_layout)

        self.model_buttons["medium"].setChecked(True)

        layout.addSpacing(10)

        opt_label = QLabel("Opsiyonel modüller (isteğe bağlı):")
        opt_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #ffffff;")
        layout.addWidget(opt_label)

        self.vision_check = QCheckBox("Görsel analiz modülü (LLaVA 7B, ~4 GB)")
        self.file_check = QCheckBox("Dosya okuma modülü (PDF/DOCX/TXT) — ek model gerekmez")
        self.vision_check.setStyleSheet("font-size: 13px; color: #c0c0d0; spacing: 8px;")
        self.file_check.setStyleSheet("font-size: 13px; color: #c0c0d0; spacing: 8px;")

        layout.addWidget(self.vision_check)
        layout.addWidget(self.file_check)

        layout.addStretch()

        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("font-size: 13px; color: #aaaacc;")
        self.status_label.hide()
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)

        self.step_label = QLabel("")
        self.step_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.step_label.setStyleSheet("font-size: 12px; color: #8888aa;")
        self.step_label.hide()
        layout.addWidget(self.step_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.install_btn = QPushButton("Kur")
        self.install_btn.setFixedSize(160, 44)
        self.install_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a7aaa;
                color: white;
                border: none;
                border-radius: 10px;
                font-size: 16px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #5a8abb; }
            QPushButton:disabled { background-color: #3a4a5a; color: #8888aa; }
        """)
        self.install_btn.clicked.connect(self._start_install)
        btn_layout.addWidget(self.install_btn)
        layout.addLayout(btn_layout)

    def _get_selected_model(self):
        for key, rb in self.model_buttons.items():
            if rb.isChecked():
                return MODEL_OPTIONS[key]["default"]
        return MODEL_OPTIONS["medium"]["default"]

    def _start_install(self):
        self.install_btn.setEnabled(False)
        self.install_btn.setText("Kuruluyor...")
        for rb in self.model_buttons.values():
            rb.setEnabled(False)
        self.vision_check.setEnabled(False)
        self.file_check.setEnabled(False)

        self.progress_bar.show()
        self.progress_bar.setValue(0)
        self.status_label.show()
        self.step_label.show()

        model = self._get_selected_model()
        vision = self.vision_check.isChecked()
        file_reading = self.file_check.isChecked()

        self.install_worker = InstallWorker(model, vision, file_reading)
        self.install_worker.progress.connect(self.progress_bar.setValue)
        self.install_worker.status.connect(self.status_label.setText)
        self.install_worker.step.connect(self._on_step)
        self.install_worker.finished_signal.connect(self._on_install_finished)
        self.install_worker.start()

    def _on_step(self, step):
        labels = {
            "ollama": "Ollama kurulumu",
            "model": "Dil modeli indirme",
            "vision": "Görsel model indirme",
            "done": "Tamamlandı",
        }
        self.step_label.setText(labels.get(step, step))

    def _on_install_finished(self, success, error_msg):
        self.install_btn.setEnabled(True)
        if success:
            self.install_btn.setText("Tamamlandı, başlatılıyor...")
            QTimer.singleShot(1000, self._emit_completed)
        else:
            self.install_btn.setText("Kur")
            self.install_btn.setEnabled(True)
            self.status_label.setText(f"Hata: {error_msg}")
            self.status_label.setStyleSheet("font-size: 13px; color: #ff6b6b;")
            for rb in self.model_buttons.values():
                rb.setEnabled(True)
            self.vision_check.setEnabled(True)
            self.file_check.setEnabled(True)

    def _emit_completed(self):
        data = {
            "model": self._get_selected_model(),
            "vision_enabled": self.vision_check.isChecked(),
            "file_reading_enabled": self.file_check.isChecked(),
        }
        self.completed.emit(data)
