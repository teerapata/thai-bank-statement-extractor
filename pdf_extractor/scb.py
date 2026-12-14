"""Parser ธนาคารไทยพาณิชย์ (SCB) — ใบแจ้งรายการบัญชีออมทรัพย์

Layout ตารางคล้าย KBANK แต่คำอธิบายอยู่คนละบรรทัด (เยื้องลง ~2px):
  date | time | code | channel | debit/credit | balance | description
รายการเรียงเก่า->ใหม่ (ไม่ต้องกลับลำดับ) ; ทิศทางเข้า/ออกคำนวณจากผลต่าง balance ใน adapter
ไม่มีบรรทัด CARRIED FORWARD -> ยอดยกไป = balance ของรายการสุดท้าย
"""
from __future__ import annotations

import re

from .common import group_lines, bucket, clean_num

BANK_NAME = "ธนาคารไทยพาณิชย์ จำกัด (มหาชน)"

COLUMNS = {
    "date": (0, 66),
    "time": (66, 100),
    "code": (100, 140),
    "channel": (140, 205),
    "amount": (205, 305),
    "balance": (305, 385),
    "description": (385, 9999),
}

_DATE_TOK = re.compile(r"\d{2}/\d{2}/\d{2}")   # DD/MM/YY (ปี ค.ศ. 2 หลัก)
_BROUGHT = re.compile(r"BROUGHT FORWARD\)?\s*([\d,]+\.\d{2})")
_TOTAL_DB = re.compile(r"TOTAL AMOUNTS \(Debit\)\s*([\d,]+\.\d{2})")
_TOTAL_CR = re.compile(r"TOTAL AMOUNTS \(Credit\)\s*([\d,]+\.\d{2})")
_ITEMS = re.compile(r"TOTAL ITEMS\s*([\d,]+)\s+([\d,]+)")


def parse(pdf) -> dict:
    text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    holder = _find(text, r"((?:นาย|นาง|น\.ส\.)\s+[^\d\n]+)")
    account_no = _find(text, r"(\d{3}-\d{6}-\d)")
    period = _find(text, r"(\d{2}/\d{2}/\d{4}\s*-\s*\d{2}/\d{2}/\d{4})")
    opening = _find(text, _BROUGHT.pattern)
    db = _TOTAL_DB.search(text)
    cr = _TOTAL_CR.search(text)
    it = _ITEMS.search(text)

    txns: list[dict] = []
    for page in pdf.pages:
        for line in group_lines(page.extract_words()):
            if not line:
                continue
            row = bucket(line, COLUMNS)
            m = _DATE_TOK.search(row["date"])
            if m:
                if not row["amount"] or not row["balance"]:
                    continue
                txns.append({
                    "date": m.group(0).replace("/", "-"),
                    "time": row["time"],
                    "code": row["code"],
                    "description": row["description"],
                    "channel": row["channel"],
                    "debit_credit": clean_num(row["amount"]),
                    "balance": clean_num(row["balance"]),
                })
            elif txns and row["description"]:          # คำอธิบายบรรทัดถัดไป
                txns[-1]["description"] = (txns[-1]["description"] + " " + row["description"]).strip()

    return {
        "bank": "SCB",
        "extracted": {
            "bank_name": BANK_NAME,
            "account_holder": holder,
            "account_no": account_no,
            "period": period,
            "balance_brought_forward": opening,
            "balance_carried_forward": txns[-1]["balance"] if txns else "",
            "total_amount_debit": db.group(1) if db else "",
            "total_amount_credit": cr.group(1) if cr else "",
            "debit_items": it.group(1).replace(",", "") if it else "",
            "credit_items": it.group(2).replace(",", "") if it else "",
            "transactions": txns,
        },
    }


def _find(text: str, pat: str) -> str:
    m = re.search(pat, text)
    return m.group(1).strip() if m else ""
