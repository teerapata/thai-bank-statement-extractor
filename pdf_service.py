"""Glue: รับ PDF เป็น bytes (เช่นจากการอัปโหลด) -> JSON

เดารหัสผ่านจากชื่อไฟล์ เขียนไฟล์ชั่วคราว แล้วเรียก extract_statement()
ใช้เมื่อไม่มีไฟล์บนดิสก์ ถ้ามีพาธอยู่แล้วเรียก pdf_extractor.extract_statement() ตรง ๆ ได้เลย
"""
from __future__ import annotations

import os
import re
import tempfile

from pdf_extractor import extract_statement


def password_from_filename(filename: str) -> str | None:
    """เดารหัสผ่านจากเลขในชื่อไฟล์ — เลือกกลุ่มตัวเลขที่ยาวที่สุด (มักเป็นวันเกิด DDMMYYYY)"""
    runs = re.findall(r"\d+", filename or "")
    if not runs:
        return None
    return max(runs, key=len)


def extract(filename: str, pdf_bytes: bytes, password: str | None = None) -> dict:
    """PDF bytes -> dict ตาม schema เดียวกับ extract_statement()"""
    if password is None:
        password = password_from_filename(filename)

    # เขียนไฟล์ชั่วคราวเพื่อส่งพาธให้ extractor (รองรับ PDF ที่ต้องเปิดด้วยพาธ)
    fd, path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as fp:
            fp.write(pdf_bytes)
        return extract_statement(path, password=password)
    finally:
        os.unlink(path)
