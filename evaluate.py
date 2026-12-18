import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
import httpx

CASES = [
    ("2026 年 11 月退款多少，多久到账？", "", ["288", "102", "103", "3 至 5"], ["R3"]),
    ("2026-12退款金额", "", ["29", "106"], []),
    ("2026年11月德国站退款多少", "", ["89", "102"], []),
    ("美国站呢", "2026年11月德国站退款多少", ["199", "103"], []),
    ("11月退款多少", "", ["年份"], []),
    ("2026年", "11月退款多少", ["288", "2 笔"], []),
    ("12月呢", "2026年11月退款多少", ["29", "106"], []),
    ("2026-13退款多少", "", ["月份应为"], []),
    ("2027年1月退款多少", "", ["没有订单记录"], []),
    ("2026年11月日本站退款金额", "", ["退款 0 笔"], []),
    ("2026 年 10 月各站点成交额及环比如何？", "", ["2026-09", "环比", "最高"], []),
    ("普通退款申请有什么条件？", "", ["168", "未使用"], ["R1"]),
    ("商品有质量问题需要什么证据？", "", ["照片", "人工"], ["R2"]),
    ("审核通过后多久能收到退款？", "", ["3 至 5", "原路"], ["R3"]),
    ("退货运费谁出？", "", ["未规定"], ["R4"]),
    ("2026年11月退款订单都符合条件吗", "", ["288", "无法判断"], ["R4", "R1"]),
    ("包裹物流一直不更新，该怎么处理？", "", ["7 个自然日"], ["L1"]),
    ("预缴关税后又被收税怎么办？", "", ["税单"], ["L2"]),
    ("发货后还能修改地址吗", "", ["拦截"], ["L3"]),
    ("显示签收但没收到包裹怎么办", "", ["代收点"], ["L4"]),
    ("公司年假有几天", "", ["没有足够依据"], []),
    ("2026年11月退款率是多少", "", ["1.64%"], []),
    ("2026年11月成交额", "", ["35,758"], []),
    ("法国站2026年11月退款多少", "", ["仅覆盖"], []),
]


def evaluate():
    results = []
    with httpx.Client(
        base_url=os.getenv("TRADE_API", "http://127.0.0.1:8098/api/").rstrip("/") + "/",
        timeout=60,
        trust_env=False,
    ) as client:
        for question, previous, expected, refs in CASES:
            response = client.post(
                "ask", json={"question": question, "previous": previous}
            )
            response.raise_for_status()
            item = response.json()
            answer = item["answer"]
            sources = sorted(row["id"] for row in item["sources"])
            ok = (
                not item["errors"]
                and sources == sorted(refs)
                and all(token in answer for token in expected)
                and all(f"[{ref}]" in answer for ref in refs)
            )
            results.append(
                dict(
                    question=question,
                    previous=previous,
                    passed=ok,
                    answer=answer,
                    refs=sources,
                    ms=item["ms"],
                    mode=item["mode"],
                )
            )
            if not ok:
                print("FAIL", question, answer)
    print("Passed", sum(r["passed"] for r in results), "of", len(results))
    Path("evaluation.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return all(r["passed"] for r in results)


def benchmark():
    from retrieval import index

    samples = []
    try:
        questions = [q for q, _, _, refs in CASES if refs]
        index.search(questions[0])
        for i, q in enumerate(questions * 3):
            pair = {"question": q}
            for refresh in [True, False] if i % 2 == 0 else [False, True]:
                start = perf_counter()
                hits = index.search(q, refresh=refresh)
                label = "rebuild" if refresh else "cached"
                pair[label] = round((perf_counter() - start) * 1000, 3)
                pair[label + "_top"] = hits[0]["id"]
            assert pair["cached_top"] == pair["rebuild_top"]
            samples.append(pair)
    finally:
        index.close()
    before, after = [median(r[k] for r in samples) for k in ("rebuild", "cached")]
    report = dict(
        pairs=len(samples),
        rebuild_ms=before,
        cached_ms=after,
        reduction_pct=round((1 - after / before) * 100, 1),
    )
    print(report)
    Path("benchmark.json").write_text(
        json.dumps(dict(report, samples=samples), ensure_ascii=False, indent=2),
        encoding="utf8",
    )


if __name__ == "__main__":
    if "--benchmark" in sys.argv:
        benchmark()
    elif not evaluate():
        sys.exit(1)
