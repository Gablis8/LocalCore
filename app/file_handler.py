import os
from pathlib import Path


def read_text_file(path):
    ext = Path(path).suffix.lower()
    try:
        if ext == ".txt":
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        elif ext == ".pdf":
            return _read_pdf(path)
        elif ext == ".docx":
            return _read_docx(path)
        elif ext == ".pptx":
            return _read_pptx(path)
        else:
            return None
    except Exception as e:
        return f"[Dosya okuma hatası: {e}]"


def _read_pdf(path):
    try:
        import fitz
        doc = fitz.open(path)
        texts = []
        for page in doc:
            texts.append(page.get_text())
        doc.close()
        return "\n".join(texts)
    except ImportError:
        return "[PDF okuma için PyMuPDF gerekli]"


def _read_docx(path):
    try:
        from docx import Document
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    except ImportError:
        return "[DOCX okuma için python-docx gerekli]"


def _read_pptx(path):
    try:
        from pptx import Presentation
        prs = Presentation(path)
        texts = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    texts.append(shape.text)
        return "\n".join(texts)
    except ImportError:
        return "[PPTX okuma için python-pptx gerekli]"


def get_file_summary(file_path):
    ext = Path(file_path).suffix.lower()
    img_exts = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
    if ext in img_exts:
        return "image", file_path
    content = read_text_file(file_path)
    if content:
        return "text", content
    return None, None
