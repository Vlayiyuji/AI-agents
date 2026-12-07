"""Детерминированные проверки отчёта без LLM."""

import re


def _normalize(value): return re.sub(r"\s+", "", value).casefold()


def _table_issues(content):
    issues=[]; rows=[]
    for number,line in enumerate(content.splitlines(),1):
        value=line.strip()
        if value.startswith("|") and value.endswith("|"):
            rows.append((number,len(value.strip("|").split("|"))))
        elif rows:
            counts={count for _,count in rows}
            if len(counts)>1: issues.append(f"таблица около строки {rows[0][0]}: разное число столбцов")
            rows=[]
    if rows and len({count for _,count in rows})>1: issues.append(f"таблица около строки {rows[0][0]}: разное число столбцов")
    return issues


def check(content_md, required_sections, source_text):
    issues=[]
    if not isinstance(content_md,str) or len(content_md.strip())<=200: issues.append("отчёт пустой или содержит не более 200 символов")
    headings=[]
    for line in (content_md or "").splitlines():
        match=re.match(r"^\s{0,3}#{1,3}\s+(.+?)\s*#*\s*$",line)
        if match: headings.append(_normalize(match.group(1)))
    for section in required_sections or []:
        if _normalize(str(section)) not in headings: issues.append(f"отсутствует обязательный раздел: {section}")
    source_compact=re.sub(r"[\s\u00a0]","",str(source_text or ""))
    for number in re.findall(r"(?<!\d)\d{3,}(?!\d)",content_md or ""):
        if re.sub(r"[\s\u00a0]","",number) not in source_compact: issues.append(f"число {number} не найдено в PDF")
    issues.extend(_table_issues(content_md or ""))
    if re.search(r"\b(?:TODO|XXX)\b",content_md or "",re.I): issues.append("в отчёте остались незакрытые плейсхолдеры TODO/XXX")
    return {"ok":not issues,"issues":issues}
