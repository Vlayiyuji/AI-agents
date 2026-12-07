"""Инструменты модели для сохранения, чтения и перечисления отчётов."""
from contextvars import ContextVar
from agent import storage, verify, critic

MAX_AUTO_REFINES=3
_auto_refines=ContextVar("auto_refines", default=0)
_last_save=ContextVar("last_save", default=None)

SAVE_SCHEMA={"type":"function","function":{"name":"save_report","description":"Сохранить Markdown-отчёт. При первом сохранении обязательны task и required_sections. При обновлении передай id. Нельзя передавать status, requirements, review.","parameters":{"type":"object","additionalProperties":False,"required":["title","content_md"],"properties":{"title":{"type":"string"},"content_md":{"type":"string"},"task":{"type":"string"},"required_sections":{"type":"array","items":{"type":"string"}},"id":{"type":"string"}}}}}
LIST_SCHEMA={"type":"function","function":{"name":"list_reports","description":"Список отчётов, можно фильтровать по статусу.","parameters":{"type":"object","properties":{"status":{"type":"string"}}}}}
GET_SCHEMA={"type":"function","function":{"name":"get_report","description":"Полная запись отчёта, включая требования и отзыв человека. Перед перегенерацией обязательно прочитай запись.","parameters":{"type":"object","required":["id"],"properties":{"id":{"type":"string"}}}}}

def clear_turn():
    _auto_refines.set(0)

def clear_last_save():
    _last_save.set(None)

def last_save(): return _last_save.get()

def _merge(old,new):
    result=list(old or [])
    for item in new or []:
        if item not in result: result.append(item)
    return result

def _payload(record):
    return {"id":record["id"],"status":record["status"],"version":record["version"],"checks":record["checks"],"critique":{"issues":(record.get("critique") or {}).get("issues",[])},"hint":"Изучи checks и critique. Исправь подтверждённые замечания и сохрани новую версию с тем же id. Утверждает только человек."}

def save_report(title,content_md,task=None,required_sections=None,id=None):
    if id is not None and _auto_refines.get()>=MAX_AUTO_REFINES:
        return "Лимит итераций исчерпан, покажи отчёт пользователю и дождись его решения"
    stamp=storage.now_iso()
    if id is None:
        if not task: raise ValueError("task обязателен при первом сохранении")
        if not required_sections: raise ValueError("required_sections обязательны при первом сохранении")
        record={"id":storage.next_report_id(),"title":title,"source_id":storage.current_source_id(),"task":task,"required_sections":list(required_sections),"requirements":[],"content_md":content_md,"version":1,"versions":[],"checks":{},"critique":{"issues":[]},"status":"draft","review":None,"created_at":stamp,"updated_at":stamp}
        reason="создание"
    else:
        record=storage.load_report(id)
        changed=record.get("content_md")!=content_md
        if changed and record.get("status") in ("approved","rejected"):
            record["status"]="draft"; record["review"]=None
        record["title"]=title; record["content_md"]=content_md
        if task: record["task"]=task
        record["required_sections"]=_merge(record.get("required_sections"),required_sections)
        record["version"]=int(record.get("version") or 1)+1; record["updated_at"]=stamp
        reason="обновление"; _auto_refines.set(_auto_refines.get()+1)
    source=storage.load_source(record["source_id"])
    source_text="\n".join(p.get("text","") for p in source.get("pages",[]))
    record["checks"]=verify.check(content_md,record.get("required_sections",[]),source_text)
    record["status"]="checked" if record["checks"]["ok"] else "draft"
    review=critic.review(record.get("task",""),record.get("requirements",[]),source_text,content_md)
    record["critique"]={"issues":review.get("issues",[]),"error":review.get("error"),"at":stamp}
    record["versions"].append({"version":record["version"],"content_md":content_md,"reason":reason,"at":stamp})
    storage.save_report_record(record)
    _last_save.set(_payload(record))
    return _last_save.get()

def list_reports(status=None):
    items=storage.list_reports(status)
    return {"count":len(items),"reports":items}

def get_report(id): return storage.load_report(id)
