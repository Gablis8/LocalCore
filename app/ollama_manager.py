import json
import os
import platform
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

import requests

OLLAMA_URL = "https://ollama.com/download/OllamaSetup.exe"
OLLAMA_API_BASE = "http://localhost:11434"


def _find_ollama():
    paths = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Ollama" / "ollama.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Ollama" / "ollama.exe",
    ]
    for p in paths:
        if p.exists():
            return str(p)
    which = shutil.which("ollama")
    if which:
        return which
    return None


def is_ollama_installed():
    return _find_ollama() is not None


def is_ollama_running():
    try:
        r = requests.get(f"{OLLAMA_API_BASE}/api/tags", timeout=3)
        return r.status_code == 200
    except Exception:
        return False


def wait_for_ollama(timeout=60):
    start = time.time()
    while time.time() - start < timeout:
        if is_ollama_running():
            return True
        time.sleep(1)
    return False


def download_progress_reporter(report_cb):
    class Reporter:
        def __init__(self, report_cb):
            self.report_cb = report_cb
            self.last_pct = -1

        def __call__(self, count, block_size, total_size):
            if total_size > 0:
                pct = int(count * block_size * 100 / total_size)
                if pct != self.last_pct:
                    self.last_pct = pct
                    self.report_cb(pct)

    return Reporter(report_cb)


def download_ollama(progress_cb, status_cb):
    status_cb("Ollama indiriliyor...")
    tmp = Path(tempfile.gettempdir()) / "OllamaSetup.exe"
    reporter = download_progress_reporter(progress_cb)
    urlretrieve(OLLAMA_URL, str(tmp), reporter)
    return str(tmp)


def install_ollama_silent(exe_path, status_cb):
    status_cb("Ollama kuruluyor...")
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    proc = subprocess.Popen(
        [exe_path, "/S"],
        startupinfo=startupinfo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    proc.wait()
    time.sleep(3)
    return proc.returncode == 0


def ensure_ollama(progress_cb, status_cb):
    if is_ollama_installed():
        status_cb("Ollama zaten kurulu.")
        progress_cb(100)
        if not is_ollama_running():
            status_cb("Ollama başlatılıyor...")
            start_ollama_background()
            wait_for_ollama()
        return True

    exe = download_ollama(progress_cb, status_cb)
    if install_ollama_silent(exe, status_cb):
        status_cb("Ollama başlatılıyor...")
        start_ollama_background()
        return wait_for_ollama()
    return False


def start_ollama_background():
    ollama_path = _find_ollama()
    if not ollama_path:
        return False
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    subprocess.Popen(
        [ollama_path, "serve"],
        startupinfo=startupinfo,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    return True


def pull_model(model_name, progress_cb, status_cb):
    if not is_ollama_running():
        if not wait_for_ollama():
            raise RuntimeError("Ollama çalışmıyor.")

    status_cb(f"{model_name} indiriliyor...")
    try:
        r = requests.post(
            f"{OLLAMA_API_BASE}/api/pull",
            json={"name": model_name, "stream": True},
            stream=True,
            timeout=600,
        )
        r.raise_for_status()
        for line in r.iter_lines():
            if line:
                data = json.loads(line)
                if "completed" in data and "total" in data and data["total"] > 0:
                    pct = int(data["completed"] * 100 / data["total"])
                    progress_cb(pct)
                if "status" in data:
                    status_cb(data["status"])
        progress_cb(100)
        status_cb(f"{model_name} hazır.")
        return True
    except requests.exceptions.RequestException as e:
        status_cb(f"İndirme hatası: {e}")
        # Try ollama CLI as fallback
        return _pull_model_cli(model_name, progress_cb, status_cb)


def _pull_model_cli(model_name, progress_cb, status_cb):
    ollama_path = _find_ollama()
    if not ollama_path:
        return False
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    proc = subprocess.Popen(
        [ollama_path, "pull", model_name],
        startupinfo=startupinfo,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    for line in proc.stdout:
        line = line.strip()
        if "%" in line:
            try:
                parts = line.split()
                for p in parts:
                    if "%" in p:
                        pct = int(p.replace("%", ""))
                        progress_cb(pct)
            except Exception:
                pass
        if line:
            status_cb(line)
    proc.wait()
    return proc.returncode == 0


def list_models():
    try:
        r = requests.get(f"{OLLAMA_API_BASE}/api/tags", timeout=5)
        if r.status_code == 200:
            return r.json().get("models", [])
    except Exception:
        pass
    return []


def model_is_available(model_name):
    models = list_models()
    for m in models:
        if m["name"] == model_name or m["name"].startswith(model_name):
            return True
    return False


def chat_stream(model_name, messages):
    r = requests.post(
        f"{OLLAMA_API_BASE}/api/chat",
        json={"model": model_name, "messages": messages, "stream": True},
        stream=True,
        timeout=300,
    )
    r.raise_for_status()
    for line in r.iter_lines():
        if line:
            data = json.loads(line)
            if "message" in data and "content" in data["message"]:
                yield data["message"]["content"]
            if data.get("done"):
                break


def chat_with_image(model_name, messages, image_base64):
    payload = {
        "model": model_name,
        "messages": messages,
        "stream": True,
    }
    if image_base64:
        payload["images"] = [image_base64]
    r = requests.post(
        f"{OLLAMA_API_BASE}/api/chat",
        json=payload,
        stream=True,
        timeout=300,
    )
    r.raise_for_status()
    for line in r.iter_lines():
        if line:
            data = json.loads(line)
            if "message" in data and "content" in data["message"]:
                yield data["message"]["content"]
            if data.get("done"):
                break
