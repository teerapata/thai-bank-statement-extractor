"""ตัวแยกข้อมูลสเตทเมนต์ธนาคารไทยจาก PDF -> JSON

    from pdf_extractor import extract_statement
    data = extract_statement("statement.pdf")          # password เดาจากชื่อไฟล์

เพิ่มธนาคารใหม่ = เพิ่มโมดูล parser แล้วลงทะเบียนใน _PARSERS + _detect()
"""
from __future__ import annotations

import re

import pdfplumber

from . import kbank, lhb, ttb, scb

_PARSERS = {"KBANK": kbank.parse, "LHB": lhb.parse, "TTB": ttb.parse, "SCB": scb.parse}


def password_from_name(path: str) -> str | None:
    """รหัสผ่าน = กลุ่มตัวเลขในชื่อไฟล์ (มักเป็นวันเกิด DDMMYYYY) — เลือกกลุ่มที่ยาวสุด"""
    groups = re.findall(r"\d{4,}", path.rsplit("/", 1)[-1])
    return max(groups, key=len) if groups else None


def _open(path: str, password: str | None):
    """เปิด PDF ที่เข้ารหัส — ลองรหัสจากชื่อไฟล์ทุกกลุ่ม (ยาว->สั้น) ถ้าไม่ระบุ"""
    if password:
        candidates = [password]
    else:
        groups = re.findall(r"\d{4,}", path.rsplit("/", 1)[-1])
        candidates = sorted(set(groups), key=len, reverse=True) or [""]
    last_err = None
    for pw in candidates:
        try:
            pdf = pdfplumber.open(path, password=pw)
            _ = pdf.pages[0]
            return pdf
        except Exception as e:            # รหัสผิด -> ลองกลุ่มถัดไป
            last_err = e
    raise ValueError(f"เปิด PDF ไม่ได้ (รหัสผ่านผิด?): {last_err}")


def _detect(pdf) -> str:
    text = pdf.pages[0].extract_text() or ""
    if "ttbbank" in text or "ทีทีบี" in text:
        return "TTB"
    if "e-Statement" in text or "แลนด์ แอนด์ เฮ้าส์" in text:
        return "LHB"
    # SCB ต้องเช็คก่อน KBANK เพราะ "กสิกรไทย" อาจโผล่ในคำอธิบายรายการของ SCB
    if "ไทยพาณิชย์" in text or "SIAM COMMERCIAL" in text:
        return "SCB"
    if "DD.048" in text or "กสิกรไทย" in text or "K PLUS" in text:
        return "KBANK"
    raise ValueError("ไม่รู้จักธนาคารของ PDF นี้ — ยังไม่มี parser รองรับ")


def extract_statement(pdf_path: str, password: str | None = None) -> dict:
    """PDF สเตทเมนต์ (เข้ารหัสหรือไม่ก็ได้) -> dict

    password=None -> เดาจากตัวเลขในชื่อไฟล์ (กลุ่มยาวสุด)
    ถ้าเป็นไฟล์สแกน (ไม่มีข้อความให้ดึง) หรือ parse ไม่ได้ -> ValueError
    """
    with _open(pdf_path, password) as pdf:
        if not (pdf.pages[0].extract_text() or "").strip():
            raise ValueError(
                "PDF นี้ไม่มีข้อความให้ดึง (น่าจะเป็นไฟล์สแกน/รูปภาพ) — ต้องใช้ OCR ซึ่งยังไม่รองรับ"
            )
        return _PARSERS[_detect(pdf)](pdf)


# alias เดิม
extract = extract_statement
