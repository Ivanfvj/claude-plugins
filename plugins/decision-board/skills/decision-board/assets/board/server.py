#!/usr/bin/env python3
"""Decision board: static files + /api/votes + /api/comments, stored in votes.json and comments.json."""
import json, os, threading, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOTES, COMMENTS = ROOT / "votes.json", ROOT / "comments.json"
MAX_BODY = 64 * 1024
LIMITS = {"key": 300, "note": 8000, "text": 4000, "anchor": 8000, "question": 2000}
lock = threading.Lock()


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False))
    os.replace(tmp, path)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > MAX_BODY:
            raise ValueError("body too large")
        body = json.loads(self.rfile.read(n))
        for k, limit in LIMITS.items():   # refuse, never cut: these are the human's words
            if len(str(body.get(k) or "")) > limit:
                raise ValueError(f"{k} too long")
        return body

    def do_GET(self):
        if self.path.startswith("/api/votes"):
            return self._json(read(VOTES))
        if self.path.startswith("/api/comments"):
            return self._json(read(COMMENTS))
        return super().do_GET()

    def guess_type(self, path):
        t = super().guess_type(path)
        return t + "; charset=utf-8" if t.startswith("text/") or t == "application/json" else t

    def do_POST(self):
        # JSON only: other sites can't send it without a preflight, which this server doesn't answer
        if self.headers.get_content_type() != "application/json":
            return self._json({"error": "Content-Type must be application/json"}, 415)
        try:
            data = self._body()
            key = str(data["key"])
        except Exception as e:
            return self._json({"error": str(e)}, 400)
        if self.path.startswith("/api/votes"):
            return self._vote(key, data)
        if self.path.startswith("/api/comments"):
            return self._comment(key, data)
        return self._json({"error": "not found"}, 404)

    def _vote(self, key, data):
        # {key, verdict: keep|cut|null, note, page, question}; a verdict or note left out keeps its stored value
        with lock:
            votes = read(VOTES)
            old = votes.get(key, {})
            verdict = data.get("verdict") if "verdict" in data else old.get("verdict")
            note = str(data.get("note") or "") if "note" in data else old.get("note", "")
            if verdict not in ("keep", "cut", None):
                return self._json({"error": "verdict must be keep, cut or null"}, 400)
            if verdict is None and not note:
                votes.pop(key, None)
            else:
                votes[key] = {"verdict": verdict, "note": note, "page": str(data.get("page", ""))[:80], "at": now()}
                if data.get("question"):
                    votes[key]["question"] = str(data["question"])
            write(VOTES, votes)
        return self._json({"ok": True, "entry": votes.get(key)})

    def _comment(self, key, data):
        # {key, page, anchor, text} appends to the key's thread; {key, id, delete: true} removes one comment
        with lock:
            allc = read(COMMENTS)
            thread = allc.get(key, [])
            if data.get("delete"):
                thread = [c for c in thread if c.get("id") != data.get("id")]
            else:
                text = str(data.get("text", "")).strip()
                if not text:
                    return self._json({"error": "empty comment"}, 400)
                thread.append({"id": "c%d" % time.time_ns(), "text": text, "page": str(data.get("page", ""))[:80],
                               "anchor": str(data.get("anchor", "")), "at": now()})
            if thread:
                allc[key] = thread
            else:
                allc.pop(key, None)
            write(COMMENTS, allc)
        return self._json({"ok": True, "thread": thread})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    host, port = os.environ.get("BOARD_HOST", "127.0.0.1"), int(os.environ.get("BOARD_PORT", "8765"))
    print(f"Board on http://{host}:{port}/wire/", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
