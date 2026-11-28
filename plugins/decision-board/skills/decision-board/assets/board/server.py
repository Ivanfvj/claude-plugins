#!/usr/bin/env python3
"""Decision board: static files + /api/votes + /api/comments, stored in votes.json and comments.json."""
import json, os, threading, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOTES, COMMENTS = ROOT / "votes.json", ROOT / "comments.json"
MAX_BODY = 64 * 1024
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
        return json.loads(self.rfile.read(n))

    def do_GET(self):
        if self.path.startswith("/api/votes"):
            return self._json(read(VOTES))
        if self.path.startswith("/api/comments"):
            return self._json(read(COMMENTS))
        return super().do_GET()

    def do_POST(self):
        try:
            data = self._body()
            key = str(data["key"])[:300]
        except Exception as e:
            return self._json({"error": str(e)}, 400)
        if self.path.startswith("/api/votes"):
            return self._vote(key, data)
        if self.path.startswith("/api/comments"):
            return self._comment(key, data)
        return self._json({"error": "not found"}, 404)

    def _vote(self, key, data):
        # {key, verdict: keep|cut|null, note, page}; verdict null with no note clears the entry
        verdict = data.get("verdict")
        if verdict not in ("keep", "cut", None):
            return self._json({"error": "verdict must be keep, cut or null"}, 400)
        note = str(data.get("note", ""))[:2000]
        with lock:
            votes = read(VOTES)
            if verdict is None and not note:
                votes.pop(key, None)
            else:
                votes[key] = {"verdict": verdict, "note": note, "page": str(data.get("page", ""))[:80], "at": now()}
            write(VOTES, votes)
        return self._json({"ok": True})

    def _comment(self, key, data):
        # {key, page, anchor, text} appends to the key's thread; {key, id, delete: true} removes one comment
        with lock:
            allc = read(COMMENTS)
            thread = allc.get(key, [])
            if data.get("delete"):
                thread = [c for c in thread if c.get("id") != data.get("id")]
            else:
                text = str(data.get("text", "")).strip()[:4000]
                if not text:
                    return self._json({"error": "empty comment"}, 400)
                thread.append({"id": "c%d" % time.time_ns(), "text": text, "page": str(data.get("page", ""))[:80],
                               "anchor": str(data.get("anchor", ""))[:600], "at": now()})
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
