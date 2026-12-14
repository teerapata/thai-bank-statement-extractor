"""Parser ธนาคารทหารไทยธนชาต (TTB) — สเตทเมนต์ออมทรัพย์แบบมีรายละเอียด

Layout บรรทัดเดียวต่อรายการ:
  date(DD ThMon YY-BE) | time | code | channel | amount(+/-) | balance | details
รายการเรียงใหม่->เก่า จึงต้องกลับลำดับให้เก่า->ใหม่ ให้ balance-delta ใน adapter ถูกต้อง
ปีเป็น พ.ศ. 2 หลัก, เดือนย่อภาษาไทย
"""
from __future__ import annotations

import re

from .common import group_lines, bucket, clean_num, THAI_MONTHS, to_ddmmyy

BANK_NAME = "ธนาคารทหารไทยธนชาต จำกัด (มหาชน)"

COLUMNS = {
    "date": (0, 78),
    "time": (78, 108),
    "code": (108, 200),
    "channel": (200, 275),
    "amount": (275, 360),
    "balance": (360, 434),
    "details": (434, 9999),
}

_DATE = re.compile(r"^\d{1,2}$")
_TOTAL_WD = re.compile(r"รวมถอนเงิน\s*([\d,]+)\s*รายการ\s*([\d,]+\.\d{2})")
_TOTAL_DP = re.compile(r"รวมฝากเงิน\s*([\d,]+)\s*รายการ\s*([\d,]+\.\d{2})")


def parse(pdf) -> dict:
    text = pdf.pages[0].extract_text() or ""
    account_no = _find(text, r"(\d{3}-\d-\d{5}-\d)")
    holder = _find(text, r"นาย\s+\S.+|นาง\s+\S.+|น\.ส\.\s+\S.+")
    period = _thai_period(text)
    wd = _TOTAL_WD.search(text)
    dp = _TOTAL_DP.search(text)

    txns: list[dict] = []
    for page in pdf.pages:
        for line in group_lines(page.extract_words()):
            if not line:
                continue
            row = bucket(line, COLUMNS)
            date = _thai_date(row["date"])
            if not date or not row["amount"] or not row["balance"]:
                continue
            txns.append({
                "date": date,
                "time": row["time"],
                "code": row["code"],
                "description": row["details"],
                "channel": row["channel"],
                "debit_credit": clean_num(row["amount"]),
                "balance": clean_num(row["balance"]),
            })

    txns.reverse()                                     # เก่า -> ใหม่
    opening = ""
    if txns:
        raw = _first_amount_sign(pdf)                  # เครื่องหมายของรายการที่เก่าที่สุด
        first = txns[0]
        bal = float(first["balance"].replace(",", ""))
        amt = float(first["debit_credit"].replace(",", "")) if first["debit_credit"] else 0.0
        opening = f"{bal - raw * amt:,.2f}"

    return {
        "bank": "TTB",
        "extracted": {
            "bank_name": BANK_NAME,
            "account_holder": holder,
            "account_no": account_no,
            "period": period,
            "balance_brought_forward": opening,
            "balance_carried_forward": txns[-1]["balance"] if txns else "",
            "total_amount_debit": wd.group(2) if wd else "",
            "total_amount_credit": dp.group(2) if dp else "",
            "debit_items": wd.group(1).replace(",", "") if wd else "",
            "credit_items": dp.group(1).replace(",", "") if dp else "",
            "transactions": txns,
        },
    }


def _thai_date(s: str) -> str:
    """'13 ต.ค. 68' -> '13-10-25' (พ.ศ.2 หลัก -> ค.ศ.2 หลัก)"""
    parts = s.split()
    if len(parts) != 3 or not _DATE.match(parts[0]) or parts[1] not in THAI_MONTHS:
        return ""
    day, month, be2 = int(parts[0]), THAI_MONTHS[parts[1]], int(parts[2])
    return to_ddmmyy(day, month, (2500 + be2) - 543)


def _thai_period(text: str) -> str:
    # label 'รอบระหว่างวันที่' มักมี glyph เพี้ยน ((cid:...)) จึงจับเฉพาะรูปแบบ 'วัน เดือน ปี - วัน เดือน ปี'
    m = re.search(r"(\d{1,2})\s+(\S+)\s+(\d{2})\s*-\s*(\d{1,2})\s+(\S+)\s+(\d{2})", text)
    if not m:
        return ""
    d1, m1, y1, d2, m2, y2 = m.groups()
    if m1 not in THAI_MONTHS or m2 not in THAI_MONTHS:
        return ""
    a = f"{int(d1):02d}/{THAI_MONTHS[m1]:02d}/{2500 + int(y1) - 543}"
    b = f"{int(d2):02d}/{THAI_MONTHS[m2]:02d}/{2500 + int(y2) - 543}"
    return f"{a} - {b}"


def _first_amount_sign(pdf) -> int:
    """หาเครื่องหมาย (+/-) ของรายการที่พิมพ์เป็นบรรทัดสุดท้าย (= เก่าที่สุด)"""
    sign = 1
    for page in pdf.pages:
        for line in group_lines(page.extract_words()):
            row = bucket(line, COLUMNS)
            if _thai_date(row["date"]) and row["amount"]:
                sign = -1 if "-" in row["amount"] else 1
    return sign


def _find(text: str, pat: str) -> str:
    m = re.search(pat, text)
    return m.group(0).strip() if m else ""
