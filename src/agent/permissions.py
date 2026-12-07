"""Проверка права модели перезаписывать отчёт."""
from dataclasses import dataclass
from agent import storage

@dataclass
class Decision:
    allowed: bool
    reason: str = ""

def check(name,arguments,ask=None):
    if name!="save_report" or not arguments.get("id"): return Decision(True)
    record=storage.load_report(arguments["id"])
    if record.get("status") not in ("approved","rejected"): return Decision(True)
    if ask is None: return Decision(False,"перезапись утверждённого/отклонённого отчёта требует подтверждения человека")
    try: allowed=bool(ask("Перезапись утверждённого/отклонённого отчёта. Разрешить?"))
    except Exception: allowed=False
    return Decision(allowed,"человек не разрешил перезапись" if not allowed else "")
