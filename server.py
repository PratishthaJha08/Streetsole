"""StreetSole Full-Stack Footwear E-Commerce Server.

Run with:
    python server.py
"""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from backend import api, config, db

# Ensure modern MIME types work cleanly on Windows
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/svg+xml", ".svg")


class StreetSoleHandler(BaseHTTPRequestHandler):
    server_version = "StreetSole/1.0"

    def log_message(self, format: str, *args) -> None:
        print(f"[StreetSole] {self.address_string()} - {format % args}")

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")

    def _handle_api(self, method: str) -> None:
        parsed = urlsplit(self.path)
        content_length = int(self.headers.get("Content-Length") or "0")
        raw_body = self.rfile.read(content_length) if content_length > 0 else b""
        hdrs = {k: v for k, v in self.headers.items()}
        resp = api.dispatch_api(method, parsed.path, parsed.query, hdrs, raw_body)
        encoded = json.dumps(resp.payload, ensure_ascii=False).encode("utf-8")
        self.send_response(resp.status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        for ck in resp.cookies:
            self.send_header("Set-Cookie", ck)
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(encoded)

    def _serve_file(self, file_path: Path, cache_seconds: int = 3600) -> None:
        try:
            data = file_path.read_bytes()
        except OSError:
            self.send_error(404, "File not found")
            return
        mime, _ = mimetypes.guess_type(str(file_path))
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", f"public, max-age={cache_seconds}" if cache_seconds > 0 else "no-cache")
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(data)

    def _handle_static(self) -> None:
        parsed = urlsplit(self.path)
        rel = parsed.path.lstrip("/")

        # Serve admin-uploaded images from uploads/
        if parsed.path.startswith("/uploads/"):
            name = Path(parsed.path).name
            target = (config.UPLOADS_DIR / name).resolve()
            if config.UPLOADS_DIR.resolve() in target.parents and target.is_file():
                self._serve_file(target, cache_seconds=86400)
                return
            self.send_error(404, "Image not found")
            return

        # Serve static assets from public/
        if rel:
            candidate = (config.PUBLIC_DIR / rel).resolve()
            if config.PUBLIC_DIR.resolve() in candidate.parents and candidate.is_file():
                max_age = 3600 if any(rel.startswith(p) for p in ("assets/", "css/", "js/")) else 0
                if rel.endswith(".js") or rel.endswith(".css"):
                    max_age = 0  # fresh updates during local dev
                self._serve_file(candidate, cache_seconds=max_age)
                return

        # SPA fallback for all 20+ clean URL routes
        index_file = config.PUBLIC_DIR / "index.html"
        if index_file.is_file():
            self._serve_file(index_file, cache_seconds=0)
            return
        self.send_error(404, "StreetSole frontend not found")

    def do_GET(self) -> None:
        if self.path.startswith("/api/"):
            self._handle_api("GET")
        else:
            self._handle_static()

    def do_POST(self) -> None:
        self._handle_api("POST")

    def do_PUT(self) -> None:
        self._handle_api("PUT")

    def do_PATCH(self) -> None:
        self._handle_api("PATCH")

    def do_DELETE(self) -> None:
        self._handle_api("DELETE")


def main() -> None:
    db.init_db()
    server = ThreadingHTTPServer((config.HOST, config.PORT), StreetSoleHandler)
    print(f"============================================================")
    print(f"  StreetSole Footwear Storefront running!")
    print(f"  URL       : http://{config.HOST}:{config.PORT}")
    print(f"  Database  : {config.DB_PATH}")
    print(f"  Payments  : {'Razorpay Live/Test API' if config.RAZORPAY_LIVE_CONFIGURED else 'Razorpay Test Mode Simulator (HMAC Verified)'}")
    print(f"  COD       : {'Enabled' if config.COD_ENABLED else 'Disabled'}")
    print(f"============================================================")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down StreetSole server...")
        server.server_close()


if __name__ == "__main__":
    main()
