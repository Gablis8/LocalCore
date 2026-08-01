import json
import uuid
from datetime import datetime
from pathlib import Path

from app.config import HISTORY_DIR


def new_conversation():
    cid = str(uuid.uuid4())[:8]
    return {
        "id": cid,
        "title": "Yeni Sohbet",
        "created": datetime.now().isoformat(),
        "updated": datetime.now().isoformat(),
        "messages": [],
    }


def save_conversation(conv):
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    path = HISTORY_DIR / f"{conv['id']}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(conv, f, indent=2, ensure_ascii=False)
    return str(path)


def load_conversation(cid):
    path = HISTORY_DIR / f"{cid}.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def delete_conversation(cid):
    path = HISTORY_DIR / f"{cid}.json"
    if path.exists():
        path.unlink()


def list_conversations():
    convs = []
    if HISTORY_DIR.exists():
        for f in sorted(HISTORY_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                    convs.append(data)
            except Exception:
                pass
    return convs


def rename_conversation(cid, new_title):
    conv = load_conversation(cid)
    if conv:
        conv["title"] = new_title
        conv["updated"] = datetime.now().isoformat()
        save_conversation(conv)
        return conv
    return None


def get_messages_for_api(conv):
    msgs = []
    for m in conv["messages"]:
        entry = {"role": m["role"], "content": m["content"]}
        msgs.append(entry)
    return msgs
