"""Plays automatio.ai: writes down every request and answers by the model in the question."""
import http.server
import json
import time

ANSWER = 'Nothing found about "Maker\'s" fault list for this exact model.\n1. Clean the filter & check the fan (see https://example.com/manual?p=4&x=1).\n2. <b>Measure</b> the supply: 24 V \u00b1 10 %.'


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        with open("/ci/sent.jsonl", "a") as sent:
            sent.write(json.dumps({"path": self.path, "key": self.headers.get("Authorization"), "type": self.headers.get("Content-Type"), "body": body}) + "\n")
        code, reply = 200, {"status": "completed", "jobId": "j1", "result": ANSWER}
        if "SLOW-1" in body:
            time.sleep(25)
        if "LATE-1" in body:
            code, reply = 202, {"status": "running", "jobId": "j1", "timedOut": True}
        if "BROKE-1" in body:
            code, reply = 402, {"error": "no credits"}
        if "ODD-1" in body:
            reply = None
        if "test-key" not in (self.headers.get("Authorization") or ""):
            code, reply = 401, {"error": "key"}
        data = b"<html>busy</html>" if reply is None else json.dumps(reply).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


http.server.ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
