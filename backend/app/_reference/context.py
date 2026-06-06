from __future__ import annotations
from google.adk.tools import ToolContext
from app.domains.questions import DOMAIN_QUESTIONS
import re


def next_question(domain: str, tool_context: ToolContext) -> dict:
    pack = DOMAIN_QUESTIONS.get(domain, [])
    print(f"[context] next_question(domain={domain!r})  pack_size={len(pack)}")

    for item in pack:
        if item["key"] not in tool_context.state:
            print(f"[context] next missing key: {item['key']}")
            return {"done": False, "key": item["key"], "question": item["question"]}

    print("[context] all questions answered for this domain")
    return {"done": True}


def record_user_context(key: str, value: str, tool_context: ToolContext) -> dict:
    tool_context.state[key] = value
    print(f"[context] recorded {key}={value!r}")
    return {"saved": True, "key": key, "value": value}