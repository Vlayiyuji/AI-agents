import json
import fitz
import pytest
from agent import storage, verify, critic
from agent.tools import registry, call
from agent.loop import run_turn, MAX_STEPS
from agent.export import export_report
from tests.helpers import make_source

DRAFT="# Введение\n\n"+"Содержательный текст отчёта. "*12

def save(data): return json.loads(call("save_report",json.dumps(data,ensure_ascii=False)))

def test_registry_errors_are_text():
    assert registry.call("unknown","{}").startswith("Ошибка")
    assert registry.call("read_source","broken").startswith("Ошибка")
    assert registry.call("read_source","[]").startswith("Ошибка")

def test_loop_tool_roundtrip():
    make_source([{"page":1,"text":"факт"}]); calls=[]
    def fake(messages,tools):
        calls.append(list(messages))
        if len(calls)==1: return {"tool_calls":[{"id":"c1","function":{"name":"read_source","arguments":"{}"}}]}
        return {"content":"прочитано","tool_calls":[]}
    msgs=[{"role":"user","content":"прочитай"}]
    assert run_turn(msgs,chat=fake)=="прочитано"
    assert any(m.get("role")=="tool" and "факт" in m["content"] for m in calls[1])

def test_loop_step_limit():
    make_source()
    def endless(messages,tools): return {"tool_calls":[{"id":"x","function":{"name":"read_source","arguments":"{}"}}]}
    assert "Лимит шагов" in run_turn([],chat=endless)

def test_pdf_registration(tmp_path):
    p=tmp_path/"x.pdf"; doc=fitz.open(); page=doc.new_page(); page.insert_text((72,72),"Example PDF"); doc.save(p); doc.close()
    rec=storage.register_pdf(p)
    assert rec["id"]=="S-0001" and "Example PDF" in rec["pages"][0]["text"]

def test_save_versions_sections_and_checks():
    make_source([{"page":1,"text":"В документе описан процесс."}])
    a=save({"title":"Тест","content_md":DRAFT,"task":"создать отчёт","required_sections":["Введение"]})
    assert a["id"]=="R-0001" and a["version"]==1
    b=save({"id":"R-0001","title":"Тест","content_md":DRAFT+"\n\n## Выводы\n\nИтог."})
    record=storage.load_report("R-0001")
    assert b["version"]==2 and len(record["versions"])==2
    assert record["required_sections"]==["Введение"]

def test_verify_detects_unsupported_number_and_placeholder():
    result=verify.check("# Введение\n\n"+"текст "*40+" 2026 TODO",["Введение"],"чисел нет")
    assert not result["ok"] and any("2026" in x for x in result["issues"]) and any("TODO" in x for x in result["issues"])

def test_required_sections_cannot_be_removed():
    make_source(); save({"title":"T","content_md":DRAFT,"task":"task","required_sections":["Введение","Выводы"]})
    save({"id":"R-0001","title":"T","content_md":DRAFT,"required_sections":["Введение"]})
    assert storage.load_report("R-0001")["required_sections"]==["Введение","Выводы"]

def test_bad_ids_rejected():
    with pytest.raises(ValueError): storage.load_report("../.env")

def test_approved_report_cannot_export_until_approved():
    make_source(); save({"title":"T","content_md":DRAFT,"task":"task","required_sections":["Введение"]})
    with pytest.raises(PermissionError): export_report("R-0001","md")
    record=storage.load_report("R-0001"); record["status"]="approved"; storage.save_report_record(record)
    path=export_report("R-0001","md")
    assert path.read_text(encoding="utf-8")==DRAFT

def test_corrupt_json_shown_as_broken(tmp_path):
    p=storage.reports_dir()/"R-0001.json"; p.write_text("{broken",encoding="utf-8")
    assert storage.list_reports()[0]["status"]=="broken"

def test_critic_retries_then_returns_error(monkeypatch):
    monkeypatch.undo()
    answers=iter(["not json","still not json"])
    result=critic.review("task",[],"source","draft",chat=lambda *a: {"content":next(answers)})
    assert result["issues"]==[] and "error" in result

def test_model_cannot_set_status_or_export():
    make_source()
    bad=call("save_report",json.dumps({"title":"T","content_md":DRAFT,"task":"t","required_sections":["Введение"],"status":"approved"},ensure_ascii=False))
    assert bad.startswith("Ошибка TypeError")
    from agent.tools import schemas, names
    registered={item["function"]["name"] for item in schemas()}
    assert registered=={"read_source","save_report","list_reports","get_report"}
    assert "export" not in names() and "approve" not in names()

def test_permissions_require_confirmation_for_approved_report():
    from agent.permissions import check
    make_source(); save({"title":"T","content_md":DRAFT,"task":"t","required_sections":["Введение"]})
    record=storage.load_report("R-0001"); record["status"]="approved"; storage.save_report_record(record)
    args={"id":"R-0001","title":"T","content_md":DRAFT+" revised"}
    assert not check("save_report",args).allowed
    assert check("save_report",args,ask=lambda q:True).allowed

def test_human_rejection_accumulates_requirements():
    make_source(); save({"title":"T","content_md":DRAFT,"task":"t","required_sections":["Введение"]})
    record=storage.load_report("R-0001")
    record["requirements"].extend(["Добавить пример","Уточнить выводы"])
    record["status"]="rejected"; storage.save_report_record(record)
    assert len(storage.load_report("R-0001")["requirements"])==2

def test_docx_export_contains_heading_and_table(tmp_path):
    from docx import Document
    from agent.export import markdown_to_docx
    content="# Введение\n\nТекст.\n\n| A | B |\n|---|---|\n| 1 | 2 |"
    path=markdown_to_docx(content,tmp_path/"out.docx")
    doc=Document(path)
    assert doc.paragraphs[0].text=="Введение"
    assert doc.tables[0].cell(1,1).text=="2"

def test_auto_refine_limit():
    make_source(); save({"title":"T","content_md":DRAFT,"task":"t","required_sections":["Введение"]})
    for number in range(3):
        result=save({"id":"R-0001","title":"T","content_md":DRAFT+f"\n\nРедакция {number}"})
        assert result["version"]==number+2
    before=storage.load_report("R-0001")["version"]
    result=call("save_report",json.dumps({"id":"R-0001","title":"T","content_md":DRAFT+" fourth"},ensure_ascii=False))
    assert "Лимит итераций исчерпан" in result
    assert storage.load_report("R-0001")["version"]==before
