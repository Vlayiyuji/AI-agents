"""Реестр инструментов: любая ошибка возвращается модели текстом."""
import json

_TOOLS={}
_SCHEMAS={}

def register(name, fn, schema):
    _TOOLS[name]=fn; _SCHEMAS[name]=schema

def schemas(): return list(_SCHEMAS.values())
def names(): return list(_TOOLS)

def call(name, arguments_json):
    fn=_TOOLS.get(name)
    if fn is None: return f"Ошибка: неизвестный инструмент {name!r}"
    try: arguments=json.loads(arguments_json) if arguments_json else {}
    except (json.JSONDecodeError,TypeError) as exc: return f"Ошибка JSON: {exc}"
    if not isinstance(arguments,dict): return "Ошибка TypeError: аргументы должны быть объектом JSON"
    try: result=fn(**arguments)
    except Exception as exc: return f"Ошибка {type(exc).__name__}: {exc}"
    return result if isinstance(result,str) else json.dumps(result,ensure_ascii=False)
