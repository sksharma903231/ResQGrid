"""Read-only standalone traffic laboratory on the hosted preview."""
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services/core"))
from resqgrid.traffic_demo import traffic_demo


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps(traffic_demo()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
