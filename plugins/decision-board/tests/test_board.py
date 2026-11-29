"""End-to-end check of the board kit: scaffold board + example in a temp dir, run the server, post answers, run the tools.

  python3 plugins/decision-board/tests/test_board.py
"""
import json, shutil, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "skills/decision-board/assets"


def post(base, path, obj):
    req = urllib.request.Request(base + path, json.dumps(obj).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def run(board, *args):
    return subprocess.run([sys.executable, *args], cwd=board, capture_output=True, text=True)


def main():
    board = Path(tempfile.mkdtemp()) / "board"
    shutil.copytree(ASSETS / "board", board)
    shutil.copytree(ASSETS / "example", board, dirs_exist_ok=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "server.py"], cwd=board, env={"BOARD_PORT": str(port), "PATH": ""}, stdout=subprocess.PIPE)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(base + "/wire/pages.json"); break
            except OSError:
                time.sleep(0.1)
        option = "No, not on the home page."
        assert post(base, "/api/votes", {"key": "wire/line/x1", "verdict": "cut", "note": "Is it free?", "page": "home-a"})["ok"]
        assert post(base, "/api/votes", {"key": "wire/option/r1/q/x2", "verdict": "keep", "note": option, "question": "Lead with free?", "page": "framework"})["ok"]
        post(base, "/api/votes", {"key": "wire/line/x2", "verdict": "cut", "note": option, "page": "home-a"})
        # a partial save keeps the other field, so a stale tab can't erase a note
        post(base, "/api/votes", {"key": "wire/home-a/hero", "note": "Shorter.", "page": "home-a"})
        assert post(base, "/api/votes", {"key": "wire/home-a/hero", "verdict": "keep"})["entry"]["note"] == "Shorter."
        assert post(base, "/api/votes", {"key": "wire/home-a/hero", "verdict": None, "note": None})["entry"] is None
        for bad, ctype in (({"key": "k", "note": "x" * 9000}, "application/json"), ({"key": "k", "verdict": "keep"}, "text/plain")):
            try:
                urllib.request.urlopen(urllib.request.Request(base + "/api/votes", json.dumps(bad).encode(), {"Content-Type": ctype})); raise AssertionError("accepted")
            except urllib.error.HTTPError as e:
                assert e.code in (400, 415)
        post(base, "/api/comments", {"key": "wire/line/x1", "page": "home-a", "anchor": "Is it free?", "text": "Say the cap."})
        th = post(base, "/api/comments", {"key": "wire/line/x1", "page": "home-a", "anchor": "Is it free?", "text": "to delete"})["thread"]
        th = post(base, "/api/comments", {"key": "wire/line/x1", "id": th[-1]["id"], "delete": True})["thread"]
        assert [c["text"] for c in th] == ["Say the cap."]
        try:
            post(base, "/api/votes", {"key": "k", "verdict": "bogus"}); raise AssertionError("bad verdict accepted")
        except urllib.error.HTTPError as e:
            assert e.code == 400

        r = run(board, "wire/tools/sources.py")
        assert r.returncode == 0, r.stdout
        assert "0 unresolved" in r.stdout
        assert "0 broken links" in r.stdout
        cards = board / "wire/framework/cards.json"
        good = cards.read_text()
        d = json.loads(good)
        linked = next(it for c in d["cards"] for it in c["items"] if it.get("links"))
        linked["links"] = []
        cards.write_text(json.dumps(d))
        r = run(board, "wire/tools/sources.py")
        assert r.returncode == 1 and "no link back on " + linked["id"] in r.stdout, r.stdout
        cards.write_text(good)
        out = json.loads(run(board, "wire/tools/feedback.py", "--json").stdout)
        rec = {x["key"]: x for x in out}
        assert rec["wire/line/x1"]["verdict"] == "cut" and rec["wire/line/x1"]["text"] == "Is it free?"
        assert [c["text"] for c in rec["wire/line/x1"]["comments"]] == ["Say the cap."]
        assert rec["wire/option/r1/q/x2"]["question"] == "Lead with free?" and rec["wire/line/x2"]["question"] is None
        late = json.loads(run(board, "wire/tools/feedback.py", "--json", "--since", "2999-01-01T00:00Z").stdout)
        assert late == []
        assert run(board, "wire/tools/feedback.py", "--since").returncode != 0
        assert run(board, "wire/tools/decide.py").returncode != 0, "decide.py must not overwrite a round"
        (board / "wire/framework/decide.json").unlink()
        assert "2 conflict pairs" in run(board, "wire/tools/decide.py").stdout
        assert "Never buy the same thing twice." not in run(board, "wire/tools/strings.py", "wire/home-a/index.html").stdout
        print("ok")
    finally:
        srv.terminate()
        shutil.rmtree(board.parent)


if __name__ == "__main__":
    main()
