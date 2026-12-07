"""Атомарное JSON-хранилище источников и отчётов."""

import json
import os
import re
import tempfile
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
import fitz

REPORT_ID = re.compile(r"^R-\d{4}$")
SOURCE_ID = re.compile(r"^S-\d{4}$")
_current_source_id = ContextVar("current_source_id", default=None)


def reports_dir(): return Path(os.getenv("REPORTS_DIR", "reports"))
def sources_dir(): return Path(os.getenv("SOURCES_DIR", "sources"))
def exports_dir(): return Path(os.getenv("EXPORTS_DIR", "exports"))
def now_iso(): return datetime.now().astimezone().isoformat(timespec="seconds")


def check_report_id(value):
    if not isinstance(value, str) or not REPORT_ID.fullmatch(value): raise ValueError(f"Некорректный id отчёта: {value!r}")
    return value


def check_source_id(value):
    if not isinstance(value, str) or not SOURCE_ID.fullmatch(value): raise ValueError(f"Некорректный id источника: {value!r}")
    return value


def current_source_id():
    value = _current_source_id.get()
    if value is None: raise RuntimeError("Источник PDF ещё не зарегистрирован")
    return value


def set_current_source(value):
    global _current_source_id
    if value is not None: check_source_id(value)
    _current_source_id.set(value)


def atomic_write(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.stem + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2); file.write("\n")
        os.replace(temporary, path)
    except Exception:
        try: os.unlink(temporary)
        except OSError: pass
        raise


def _next_id(folder, prefix, pattern):
    numbers = [int(p.stem.split("-")[1]) for p in folder.glob(f"{prefix}-*.json") if pattern.fullmatch(p.stem)] if folder.exists() else []
    return f"{prefix}-{max(numbers, default=0)+1:04d}"

def next_report_id(): return _next_id(reports_dir(), "R", REPORT_ID)
def next_source_id(): return _next_id(sources_dir(), "S", SOURCE_ID)


def save_source_record(record):
    check_source_id(record["id"]); atomic_write(sources_dir() / f"{record['id']}.json", record)

def load_source(sid):
    check_source_id(sid); path = sources_dir() / f"{sid}.json"
    if not path.is_file(): raise FileNotFoundError(f"Источник {sid} не найден")
    with path.open(encoding="utf-8") as file: return json.load(file)

def save_report_record(record):
    check_report_id(record["id"]); atomic_write(reports_dir() / f"{record['id']}.json", record)

def load_report(rid):
    check_report_id(rid); path = reports_dir() / f"{rid}.json"
    if not path.is_file(): raise FileNotFoundError(f"Отчёт {rid} не найден")
    with path.open(encoding="utf-8") as file: return json.load(file)


def list_reports(status=None):
    result=[]; folder=reports_dir()
    if not folder.exists(): return result
    for path in sorted(folder.glob("R-*.json")):
        if not REPORT_ID.fullmatch(path.stem): continue
        try:
            with path.open(encoding="utf-8") as file: record=json.load(file)
            item={"id":record.get("id",path.stem),"title":record.get("title",""),"status":record.get("status",""),"version":record.get("version",0),"updated_at":record.get("updated_at","")}
        except (OSError, json.JSONDecodeError, AttributeError):
            item={"id":path.stem,"title":"Повреждённая запись","status":"broken","version":0,"updated_at":""}
        if status is None or item["status"]==status: result.append(item)
    return result


def register_pdf(pdf_path):
    path=Path(pdf_path)
    if not path.is_file(): raise FileNotFoundError(f"PDF не найден: {pdf_path}")
    document=fitz.open(path); pages=[]
    try:
        for index in range(document.page_count): pages.append({"page":index+1,"text":document.load_page(index).get_text() or ""})
    finally: document.close()
    if not pages or not any(p["text"].strip() for p in pages): raise ValueError("В PDF нет извлекаемого текста. Возможно, это скан без текстового слоя; требуется OCR.")
    record={"id":next_source_id(),"filename":path.name,"total_pages":len(pages),"pages":pages}
    save_source_record(record); set_current_source(record["id"]); return record


def register_pdf_bytes(filename, data):
    """Сохранить загруженный UI-файл во временный файл и зарегистрировать PDF."""
    folder=sources_dir(); folder.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(suffix=".pdf",dir=folder)
    try:
        with os.fdopen(fd,"wb") as file: file.write(data)
        record = register_pdf(name)
        record["filename"] = Path(filename).name
        save_source_record(record)
        return record
    finally:
        try: os.unlink(name)
        except OSError: pass
