"""Puter.js Live Preview Server with Single-Page Application (SPA) routing fallback.

Serves the production build from frontend/dist on port 3000 with clean URL routing.
"""

import http.server
import socket
import socketserver
import sys
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "frontend" / "dist"
INDEX_FILE = DIST_DIR / "index.html"
PORT = 3000
BACKEND_URL = "http://127.0.0.1:8000"


class SPAServerHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST_DIR), **kwargs)

    def address_string(self):
        # Disable slow Windows reverse DNS lookups to drop latency from 2000ms to <2ms!
        return self.client_address[0]

    def _proxy_to_backend(self):
        target = f"{BACKEND_URL}{self.path}"
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len) if content_len > 0 else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length")}
        try:
            req = urllib.request.Request(target, data=body, headers=headers, method=self.command)
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.send_response(resp.status)
                for hk, hv in resp.getheaders():
                    self.send_header(hk, hv)
                self.end_headers()
                self.wfile.write(resp.read())
        except urllib.error.HTTPError as err:
            self.send_response(err.code)
            for hk, hv in err.headers.items():
                self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(err.read())
        except Exception as exc:
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(f'{{"detail": "Backend proxy error: {exc}"}}'.encode("utf-8"))

    def do_GET(self):
        if self.path.startswith("/api/"):
            self._proxy_to_backend()
            return
        req_path = (DIST_DIR / self.path.lstrip("/")).resolve()
        if not req_path.is_file() and not self.path.startswith("/api"):
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            self._proxy_to_backend()
            return
        self.send_response(405)
        self.end_headers()

    def do_PUT(self):
        if self.path.startswith("/api/"):
            self._proxy_to_backend()
            return
        self.send_response(405)
        self.end_headers()

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            self._proxy_to_backend()
            return
        self.send_response(405)
        self.end_headers()

    def do_PATCH(self):
        if self.path.startswith("/api/"):
            self._proxy_to_backend()
            return
        self.send_response(405)
        self.end_headers()

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()


class DualStackThreadingServer(socketserver.ThreadingTCPServer):
    address_family = socket.AF_INET6
    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def run_preview_server(port: int = PORT):
    if not INDEX_FILE.is_file():
        print(f"Error: {INDEX_FILE} not found. Run 'npm --prefix frontend run build' first.")
        sys.exit(1)

    print("=" * 60)
    print("  LegalCase AI - Puter.js Bilingual Intelligence Preview")
    print("=" * 60)
    print(f"Serving single-file app bundle from: {DIST_DIR}")
    print(f"URL: http://localhost:{port}")
    print("Features active:")
    print("  - Bilingual Hindi / English interface toggle (हिन्दी)")
    print("  - Puter.js v2 Free Multi-Model AI fallback (Claude/GPT/Gemini)")
    print("  - Statutory Crosswalk: IPC ↔ BNS, CrPC ↔ BNSS, IEA ↔ BSA")
    print("  - Native Hindi Legal Document NLP & Devanagari NER")
    print("  - 3-Tier Courtroom Simulator (District, High Court, Supreme Court)")
    print("  - AI Legal Pleadings Drafting Studio & Hearing Calendar (.ics)")
    print("  - Advocate Advocacy Scorecard & Performance Analytics")
    print("=" * 60)

    with DualStackThreadingServer(("::", port), SPAServerHandler) as httpd:
        print(f"Server listening on dual-stack IPv4/IPv6 port {port}. Press Ctrl+C to terminate.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nPreview server stopped.")


if __name__ == "__main__":
    port_arg = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    run_preview_server(port_arg)
