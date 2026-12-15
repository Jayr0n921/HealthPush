# -*- coding: utf-8 -*-
"""接收 HealthPush 推来的健康数据，存成 jsonl"""
import json
import os
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = r"D:\小鱼的办公室\05_生活\健康"
os.makedirs(ROOT, exist_ok=True)


def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(n)
        try:
            d = json.loads(body.decode("utf-8"))
        except Exception:
            d = {"raw": body.decode("utf-8", "ignore")[:500]}
        day = datetime.now().strftime("%Y-%m-%d")
        path = os.path.join(ROOT, f"health_{day}.jsonl")
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
        log(f"{self.client_address[0]} -> {str(d)[:200]}")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write("health receiver ok".encode("utf-8"))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    log(f"listening 0.0.0.0:{port}")
    HTTPServer(("0.0.0.0", port), H).serve_forever()
