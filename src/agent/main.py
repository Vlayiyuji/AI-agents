"""Консольный запуск и команды человека."""
import argparse
import json
from agent import storage
from agent.console import read_message,ask_permission
from agent.export import export_report
from agent.loop import SYSTEM_PROMPT,run_turn
from agent.tools import report_tools


def _show(rid):
    record=storage.load_report(rid)
    print(f"\n{rid} — {record['title']} | статус: {record['status']} | версия: {record['version']}\n")
    print(record["content_md"])
    print("\nПроверки:",json.dumps(record.get("checks"),ensure_ascii=False,indent=2))
    print("\nЗамечания критика:",json.dumps(record.get("critique"),ensure_ascii=False,indent=2))
    print("\nТребования человека:",json.dumps(record.get("requirements"),ensure_ascii=False,indent=2))
    print("\nОтзыв:",json.dumps(record.get("review"),ensure_ascii=False,indent=2))


def handle_command(text):
    parts=text.split(maxsplit=2); command=parts[0]
    try:
        if command=="/reports":
            status=parts[1] if len(parts)>1 else None
            for item in storage.list_reports(status): print(item)
        elif command=="/show" and len(parts)>1: _show(parts[1])
        elif command=="/approve" and len(parts)>1:
            record=storage.load_report(parts[1])
            if record.get("status")!="checked": print("Утвердить можно только отчёт со статусом checked.")
            else:
                record["status"]="approved"; record["review"]={"status":"approved","comment":"","at":storage.now_iso()}; record["updated_at"]=storage.now_iso(); storage.save_report_record(record); print("Отчёт утверждён.")
        elif command=="/reject" and len(parts)>2:
            record=storage.load_report(parts[1]); comment=parts[2]
            record.setdefault("requirements",[]).append(comment); record["status"]="rejected"; record["review"]={"status":"rejected","comment":comment,"at":storage.now_iso()}; record["updated_at"]=storage.now_iso(); storage.save_report_record(record); print("Отчёт отклонён, замечание добавлено.")
        elif command=="/export" and len(parts)>2: print(f"Экспортирован: {export_report(parts[1],parts[2])}")
        elif command=="/tools":
            from agent.tools import names
            print("Инструменты:",", ".join(names()))
        elif command=="/reset": return "reset"
        elif command=="/exit": return "exit"
        else: print("Команды: /reports [статус], /show id, /approve id, /reject id текст, /export id md|docx, /tools, /reset, /exit")
    except Exception as exc: print(f"Ошибка команды: {exc}")
    return "ok"


def main():
    parser=argparse.ArgumentParser(description="ИИ-агент отчётов из PDF")
    parser.add_argument("--pdf",required=True); parser.add_argument("-v","--verbose",action="store_true")
    args=parser.parse_args()
    try: source=storage.register_pdf(args.pdf)
    except Exception as exc: raise SystemExit(f"Не удалось прочитать PDF: {exc}")
    print(f"Источник {source['id']}: {source['filename']} ({source['total_pages']} стр.)")
    messages=[{"role":"system","content":SYSTEM_PROMPT}]
    while True:
        text=read_message()
        if text.startswith("/"):
            action=handle_command(text)
            if action=="exit": break
            if action=="reset": messages=[messages[0]]
            continue
        messages.append({"role":"user","content":text}); report_tools.clear_turn(); report_tools.clear_last_save()
        try: answer=run_turn(messages,verbose=args.verbose,ask=ask_permission)
        except Exception as exc: answer=f"Ошибка обращения к модели: {exc}"
        print("\nАгент:",answer)
        saved=report_tools.last_save()
        if saved: print(f"\nСохранён {saved['id']} | {saved['status']} | версия {saved['version']} | замечаний критика: {len(saved['critique']['issues'])}\nОткрой /show {saved['id']}, затем /approve или /reject.")

if __name__=="__main__": main()
