"""POST /api/extract  body: {"filename", "data_base64", "password"?} -> JSON

ตัวอย่าง serverless function (Vercel Python runtime) ที่ห่อ pdf_service ให้เรียกผ่าน HTTP
ต้องตั้ง env EXTRACT_TOKEN แล้วส่ง header: Authorization: Bearer <EXTRACT_TOKEN>
ไม่ตั้ง env = ปิดบริการ (fail closed) ดีกว่าเปิดให้ใครก็ส่งสเตทเมนต์เข้ามาได้

ขนาด body ของ Vercel จำกัด 4.5 MB และ base64 ทำให้ใหญ่ขึ้น ~33%
=> PDF จริงไม่ควรเกิน ~3.3 MB
"""
import base64
import binascii
import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pdf_service

TOKEN = os.environ.get("EXTRACT_TOKEN")


class handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def _authed(self) -> bool:
        if not TOKEN:
            self._json(503, {"error": "server has no EXTRACT_TOKEN set"})
            return False
        if not hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {TOKEN}"):
            self._json(401, {"error": "invalid token"})
            return False
        return True

    def do_POST(self):
        # อ่าน body ให้จบก่อนตอบทุกกรณี ไม่งั้น client ที่ยังอัปโหลดอยู่จะเจอ connection reset
        try:
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        except ValueError:
            return self._json(400, {"error": "bad Content-Length"})

        if not self._authed():
            return

        try:
            payload = json.loads(raw or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"error": "body is not valid JSON"})

        try:
            pdf_bytes = base64.b64decode(payload.get("data_base64", ""))
        except (binascii.Error, ValueError):
            return self._json(400, {"error": "data_base64 is not valid base64"})
        if not pdf_bytes:
            return self._json(400, {"error": "no PDF in request"})

        try:
            result = pdf_service.extract(
                payload.get("filename", ""), pdf_bytes, payload.get("password") or None)
        except ValueError as e:
            return self._json(422, {"error": str(e)})
        return self._json(200, result)
