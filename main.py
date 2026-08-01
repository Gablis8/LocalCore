import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QFont
from PyQt6.QtWidgets import QApplication, QMessageBox

from app.config import load_config, save_config
from app.ollama_manager import is_ollama_running, start_ollama_background, wait_for_ollama
from ui.main_window import MainWindow
from ui.onboarding_wizard import OnboardingWizard
from ui.styles import DARK_THEME


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_THEME)

    font = QFont("Segoe UI", 10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    config = load_config()

    if config["first_run"] or not config.get("installed"):
        wizard = OnboardingWizard()
        result = {}

        def on_completed(data):
            nonlocal result
            result = data
            config["first_run"] = False
            config["installed"] = True
            config["model_name"] = data["model"]
            config["vision_enabled"] = data["vision_enabled"]
            config["file_reading_enabled"] = data["file_reading_enabled"]
            save_config(config)
            wizard.close()

        wizard.completed.connect(on_completed)
        wizard.show()
        app.exec()
        wizard.close()

        if not result:
            return

    if not is_ollama_running():
        start_ollama_background()
        if not wait_for_ollama():
            mb = QMessageBox()
            mb.setIcon(QMessageBox.Icon.Warning)
            mb.setWindowTitle("Ollama Uyarısı")
            mb.setText("Ollama başlatılamadı. Lütfen Ollama'yı manuel olarak başlatın.")
            mb.exec()

    window = MainWindow(config)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
