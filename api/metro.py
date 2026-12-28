"""Stateless preview function. No mutable session or external network calls."""
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
from urllib.parse import parse_qsl, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services/core"))
from resqgrid.metro import frame, query
from resqgrid.domain import DomainError


class handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            params = dict(parse_qsl(urlsplit(self.path).query, max_num_fields=8))
            payload = query(params)
        except ValueError as error:
            self.send_json(422, {"message": str(error)})
            return
        self.send_json(200, payload)

    def do_POST(self):
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"message": "Expected application/json"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 4096:
                self.send_json(413, {"message": "Replay request exceeds the size limit"})
                return
            payload = json.loads(self.rfile.read(size))
            result = frame(payload)
        except DomainError as error:
            self.send_json(409 if error.code == "CONFLICT" else 422, {"message": str(error)})
            return
        except (ValueError, RecursionError):
            self.send_json(422, {"message": "Invalid replay JSON"})
            return
        self.send_json(200, result)
