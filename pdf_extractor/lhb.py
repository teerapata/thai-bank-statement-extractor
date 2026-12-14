"""Parser ธนาคารแลนด์ แอนด์ เฮ้าส์ (LHB) — e-Statement

แต่ละรายการกินสองบรรทัด:
  บรรทัด 1: txn date | eff date | code | withdrawal(-)/deposit(+) | balance | channel
  บรรทัด 2: time | description   (คำอธิบายอาจตัดลงบรรทัดถัดไป)
ไม่มียอดยกมา/ยอดรวมในสเตทเมนต์ -> คำนวณยอดยกมาจากรายการแรก (balance - จำนวนเงินมีเครื่องหมาย)
"""
from __future__ import annotations

import re

from .common import group_lines, bucket, clean_num, NUM

BANK_NAME = "ธนาคารแลนด์ แอนด์ เฮ้าส์ จำกัด (มหาชน)"

COLUMNS = {
    "date": (0, 90),
    "effdate": (90, 140),
    "code": (140, 300),
    "amount": (300, 445),
    "balance": (445, 515),
    "channel": (515, 9999),
}

_DATE = re.compile(r"\d{2}/\d{2}/\d{4}")
_TIME = re.compile(r"^\d{2}:\d{2}$")


def parse(pdf) -> dict:
    text = pdf.pages[0].extract_text() or ""
    holder = _find(text, r"((?:น\.ส\.|นาย|นาง)\s+[^\d\n]+)")
    account_no = _find(text, r"(\d{3}-\d-\d{5}-\d)")
    period = _find(text, r"(\d{2}/\d{2}/\d{4}\s*-\s*\d{2}/\d{2}/\d{4})")

    txns: list[dict] = []
    for page in pdf.pages:
        for line in group_lines(page.extract_words()):
            if not line:
                continue
            first = line[0]["text"]
            row = bucket(line, COLUMNS)
            md = _DATE.search(row["date"])
            if md:                                     # บรรทัดหัวรายการ
                amt = row["amount"]
                txns.append({
                    "date": _to_ddmmyy(md.group(0)),
                    "time": "",
                    "code": row["code"],
                    "description": "",
                    "channel": row["channel"],
                    "debit_credit": clean_num(amt),
                    "balance": clean_num(row["balance"]),
                    "_sign": -1 if "-" in amt else 1,
                })
            elif txns and _TIME.match(first):          # บรรทัดเวลา + คำอธิบาย
                txns[-1]["time"] = first
                txns[-1]["description"] = row["code"].strip()
            elif txns and row["code"]:                 # คำอธิบายตัดลงบรรทัดถัดไป
                txns[-1]["description"] = (txns[-1]["description"] + " " + row["code"]).strip()

    opening = ""
    if txns:
        first = txns[0]
        bal = float(first["balance"].replace(",", "")) if first["balance"] else 0.0
        amt = float(first["debit_credit"].replace(",", "")) if first["debit_credit"] else 0.0
        opening = f"{bal - first['_sign'] * amt:,.2f}"
    for t in txns:
        t.pop("_sign", None)

    return {
        "bank": "LHB",
        "extracted": {
            "bank_name": BANK_NAME,
            "account_holder": holder,
            "account_no": account_no,
            "period": period,
            "balance_brought_forward": opening,
            "balance_carried_forward": txns[-1]["balance"] if txns else "",
            "transactions": txns,
        },
    }


def _find(text: str, pat: str) -> str:
    m = re.search(pat, text)
    return m.group(1).strip() if m else ""


def _to_ddmmyy(d: str) -> str:                          # 02/01/2024 -> 02-01-24
    dd, mm, yyyy = d.split("/")
    return f"{dd}-{mm}-{yyyy[2:]}"
