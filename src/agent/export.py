"""Экспорт поддерживаемого подмножества Markdown в DOCX или MD."""
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt
from agent import storage


def _inline(paragraph,text):
    pattern=re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")
    for part in pattern.split(text):
        if not part: continue
        if part.startswith("**") and part.endswith("**"):
            run=paragraph.add_run(part[2:-2]); run.bold=True
        elif part.startswith("*") and part.endswith("*"):
            run=paragraph.add_run(part[1:-1]); run.italic=True
        elif part.startswith("`") and part.endswith("`"):
            run=paragraph.add_run(part[1:-1]); run.font.name="Consolas"
        else: paragraph.add_run(part)


def markdown_to_docx(content_md,path):
    doc=Document(); lines=content_md.splitlines(); index=0
    while index<len(lines):
        line=lines[index].strip()
        if not line: index+=1; continue
        heading=re.match(r"^(#{1,3})\s+(.+)$",line)
        if heading: doc.add_heading(heading.group(2).strip(),level=len(heading.group(1))); index+=1; continue
        if line.startswith("|") and line.endswith("|"):
            table_lines=[]
            while index<len(lines) and lines[index].strip().startswith("|") and lines[index].strip().endswith("|"):
                table_lines.append(lines[index].strip()); index+=1
            rows=[]
            for row in table_lines:
                cells=[cell.strip() for cell in row.strip("|").split("|")]
                if cells and all(re.fullmatch(r":?-{3,}:?",c.replace(" ","")) for c in cells): continue
                rows.append(cells)
            if rows:
                width=max(len(row) for row in rows); table=doc.add_table(rows=0,cols=width); table.style="Table Grid"
                for row in rows:
                    cells=table.add_row().cells
                    for col,value in enumerate(row): _inline(cells[col].paragraphs[0],value)
            continue
        if re.match(r"^[-*+]\s+",line):
            paragraph=doc.add_paragraph(style="List Bullet"); _inline(paragraph,re.sub(r"^[-*+]\s+","",line)); index+=1; continue
        if re.match(r"^\d+[.)]\s+",line):
            paragraph=doc.add_paragraph(style="List Number"); _inline(paragraph,re.sub(r"^\d+[.)]\s+","",line)); index+=1; continue
        if line.startswith(">"):
            paragraph=doc.add_paragraph(style="Quote"); _inline(paragraph,line.lstrip("> ")); index+=1; continue
        if line=="---": doc.add_page_break(); index+=1; continue
        paragraph=doc.add_paragraph(); _inline(paragraph,line); index+=1
    Path(path).parent.mkdir(parents=True,exist_ok=True); doc.save(path); return Path(path)


def export_report(report_id,fmt):
    record=storage.load_report(report_id)
    if record.get("status")!="approved": raise PermissionError("Экспорт доступен только для утверждённых отчётов")
    if fmt not in ("md","docx"): raise ValueError("Формат должен быть md или docx")
    folder=storage.exports_dir(); folder.mkdir(parents=True,exist_ok=True)
    path=folder/f"{report_id}_v{record['version']}.{fmt}"
    if fmt=="md": path.write_text(record["content_md"],encoding="utf-8")
    else: markdown_to_docx(record["content_md"],path)
    return path
