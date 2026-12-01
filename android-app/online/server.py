"""Read-only initial service. No fabricated events. Deploy behind HTTPS."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, os
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/health", "/v1/state"):
            self.send_error(404)
            return
        body = json.dumps({"schema": 1, "service": "kiara-online", "ready": True, "live": [], "history": [], "agenda": [], "next": "Nenhum horário publicado"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
