import re
import logging
import agent
import pandas as pd
import store
from retrieval import index

TOPICS = {
    "R4": "退货运费|邮费|运费谁|谁.*运费|会员|符合|资格|能否退款|能退款吗",
    "R2": "质量|破损|损坏|瑕疵|举证|坏了",
    "R3": "到账|到帐|原路|多久.*退|退.*多久|收到退款|收到钱|退回银行卡",
    "R1": "条件|七天|7天|168|申请退款|退款申请|退货期限",
    "L1": "停滞|查件|不更新|没更新|没有更新|物流.*不动|物流.*更新",
    "L2": "关税|清关|进口税|收税|税费|预缴",
    "L3": "改址|地址|拦截",
    "L4": "丢件|签收.*没|签收.*未|未收到包裹|没收到包裹",
}


def plan(question, previous=""):
    q = re.sub(r"\s+", "", question)
    if previous and re.fullmatch(
        r"(?:\d{4}年?|\d{1,2}月|\d{4}-\d{2}|美国站?|英国站?|日本站?|德国站?|全部站点)(?:呢)?[？?。]?",
        q,
    ):
        if re.match(r"\d{4}", q):
            previous = re.sub(r"\d{4}年|\d{4}(?=-)", "", previous)
        if "月" in q or "-" in q:
            previous = re.sub(r"\d{4}[-/]\d{1,2}", lambda m: m[0][:4] + "年", previous)
            previous = re.sub(r"\d{1,2}月", "", previous)
        if "站" in q or any(s in q for s in store.SITES):
            previous = re.sub(r"(美国|英国|德国|日本)站?", "", previous)
        q = previous + " " + q
    q = re.sub(r"(\d{4})-(\d{1,2})(?!\d)", r"\1年\2月", q)
    year = re.findall(r"(?<!\d)(\d{4})(?=年|[-/]|\s|$)", q)
    month = [
        a or b for a, b in re.findall(r"\d{4}[-/](\d{1,2})(?!\d)|(?<!\d)(\d{1,2})月", q)
    ]
    topics = [k for k, p in TOPICS.items() if re.search(p, q)]
    stats = bool(
        month
        or re.search(
            "销售额|成交额|退款率|订单量|几笔|多少笔|退款金额|退款多少|经营|统计|业绩|环比|GMV|退了多少",
            q,
            re.I,
        )
    )
    site = next((s for s in store.SITES if s in q), "")
    prompt = ""
    if stats:
        if len(set(month)) > 1 or len(set(year)) > 1:
            prompt = "请指定一个月份，或用“环比”与上个月比较。"
        elif month and not 1 <= int(month[0]) <= 12:
            prompt = "月份应为 1 至 12，请重新输入年月。"
        elif not month:
            prompt = "请补充要查询的月份，例如 2026-11。"
        elif not year:
            prompt = "请补充查询年份，例如 2026 年。"
        elif re.search("法国|加拿大|澳洲|澳大利亚|韩国|西班牙|意大利", q):
            prompt = "演示数据仅覆盖美国、英国、德国和日本站。"
    period = f"{year[-1]}-{int(month[-1]):02}" if stats and not prompt else ""
    return agent.select_tools(
        dict(
            question=q,
            period=period,
            site=site,
            topics=topics,
            prompt=prompt,
            compare="环比" in q,
            search=bool(topics or not stats or "规则" in q),
        )
    )


def summary(period, site=""):
    data = store.orders(period, site)
    if not data:
        return {"period": period, "site": site, "count": 0}
    df = pd.DataFrame(data)
    returns = df[df.refunded == 1]
    return dict(
        period=period,
        site=site,
        count=len(data),
        gross=int(df.amount.sum()),
        refunds=len(returns),
        amount=int(returns.amount.sum()),
        rate=round(100 * len(returns) / len(df), 2),
        ids=returns.id.tolist(),
        sites=[
            {
                "site": s,
                "gross": int(g.amount.sum()),
                "count": len(g),
                "refunds": int(g.refunded.sum()),
            }
            for s, g in df.groupby("site")
        ],
    )


def lookup(request):
    result = dict(request, stats=None, sources=[], errors=[], prior=None)
    if request["prompt"]:
        return result
    period = request["period"]
    if period:
        try:
            result["stats"] = summary(period, request["site"])
            if request["compare"]:
                prior = str(pd.Period(period, freq="M") - 1)
                result["prior"] = summary(prior, request["site"])
        except Exception:
            logging.exception("order lookup failed")
            result["errors"].append("订单查询失败，请稍后重试。")
    if request["search"]:
        try:
            topics = request["topics"]
            ranked = index.search(request["question"])
            if topics:
                result["sources"] = [
                    r for r in ranked if r["id"] in topics and r["score"] >= 0.38
                ][:3]
            elif ranked and ranked[0]["score"] >= 0.71:
                result["sources"] = ranked[:1]
        except Exception:
            logging.exception("rule lookup failed")
            result["errors"].append("规则检索暂不可用，请稍后重试。")
    return result


def respond(facts):
    lines = []
    stats = facts["stats"]
    if facts["prompt"]:
        lines.append(facts["prompt"])
    if stats:
        scope = (
            stats["period"]
            + " "
            + (stats["site"] + "站" if stats["site"] else "全部站点")
        )
        if not stats["count"]:
            lines.append(scope + "没有订单记录，无法计算退款率。")
        else:
            lines.append(
                f"{scope}共 {stats['count']} 笔订单，成交额 ¥{stats['gross']:,}。其中退款 {stats['refunds']} 笔，合计 ¥{stats['amount']:,}，按订单数计算的退款率为 {stats['rate']}%。"
            )
            if stats["ids"]:
                lines.append("退款订单号：" + "、".join(stats["ids"]) + "。")
            if len(stats["sites"]) > 1:
                best = max(stats["sites"], key=lambda row: row["gross"])
                lines.append(
                    f"{best['site']}站成交额最高，占比 {best['gross']/stats['gross']:.1%}。"
                )
            prior = facts["prior"]
            if prior:
                if prior.get("gross"):
                    lines.append(
                        f"较 {prior['period']}，成交额环比 {stats['gross']/prior['gross']-1:+.1%}，退款金额变化 ¥{stats['amount']-prior['amount']:+,}。"
                    )
                else:
                    lines.append("上月缺少可比成交额。")
    if (
        facts["search"]
        and not facts["prompt"]
        and not facts["sources"]
        and not facts["errors"]
    ):
        lines.append("知识库没有足够依据回答这个问题，请联系业务负责人确认。")
    for item in facts["sources"]:
        body = item["body"]
        if item["id"] == "R4":
            body = (
                body.split("。")[1] + "。"
                if re.search("运费|邮费|会员", facts["question"])
                else "仅凭订单统计无法判断资格。" + body.split("。")[0] + "。"
            )
        lines.append(body + " [" + item["id"] + "]")
    facts["answer"] = "\n".join(lines + facts["errors"])
    facts["mode"] = "本地分析"
    return agent.generate(facts)
