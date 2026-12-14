"""CLI: ดึงข้อมูลจาก PDF สเตทเมนต์ธนาคาร (เข้ารหัส) -> JSON

    python extract_pdf.py statement.pdf
    python extract_pdf.py statement.pdf --password 01011990 -o out.json
"""
from __future__ import annotations

import argparse
import json
import sys

from pdf_extractor import extract_statement


def main() -> int:
    ap = argparse.ArgumentParser(description="ดึงข้อมูลสเตทเมนต์ธนาคารจาก PDF -> JSON")
    ap.add_argument("pdf", help="ที่อยู่ไฟล์ PDF")
    ap.add_argument("-p", "--password", help="รหัสผ่าน (ปล่อยว่าง = เดาจากชื่อไฟล์)")
    ap.add_argument("-o", "--out", help="บันทึกลงไฟล์ JSON (ปล่อยว่าง = พิมพ์ออกจอ)")
    args = ap.parse_args()

    try:
        data = extract_statement(args.pdf, args.password)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        n = len(data["extracted"]["transactions"])
        print(f"บันทึกแล้ว: {args.out}  ({data['bank']}, {n} รายการ)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
