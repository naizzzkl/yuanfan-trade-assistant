"""Run with the course Python as a local MCP stdio server."""

import os
import httpx
from mcp.server.fastmcp import FastMCP

server = FastMCP("Yuanfan")
base = os.getenv("TRADE_API", "http://127.0.0.1:8098/api")


@server.tool()
def order_summary(period: str, site: str = "") -> dict:
    """按 YYYY-MM 和可选站点查询订单及退款统计。"""
    response = httpx.get(
        base + "/orders",
        params={"period": period, "site": site},
        timeout=10,
        trust_env=False,
    )
    response.raise_for_status()
    return response.json()["summary"]


@server.tool()
def ask_rules(question: str) -> dict:
    """检索跨境业务规则并返回原文和引用。"""
    response = httpx.post(
        base + "/ask", json={"question": question}, timeout=60, trust_env=False
    )
    response.raise_for_status()
    result = response.json()
    return {"answer": result["answer"], "sources": result["sources"]}


if __name__ == "__main__":
    server.run(transport="stdio")
