import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np
import requests
import sounddevice as sd
import soundfile as sf

PIPER_URL = "https://github.com/rhasspy/piper/releases/latest/download/piper_windows_amd64.zip"
PIPER_DIR = Path(tempfile.gettempdir()) / "piper-tts"
PIPER_EXE = PIPER_DIR / "piper.exe"
PIPER_VOICE_DIR = PIPER_DIR / "voices"


class TTSEngine:
    def __init__(self):
        self._piper_ready = False
        self._voice_model = None
        self._playing = False
        self._stop_event = threading.Event()

    def ensure_piper(self, status_cb=None):
        if PIPER_EXE.exists():
            self._piper_ready = True
            return True
        if status_cb:
            status_cb("Piper TTS indiriliyor...")
        PIPER_DIR.mkdir(parents=True, exist_ok=True)
        zip_path = PIPER_DIR / "piper.zip"
        try:
            r = requests.get(PIPER_URL, stream=True, timeout=60)
            r.raise_for_status()
            with open(zip_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            import zipfile, shutil
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(str(PIPER_DIR))
            zip_path.unlink()
            if not PIPER_EXE.exists():
                for child in list(PIPER_DIR.iterdir()):
                    if child.is_dir():
                        candidate = child / "piper.exe"
                        if candidate.exists():
                            for f in child.iterdir():
                                f.rename(PIPER_DIR / f.name)
                            shutil.rmtree(str(child))
                            break
            self._piper_ready = PIPER_EXE.exists()
            return self._piper_ready
        except Exception as e:
            if status_cb:
                status_cb(f"Piper indirme hatası: {e}")
            return False

    def _download_voice(self, voice_name="tr_TR-dfki-medium", status_cb=None):
        voice_path = PIPER_VOICE_DIR / f"{voice_name}.onnx"
        if voice_path.exists():
            self._voice_model = voice_path
            return True
        PIPER_VOICE_DIR.mkdir(parents=True, exist_ok=True)
        parts = voice_name.split("-")
        lang_reg = parts[0]
        quality = parts[-1]
        voice = "-".join(parts[1:-1])
        lang = lang_reg.split("_")[0].lower()
        base_url = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/{lang}/{lang_reg}/{voice}/{quality}/{voice_name}"
        if status_cb:
            status_cb("Türkçe ses modeli indiriliyor...")
        try:
            r = requests.get(f"{base_url}.onnx", stream=True, timeout=120)
            r.raise_for_status()
            with open(voice_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            r2 = requests.get(f"{base_url}.onnx.json", timeout=30)
            if r2.ok:
                with open(PIPER_VOICE_DIR / f"{voice_name}.onnx.json", "wb") as f:
                    f.write(r2.content)
            self._voice_model = voice_path
            return True
        except Exception as e:
            if status_cb:
                status_cb(f"Ses modeli indirme hatası: {e}")
            return False

    def setup_voice(self, voice_name="tr_TR-dfki-medium", status_cb=None):
        if not self._piper_ready:
            if not self.ensure_piper(status_cb):
                return False
        return self._download_voice(voice_name, status_cb)

    @staticmethod
    def _clean_text(text):
        text = re.sub(r'\*\*\*(.*?)\*\*\*', r'\1', text)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'\*(.*?)\*', r'\1', text)
        text = re.sub(r'_(.*?)_', r'\1', text)
        text = re.sub(r'~~(.*?)~~', r'\1', text)
        text = re.sub(r'`(.*?)`', r'\1', text)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^[-*]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\d+\.\s+', '', text, flags=re.MULTILINE)
        emoji_pattern = re.compile(
            "[\U0001F600-\U0001F64F"
            "\U0001F300-\U0001F5FF"
            "\U0001F680-\U0001F6FF"
            "\U0001F1E0-\U0001F1FF"
            "\U00002600-\U000026FF"
            "\U00002700-\U000027BF"
            "\U0001F900-\U0001F9FF"
            "\U0001FA00-\U0001FA6F"
            "\U0001FA70-\U0001FAFF"
            "\U0000200D"
            "\U0000FE00-\U0000FE0F"
            "\U00002300-\U000023FF"
            "\U00002B50"
            "\U00002934-\U00002935"
            "\U000025AA-\U000025AB"
            "\U000025B6"
            "\U000025C0"
            "\U000025FB-\U000025FE"
            "]+", flags=re.UNICODE)
        text = emoji_pattern.sub('', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def speak(self, text, voice_name="tr_TR-dfki-medium", rate=0.9):
        if not self._piper_ready or not self._voice_model:
            return False
        self._stop_event.clear()
        self._playing = True

        clean_text = self._clean_text(text)

        def _play():
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    wav_path = tmp.name
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                proc = subprocess.Popen(
                    [
                        str(PIPER_EXE),
                        "--model", str(self._voice_model),
                        "--output_raw",
                        "--length-scale", str(1.0 / rate),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    startupinfo=startupinfo,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                stdout, _ = proc.communicate(input=clean_text.encode("utf-8"), timeout=30)
                if stdout:
                    audio_data = np.frombuffer(stdout, dtype=np.int16)
                    sd.play(audio_data, 22050)
                    sd.wait()
            except Exception as e:
                print(f"[TTS] speak hatası: {e}")
            finally:
                self._playing = False
                try:
                    os.unlink(wav_path)
                except Exception:
                    pass

        thread = threading.Thread(target=_play, daemon=True)
        thread.start()
        return True

    def stop(self):
        self._stop_event.set()
        sd.stop()
        self._playing = False

    def is_playing(self):
        return self._playing

    def is_ready(self):
        return self._piper_ready and self._voice_model is not None
