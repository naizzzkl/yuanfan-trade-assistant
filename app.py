import asyncio
import logging
import time
import secrets
import re
from threading import Lock
from cachetools import TTLCache
import httpx
import agent
from fastapi import Header, Response
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import flow
import store
from business import summary
from retrieval import index


@asynccontextmanager
async def lifespan(app):
    store.seed()
    try:
        await asyncio.to_thread(index.search, "退款申请")
        yield
    finally:
        index.close()


app = FastAPI(title="远帆 · 跨境经营助手", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=store.ROOT / "dist", check_dir=False))


@app.get("/")
def home():
    return FileResponse(store.ROOT / "index.html")


@app.get("/api/health")
def health():
    return {
        "orders": store.rows("SELECT COUNT(*) AS n FROM orders")[0]["n"],
        "rules": len(store.rules()),
    }


@app.get("/api/rules")
def rules():
    return store.rules()


@app.get("/api/orders")
def orders(period: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), site: str = ""):
    if site and site not in store.SITES:
        raise HTTPException(422, "未知站点")
    return {"rows": store.orders(period, site), "summary": summary(period, site)}


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    previous: str = Field(default="", max_length=800)


sessions = TTLCache(maxsize=256, ttl=8 * 3600)
session_lock = Lock()
local = agent.Model("", "")


def resolve_model(token):
    if not token:
        return None
    if token == "local":
        return local
    with session_lock:
        config = sessions.get(token)
    if not config:
        raise HTTPException(409, "模型配置已过期，请重新配置或切回本地分析。")
    return config


@app.get("/api/model")
def model_status(response: Response, x_model_session: str = Header("")):
    response.headers["Cache-Control"] = "no-store"
    config = resolve_model(x_model_session) or agent.active_model()
    return {"model": config.name if config.key else ""}


@app.post("/api/model/{action}")
def configure(
    action: str,
    response: Response,
    x_model_session: str = Header(""),
    x_api_key: str = Header(""),
    x_model_id: str = Header(""),
):
    response.headers["Cache-Control"] = "no-store"
    if action == "clear":
        with session_lock:
            sessions.pop(x_model_session, None)
        return {"token": "local", "model": ""}
    if action not in ("list", "test", "save"):
        raise HTTPException(404, "未知操作")
    if not x_api_key:
        saved = resolve_model(x_model_session)
        x_api_key = saved.key if saved else ""
    if not re.fullmatch(r"[!-~]{1,512}", x_api_key):
        raise HTTPException(400, "请输入有效的 DeepSeek API Key。")
    if action != "list" and not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}", x_model_id
    ):
        raise HTTPException(400, "请选择或填写模型 ID。")
    config = agent.Model(x_model_id, x_api_key)
    if action == "save":
        token = secrets.token_urlsafe(32)
        with session_lock:
            sessions[token] = config
            sessions.pop(x_model_session, None)
        return {"token": token, "model": config.name}
    context = agent.current.set(config)
    try:
        if action == "list":
            result = httpx.get(
                "https://api.deepseek.com/v1/models",
                headers={"Authorization": "Bearer " + config.key},
                timeout=12,
            )
            result.raise_for_status()
            models = [
                r["id"]
                for r in result.json()["data"]
                if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}", r["id"])
            ]
            if not models:
                raise HTTPException(400, "该账号未返回可用模型，请手填模型 ID。")
            return {"models": models}
        message = agent.chat(
            [
                {
                    "role": "user",
                    "content": "查询 2026 年 11 月订单统计，请调用 order_summary 工具。",
                }
            ],
            tools=agent.TOOLS,
            tool_choice="auto",
            max_tokens=256,
        )
        if not any(
            call["function"]["name"] == "order_summary"
            for call in message.get("tool_calls") or []
        ):
            raise HTTPException(
                400, "接口已连接，但模型未返回预期工具调用，请换模型或重试。"
            )
        return {"ok": True}
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        detail = {
            401: "API Key 无效或已失效。",
            402: "账号余额不足。",
            403: "账号无权访问该模型。",
            429: "请求过于频繁，请稍后重试。",
        }.get(status, f"服务返回 HTTP {status}，请核对模型 ID 和工具调用支持。")
        raise HTTPException(400, detail) from None
    except (
        httpx.HTTPError,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
        AttributeError,
    ):
        raise HTTPException(502, "模型服务暂时不可用，请检查网络或稍后重试。") from None
    finally:
        agent.current.reset(context)


@app.post("/api/ask")
def ask(body: Ask, x_model_session: str = Header("")):
    if not body.question.strip():
        raise HTTPException(422, "请输入问题")
    start = time.perf_counter()
    context = agent.current.set(resolve_model(x_model_session))
    try:
        result = asyncio.run(flow.run(body.question, body.previous))
    except Exception:
        logging.exception("workflow error")
        raise HTTPException(503, "工作流暂不可用，请稍后重试") from None
    finally:
        agent.current.reset(context)
    result["ms"] = round((time.perf_counter() - start) * 1000)
    return result
