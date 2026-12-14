"""ยูทิลิตี้ร่วม: จัดกลุ่ม word เป็นบรรทัด, แบ่งคอลัมน์ด้วยพิกัด x, แปลงวันที่/ตัวเลข

แต่ละธนาคารมี layout ต่างกัน จึงแยก parser คนละไฟล์ (kbank/lhb/ttb) โดยใช้ตัวช่วยที่นี่
"""
from __future__ import annotations

import re
from collections import defaultdict

NUM = re.compile(r"[-+]?[\d,]+\.\d{2}")          # 1,234.56 / -658.00 / +144.00
DATE_DMY = re.compile(r"^\d{2}[-/]\d{2}[-/]\d{2,4}$")

THAI_MONTHS = {
    "ม.ค.": 1, "ก.พ.": 2, "มี.ค.": 3, "เม.ย.": 4, "พ.ค.": 5, "มิ.ย.": 6,
    "ก.ค.": 7, "ส.ค.": 8, "ก.ย.": 9, "ต.ค.": 10, "พ.ย.": 11, "ธ.ค.": 12,
}


def group_lines(words, tol: int = 3):
    """จัดกลุ่ม word ที่อยู่บรรทัดเดียวกัน (top ใกล้กัน) -> list ของบรรทัด เรียงบนลงล่าง"""
    rows = defaultdict(list)
    for w in words:
        rows[round(w["top"] / tol)].append(w)
    out = []
    for key in sorted(rows):
        out.append(sorted(rows[key], key=lambda w: w["x0"]))
    return out


def bucket(line, columns: dict[str, tuple[float, float]]) -> dict[str, str]:
    """แบ่ง word ในบรรทัดเข้าคอลัมน์ตามจุดกึ่งกลาง x -> {ชื่อคอลัมน์: ข้อความ}"""
    cols: dict[str, list] = {name: [] for name in columns}
    for w in line:
        cx = (w["x0"] + w["x1"]) / 2
        for name, (lo, hi) in columns.items():
            if lo <= cx < hi:
                cols[name].append(w["text"])
                break
    return {name: " ".join(parts) for name, parts in cols.items()}


def clean_num(s: str) -> str:
    """'-658.00' / '+144.00' -> '658.00' (ตัดเครื่องหมาย, คงคอมมา)"""
    m = NUM.search(s or "")
    return m.group(0).lstrip("+-") if m else ""


def to_ddmmyy(day: int, month: int, year: int) -> str:
    """-> 'DD-MM-YY' ให้ตรง format ที่ adapter ของ KBANK ใช้ (%d-%m-%y)"""
    return f"{day:02d}-{month:02d}-{year % 100:02d}"
