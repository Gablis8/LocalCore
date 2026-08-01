import json
import os
from pathlib import Path


APP_NAME = "YerelAI"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_DIR = CONFIG_DIR / "conversations"

DEFAULT_CONFIG = {
    "first_run": True,
    "model_name": "",
    "model_size": "",
    "vision_enabled": False,
    "file_reading_enabled": False,
    "installed": False,
    "active_conversation": None,
}


def ensure_dirs():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def load_config():
    ensure_dirs()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return {**DEFAULT_CONFIG, **json.load(f)}
        except Exception:
            return dict(DEFAULT_CONFIG)
    return dict(DEFAULT_CONFIG)


def save_config(config):
    ensure_dirs()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


MODEL_OPTIONS = {
    "low": {
        "label": "Düşük Donanım (4-8 GB RAM)",
        "description": "Küçük model, temel sohbet için uygun (~2-3 GB)",
        "models": ["llama3.2:3b", "gemma2:2b"],
        "default": "llama3.2:3b",
    },
    "medium": {
        "label": "Orta Donanım (8-16 GB RAM)",
        "description": "Dengeli model, Türkçe'de daha iyi (~5-6 GB)",
        "models": ["qwen2.5:7b", "llama3.1:8b"],
        "default": "qwen2.5:7b",
    },
    "high": {
        "label": "Yüksek Donanım (16+ GB RAM / GPU)",
        "description": "En yetenekli model (~20+ GB)",
        "models": ["qwen2.5:32b", "qwen2.5:14b"],
        "default": "qwen2.5:14b",
    },
}

VISION_MODELS = ["llava:7b", "llava:13b"]
