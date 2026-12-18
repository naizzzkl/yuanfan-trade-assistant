"""Optional model tool selection. The server owns SQL, filters and citations."""

import json
import logging
import os
import re
import httpx
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Model:
    name: str
    key: str = field(repr=False)


current = ContextVar("current_model", default=None)


def active_model():
    return current.get() or Model(
        os.getenv("CHAT_MODEL", "deepseek-flash"), os.getenv("DEEPSEEK_API_KEY", "")
    )


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    }
    for name, description in [
        ("order_summary", "按用户已指定的年月、站点获取成交额和退款统计"),
        ("search_rules", "在业务手册中查找售后、物流或清关的原文"),
    ]
]


def chat(messages, **options):
    config = active_model()
    response = httpx.post(
        "https://api.deepseek.com/v1/chat/completions",
        headers={"Authorization": "Bearer " + config.key},
        timeout=25,
        json={
            "model": config.name,
            "temperature": 0,
            "messages": messages,
            **options,
        },
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


def select_tools(request):
    if request["prompt"] or not active_model().key:
        return request
    try:
        messages = [
            {
                "role": "system",
                "content": "请调用相关只读工具。查询经营指标用 order_summary，查询政策用 search_rules。可以同时调用两个工具。",
            },
            {"role": "user", "content": request["question"]},
        ]
        message = chat(messages, tools=TOOLS, tool_choice="auto")
        calls = message.get("tool_calls") or []
        names = {call["function"]["name"] for call in calls}
        if (
            not calls
            or len(calls) > 2
            or len(names) != len(calls)
            or not names <= {"order_summary", "search_rules"}
        ):
            return request
        if "order_summary" in names and not request["period"]:
            return request
        if "search_rules" in names:
            request["search"] = True
        request["conversation"] = messages + [message]
    except (
        httpx.HTTPError,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
        AttributeError,
    ):
        logging.warning("Model routing unavailable")
    return request


def generate(facts):
    messages = facts.pop("conversation", None)
    if not messages or facts["errors"] or not (facts["sources"] or facts["stats"]):
        return facts
    evidence = {
        "order_summary": {"current": facts["stats"], "prior": facts["prior"]},
        "search_rules": facts["sources"],
    }
    for call in messages[-1]["tool_calls"]:
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(
                    evidence[call["function"]["name"]], ensure_ascii=False
                ),
            }
        )
    messages.append(
        {
            "role": "user",
            "content": "只按以下已核对的事实组织简短中文回答，保留金额、订单号和方括号引用。\n"
            + facts["answer"],
        }
    )
    try:
        answer = chat(messages)["content"]
        citations = set(re.findall(r"\[([A-Z]\d+)\]", answer))

        def numbers(text):
            return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))

        if (
            answer.strip()
            and citations == {r["id"] for r in facts["sources"]}
            and numbers(answer) == numbers(facts["answer"])
        ):
            facts.update(answer=answer, mode=active_model().name)
    except (
        httpx.HTTPError,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
        AttributeError,
    ):
        logging.warning("Using local response")
    return facts
