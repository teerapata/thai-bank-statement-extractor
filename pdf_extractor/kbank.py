"""Parser ธนาคารกสิกรไทย (KBANK) — รองรับทั้งสเตทเมนต์ภาษาอังกฤษและภาษาไทย

Layout (พิกัด x เหมือนกันทั้งสองภาษา):
  date | time | code(Descriptions) | withdrawal/deposit | balance | channel | details
คำอธิบาย (details) อาจตัดขึ้นบรรทัดใหม่ -> ต่อท้ายฟิลด์เดิมตามคอลัมน์
"""
from __future__ import annotations

import re

from .common import group_lines, bucket, clean_num

_DATE_TOK = re.compile(r"\d{2}-\d{2}-\d{2}")   # ค้นในคอลัมน์วันที่ (เลี่ยงเศษข้อความหัว/ท้ายหน้า)

BANK_NAME = "ธนาคารกสิกรไทย จำกัด (มหาชน)"

COLUMNS = {           # สเตทเมนต์เต็มรูปแบบ (date@59 time@92)
    "date": (0, 78),
    "time": (78, 106),
    "code": (106, 205),
    "amount": (205, 300),
    "balance": (300, 352),
    "channel": (352, 431),
    "details": (431, 9999),
}

COLUMNS_KPLUS = {     # สเตทเมนต์รายเดือนจาก K PLUS — ทุกคอลัมน์เลื่อนไม่เท่ากัน (date@80 time@108)
    "date": (0, 94),
    "time": (94, 127),
    "code": (127, 200),
    "amount": (200, 290),
    "balance": (290, 342),
    "channel": (342, 390),
    "details": (390, 9999),
}

_LABELS = {  # (english, thai) สำหรับดึงข้อมูลหัวสเตทเมนต์
    "holder": r"(?:Account|ชื่อบัญชี)\s*(.+)",
    "account_no": r"(?:Account Number|เลขที่บัญชีเงินฝาก)\s*([\d\-]+)",
    "period": r"(?:Period|รอบระหว่างวันที่)\s*(\d{2}/\d{2}/\d{4}\s*-\s*\d{2}/\d{2}/\d{4})",
    "carried": r"(?:ENDING BALANCE|ยอดยกไป)\s*([\d,]+\.\d{2})",
}
_TOTAL_WD = re.compile(r"(?:TOTAL WITHDRAWAL|รวมถอนเงิน)\s*([\d,]+)\s*(?:ITEMS|รายการ)\s*([\d,]+\.\d{2})")
_TOTAL_DP = re.compile(r"(?:TOTAL DEPOSIT|รวมฝากเงิน)\s*([\d,]+)\s*(?:ITEMS|รายการ)\s*([\d,]+\.\d{2})")
_BEGIN = re.compile(r"(?:Beginning Balance|ยอดยกมา)")


def parse(pdf) -> dict:
    text = pdf.pages[0].extract_text() or ""
    head = _parse_header(text)
    columns = _pick_columns(pdf)

    txns: list[dict] = []
    opening = ""
    for page in pdf.pages:
        for line in group_lines(page.extract_words()):
            if not line:
                continue
            row = bucket(line, columns)
            m = _DATE_TOK.search(row["date"])
            if m:
                if _BEGIN.search(row["code"]) or (not row["amount"] and row["balance"]):
                    if not opening:                    # ยอดยกมา (รายการแรก)
                        opening = clean_num(row["balance"])
                    continue
                if not row["amount"] or not row["balance"]:
                    continue
                txns.append({
                    "date": m.group(0),
                    "time": row["time"],
                    "code": row["code"],
                    "description": row["details"],
                    "channel": row["channel"],
                    "debit_credit": clean_num(row["amount"]),
                    "balance": clean_num(row["balance"]),
                })
            elif txns and (row["details"] or row["channel"]):
                # บรรทัดต่อเนื่อง (คำอธิบายตัดขึ้นบรรทัดใหม่)
                if row["details"]:
                    txns[-1]["description"] = (txns[-1]["description"] + " " + row["details"]).strip()
                if row["channel"]:
                    txns[-1]["channel"] = (txns[-1]["channel"] + " " + row["channel"]).strip()

    return {
        "bank": "KBANK",
        "extracted": {
            "bank_name": BANK_NAME,
            "account_holder": head.get("holder", ""),
            "account_no": head.get("account_no", ""),
            "period": head.get("period", ""),
            "balance_brought_forward": opening,
            "balance_carried_forward": head.get("carried", ""),
            "total_amount_debit": head.get("total_wd", ""),
            "total_amount_credit": head.get("total_dp", ""),
            "debit_items": head.get("wd_items", ""),
            "credit_items": head.get("dp_items", ""),
            "transactions": txns,
        },
    }


def _pick_columns(pdf) -> dict:
    """เลือกชุดคอลัมน์จากตำแหน่ง x ของวันที่รายการแรก (สองเลย์เอาต์วางคอลัมน์ไม่ตรงกัน)"""
    for page in pdf.pages:
        for line in group_lines(page.extract_words()):
            for w in line:
                if _DATE_TOK.fullmatch(w["text"]):
                    cx = (w["x0"] + w["x1"]) / 2
                    return COLUMNS if cx < COLUMNS["date"][1] else COLUMNS_KPLUS
    return COLUMNS


def _parse_header(text: str) -> dict:
    out: dict = {}
    for key, pat in _LABELS.items():
        m = re.search(pat, text)
        if m:
            out[key] = m.group(1).strip()
    if "holder" in out:  # ตัด token ที่ตามมา (ชื่อบัญชีมักอยู่บรรทัดเดียวกับ label)
        out["holder"] = out["holder"].split("\n")[0].strip()
    m = _TOTAL_WD.search(text)
    if m:
        out["wd_items"], out["total_wd"] = m.group(1).replace(",", ""), m.group(2)
    m = _TOTAL_DP.search(text)
    if m:
        out["dp_items"], out["total_dp"] = m.group(1).replace(",", ""), m.group(2)
    return out
