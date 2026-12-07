"""Инструмент чтения PDF по страницам; модель получает только содержимое и id."""
from agent import storage
MAX_CHARS=30000
SCHEMA={"type":"function","function":{"name":"read_source","description":"Прочитать текст PDF по страницам. При truncated=true дочитай следующие страницы. Путь к файлу недоступен.","parameters":{"type":"object","properties":{"page_start":{"type":"integer"},"page_end":{"type":"integer"}}}}}

def read_source(page_start=None,page_end=None):
    source=storage.load_source(storage.current_source_id()); pages=source.get("pages") or []
    if not any((p.get("text") or "").strip() for p in pages): raise ValueError("В PDF нет извлекаемого текста; возможно, это скан без текстового слоя")
    total=int(source.get("total_pages") or len(pages)); start=int(page_start) if page_start is not None else 1; end=int(page_end) if page_end is not None else total
    if start<1 or end<start: raise ValueError("Некорректный диапазон страниц")
    selected=[]; used=0; truncated=False
    for page in pages:
        number=int(page["page"])
        if not start<=number<=end: continue
        text=page.get("text") or ""
        if used+len(text)>MAX_CHARS:
            truncated=True; break
        selected.append({"page":number,"text":text}); used+=len(text)
    result={"source_id":source["id"],"total_pages":total,"pages":selected,"truncated":truncated}
    if truncated: result["hint"]="Дочитай с page_start, равного номеру последней полученной страницы + 1."
    return result
