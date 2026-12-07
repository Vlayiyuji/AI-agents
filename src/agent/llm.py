"""Вызов совместимого с OpenAI Chat Completions API через requests."""

import os
import requests
from dotenv import load_dotenv


def chat(messages, tools=None):
    load_dotenv()
    base_url = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    if not model:
        raise RuntimeError("Не задана переменная LLM_MODEL в .env")
    if not api_key:
        raise RuntimeError("Не задана переменная LLM_API_KEY в .env")
    payload = {"model": model, "messages": messages, "temperature": 0.2}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    response = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=int(os.getenv("LLM_TIMEOUT", "120")),
    )
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("LLM вернула ответ без choices")
    message = choices[0].get("message") or {}
    return {"content": message.get("content"), "tool_calls": message.get("tool_calls") or []}
