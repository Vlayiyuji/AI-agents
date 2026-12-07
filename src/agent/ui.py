"""Streamlit-интерфейс: загрузка PDF, чат, проверка и экспорт отчёта."""
import os
import streamlit as st
from dotenv import load_dotenv
from agent import storage
from agent.export import export_report
from agent.loop import SYSTEM_PROMPT, run_turn
from agent.tools import report_tools

load_dotenv()
st.set_page_config(page_title="Report Agent", page_icon="📄", layout="wide")

st.markdown("""
<style>
.block-container {max-width: 1440px; padding-top: 2rem;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.18);}
.report-status {padding:.35rem .7rem; border-radius:999px; font-size:.85rem; background:rgba(100,120,150,.13); display:inline-block;}
</style>
""", unsafe_allow_html=True)

st.title("📄 Report Agent")
st.caption("Подготовка, проверка и согласование учебных отчётов по PDF")

if "messages" not in st.session_state: st.session_state.messages=[]
if "source_id" not in st.session_state: st.session_state.source_id=None
if "source_name" not in st.session_state: st.session_state.source_name=None
if "selected_report" not in st.session_state: st.session_state.selected_report=None
if "override_allowed" not in st.session_state: st.session_state.override_allowed=False

with st.sidebar:
    st.header("Новый документ")
    uploaded=st.file_uploader("Загрузите PDF с заданием",type=["pdf"])
    task=st.text_area("Что нужно подготовить?",placeholder="Например: подготовь отчёт по лабораторной работе, соблюдая структуру и требования из PDF",height=130)
    if st.button("Подключить PDF",use_container_width=True,disabled=uploaded is None):
        try:
            record=storage.register_pdf_bytes(uploaded.name,uploaded.getvalue())
            st.session_state.source_id=record["id"]
            st.session_state.source_name=record["filename"]
            st.session_state.messages=[]
            st.session_state.selected_report=None
            st.success(f"PDF прочитан: {record['total_pages']} стр. · {record['id']}")
        except Exception as exc: st.error(str(exc))
    if st.session_state.source_id:
        st.info(f"Источник: {st.session_state.source_name}\n\nID: {st.session_state.source_id}")
    st.divider()
    st.subheader("Модель")
    st.write(os.getenv("LLM_MODEL") or "LLM_MODEL не задана")
    if not os.getenv("LLM_API_KEY"): st.warning("Добавьте LLM_API_KEY и LLM_MODEL в файл .env")
    st.divider()
    st.subheader("Сохранённые отчёты")
    reports=storage.list_reports()
    if reports:
        options={f"{r['id']} · {r['title']} · {r['status']}":r["id"] for r in reports}
        labels=list(options)
        current_label=next((k for k,v in options.items() if v==st.session_state.selected_report),labels[0])
        chosen=st.selectbox("Открыть отчёт",labels,index=labels.index(current_label))
        if st.button("Показать выбранный",use_container_width=True): st.session_state.selected_report=options[chosen]
    else: st.caption("Пока нет сохранённых отчётов")

if not st.session_state.source_id:
    st.info("Загрузите PDF в боковой панели, укажите задачу и нажмите «Подключить PDF», чтобы начать.")
    st.stop()

storage.set_current_source(st.session_state.source_id)

left,right=st.columns([1.15,1],gap="large")
with left:
    st.subheader("Диалог с агентом")
    for message in st.session_state.messages:
        if message.get("role") in ("user","assistant"):
            with st.chat_message(message["role"]): st.markdown(message.get("content") or "")
    initial_task=task.strip() if task else ""
    prompt=st.chat_input("Напишите задание или замечание к отчёту…")
    if st.button("Сформировать отчёт",type="primary",use_container_width=True,disabled=not initial_task): prompt=initial_task
    if prompt:
        storage.set_current_source(st.session_state.source_id)
        st.session_state.messages.append({"role":"user","content":prompt})
        report_tools.clear_turn(); report_tools.clear_last_save()
        messages=[{"role":"system","content":SYSTEM_PROMPT+"\nТекущий источник: "+st.session_state.source_id+". Если работаешь с существующим отчётом, сначала вызови get_report."}]
        messages.extend(st.session_state.messages)
        with st.chat_message("assistant"):
            with st.spinner("Агент анализирует PDF и готовит отчёт…"):
                try:
                    answer=run_turn(messages,ask=lambda question: st.session_state.override_allowed)
                except Exception as exc: answer=f"Не удалось выполнить запрос: {type(exc).__name__}: {exc}"
            st.markdown(answer or "Готово.")
        st.session_state.messages.append({"role":"assistant","content":answer or "Готово."})
        saved=report_tools.last_save()
        if saved: st.session_state.selected_report=saved["id"]
        st.rerun()
    st.checkbox("Разрешить агенту перезаписать утверждённый или отклонённый отчёт",key="override_allowed")

with right:
    st.subheader("Отчёт и проверка")
    rid=st.session_state.selected_report
    if not rid:
        st.info("После первого сохранения отчёт появится здесь.")
    else:
        try: record=storage.load_report(rid)
        except Exception as exc: st.error(str(exc)); record=None
        if record:
            status=record.get("status","draft")
            st.markdown(f"**{record.get('title','Без названия')}**")
            st.caption(f"{rid} · версия {record.get('version',1)} · статус: {status}")
            tab_report,tab_checks,tab_history=st.tabs(["Предпросмотр","Проверка","История"])
            with tab_report: st.markdown(record.get("content_md", ""))
            with tab_checks:
                checks=record.get("checks") or {}
                if checks.get("ok"): st.success("Автоматические проверки пройдены")
                else:
                    st.warning("Есть замечания автоматической проверки")
                    for issue in checks.get("issues",[]): st.write("• "+issue)
                critique=(record.get("critique") or {}).get("issues",[])
                st.markdown("**Замечания ИИ-рецензента**")
                if not critique: st.caption("Существенных замечаний не найдено или критик ещё не запускался.")
                for item in critique:
                    with st.expander(item.get("description","Замечание")):
                        st.write(item.get("fix_instruction",""))
                        if item.get("evidence"): st.caption("Доказательство: "+item["evidence"])
                st.markdown("**Замечания пользователя**")
                for item in record.get("requirements",[]): st.write("• "+item)
                review=record.get("review")
                if review: st.caption(f"Последнее решение: {review.get('status')} · {review.get('comment','')}")
            with tab_history:
                for version in reversed(record.get("versions",[])):
                    st.write(f"Версия {version.get('version')} · {version.get('reason')} · {version.get('at')}")
            st.divider()
            c1,c2=st.columns(2)
            with c1:
                if st.button("✓ Утвердить",use_container_width=True,disabled=status!="checked"):
                    record["status"]="approved"; record["review"]={"status":"approved","comment":"","at":storage.now_iso()}; record["updated_at"]=storage.now_iso(); storage.save_report_record(record); st.success("Отчёт утверждён"); st.rerun()
            with c2:
                if st.button("Отклонить",use_container_width=True,disabled=status in ("approved","rejected")):
                    st.session_state.show_reject=True
            if st.session_state.get("show_reject",False):
                comment=st.text_area("Что нужно исправить?",key="reject_comment")
                if st.button("Отправить замечание",disabled=not comment.strip()):
                    record.setdefault("requirements",[]).append(comment.strip()); record["status"]="rejected"; record["review"]={"status":"rejected","comment":comment.strip(),"at":storage.now_iso()}; record["updated_at"]=storage.now_iso(); storage.save_report_record(record)
                    st.session_state.messages.append({"role":"user","content":f"Переработай отчёт {rid}. Учти замечания из get_report и добавленное требование: {comment.strip()}"})
                    st.session_state.show_reject=False; st.success("Замечание сохранено. Отправьте его агенту в чате для переработки."); st.rerun()
            if status=="approved":
                st.markdown("**Экспорт утверждённого отчёта**")
                for fmt,label,mime in [("docx","Скачать DOCX","application/vnd.openxmlformats-officedocument.wordprocessingml.document"),("md","Скачать Markdown","text/markdown")]:
                    try:
                        path=export_report(rid,fmt)
                        st.download_button(label,path.read_bytes(),file_name=path.name,mime=mime,use_container_width=True)
                    except Exception as exc: st.error(f"Экспорт не выполнен: {exc}")
