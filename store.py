import os
from pathlib import Path
import mysql.connector

ROOT = Path(__file__).resolve().parent
SITES = ["美国", "英国", "德国", "日本"]
RULES = [
    (
        "R1",
        "普通退款申请条件",
        "申请时距签收不超过 168 小时、商品未使用且商品与配件齐全，才满足普通退款申请条件。超过 168 小时转人工审核。",
    ),
    (
        "R2",
        "质量问题与举证",
        "商品存在质量问题或破损时，请提供订单编号、问题说明和相关照片，由人工售后审核。仅凭描述无法判定通过。",
    ),
    (
        "R3",
        "退款到账时间",
        "退款审核通过后，款项预计在 3 至 5 个工作日内原路退回。时间从审核通过后计算。",
    ),
    (
        "R4",
        "退款资格与未规定事项",
        "核对普通退款资格需要签收时间、申请时间、使用情况以及商品和配件是否齐全。退货运费承担方和会员专属退款政策均未规定，请转人工确认。",
    ),
    (
        "L1",
        "跨境包裹物流停滞",
        "物流轨迹连续 7 个自然日没有更新时，提交运单号和最后一条物流记录，由物流专员向承运商发起查件。",
    ),
    (
        "L2",
        "清关与进口税费",
        "以结算页的税费标记为准。已预缴订单若被重复收税，请保留税单与付款凭证，提交客服核查。未预缴订单由收件人按照清关通知办理。",
    ),
    (
        "L3",
        "发货后变更地址",
        "发货前可在订单页申请修改地址。发货后需联系客服向承运商申请拦截，无法保证改址成功。",
    ),
    (
        "L4",
        "签收异常与丢件",
        "物流显示已签收但未收到包裹时，先核对代收点和收件地址，再提供运单号，申请签收凭证核查。",
    ),
]


def seed():
    import random

    rng = random.Random(202612)
    orders = [
        ("101", "2026-11", "美国", 199, 0),
        ("102", "2026-11", "德国", 89, 1),
        ("103", "2026-11", "美国", 199, 1),
        ("104", "2026-11", "英国", 999, 0),
        ("105", "2026-11", "日本", 89, 0),
        ("106", "2026-12", "美国", 29, 1),
    ]
    for month in range(1, 13):
        for index in range(62 + month * 5):
            site = rng.choices(SITES, weights=[42, 25, 19, 14])[0]
            refunded = int(month < 11 and rng.random() < 0.075)
            orders.append(
                (
                    f"T{month:02}{index:03}",
                    f"2026-{month:02}",
                    site,
                    rng.choice([69, 99, 129, 189, 259, 369, 499, 699]),
                    refunded,
                )
            )
    with connect() as db, db.cursor() as cur:
        cur.execute(
            "CREATE TABLE IF NOT EXISTS orders (id VARCHAR(32) PRIMARY KEY, period CHAR(7), site VARCHAR(16), amount INT, refunded BOOLEAN, INDEX(period,site))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS rules (id CHAR(2) PRIMARY KEY, title VARCHAR(80), body TEXT, version VARCHAR(16))"
        )
        cur.executemany("INSERT IGNORE INTO orders VALUES (%s,%s,%s,%s,%s)", orders)
        cur.executemany(
            "INSERT IGNORE INTO rules VALUES (%s,%s,%s,%s)",
            [(*r, "v1.0") for r in RULES],
        )
        db.commit()


def rows(sql, args=()):
    with connect() as db, db.cursor(dictionary=True) as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def rules():
    return rows("SELECT * FROM rules ORDER BY id")


def orders(period, site=""):
    return rows(
        "SELECT * FROM orders WHERE period=%s AND (%s='' OR site=%s) ORDER BY refunded DESC, id",
        (period, site, site),
    )


def connect():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "13316")),
        user="trade",
        database="trade_demo",
        connection_timeout=4,
        password=os.getenv("DB_PASSWORD")
        or (ROOT / ".local/db_password").read_text().strip(),
    )
