"""Every answer on the board, read mechanically from votes.json and comments.json.

  python3 wire/tools/feedback.py [--since 2026-01-31T18:00] [--json]
--since takes UTC, as the server stamps answers.
Markdown (default): section verdicts, line marks, comments, mix picks, oldest first, text verbatim.
--json: one record per key (marks and comments on the same line merged), for the decision record."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V = {"keep": "✓ AGREE", "cut": "✗ DISAGREE", None: "no verdict"}


def load(name):
    p = ROOT / name
    return json.loads(p.read_text()) if p.exists() else {}


def main(argv):
    since = ""
    if "--since" in argv:
        since = argv[argv.index("--since") + 1 :][:1]
        if not since or not re.match(r"\d{4}-\d\d-\d\d", since[0]):
            sys.exit("--since needs a UTC time, like 2026-01-31T18:00")
        since = since[0].replace(" ", "T").rstrip("Z")
    everything, comments = load("votes.json"), load("comments.json")
    comments = {k: [c for c in th if c.get("at", "") >= since] for k, th in comments.items()}
    comments = {k: th for k, th in comments.items() if th}
    votes = {k: v for k, v in everything.items() if v.get("at", "") >= since}
    isline = lambda k: k.startswith(("wire/line/", "wire/option/"))
    lines = sorted(((k, v) for k, v in votes.items() if isline(k)), key=lambda kv: kv[1].get("at", ""))
    sections = sorted(((k, v) for k, v in votes.items() if not isline(k) and not k.startswith("wire/mix/")), key=lambda kv: kv[0])
    mixes = sorted((k, v) for k, v in votes.items() if k.startswith("wire/mix/"))

    if "--json" in argv:
        def rec(k, v, th, **extra):
            line = isline(k)
            return {"key": k, "page": v.get("page"), "at": v.get("at"), "verdict": v.get("verdict"), "text": v.get("note") if line else None,
                    "question": v.get("question"), "note": None if line else v.get("note"), "comments": th, **extra}
        out = [rec(k, v, comments.pop(k, [])) for k, v in lines + sections]
        for k, th in comments.items():
            if k in everything:   # marked earlier, commented since
                out.append(rec(k, everything[k], th, marked_before_since=True))
            else:
                out.append({"key": k, "page": th[0].get("page"), "at": th[0].get("at"), "verdict": None, "question": None,
                            "text": next((c["anchor"] for c in th if c.get("anchor")), None), "note": None, "comments": th})
        out += [rec(k, v, []) for k, v in mixes]
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return

    asked = lambda v: f" → answers \"{v['question']}\"" if v.get("question") else ""
    print("# Board answers" + (f" since {since}" if since else "") + "\n\n## Sections")
    for k, v in sections:
        print(f"- `{k}`: {V.get(v.get('verdict'))}" + (f" · note: {v['note']}" if v.get("note") else "") + f" ({v.get('at', '')})" + asked(v))
    print("\n## Lines")
    for k, v in lines:
        print(f"- {V.get(v.get('verdict'))} [{v.get('page', '')}] {v.get('note', '')} ({v.get('at', '')}, `{k}`)" + asked(v))
    print("\n## Comments")
    for k, th in comments.items():
        for c in th:
            print(f"- [{c.get('page', '')}] on \"{c.get('anchor') or k}\" ({c.get('at', '')}, `{k}`): {c['text']}")
    print("\n## Mix picks")
    for k, v in mixes:
        print(f"- `{k}`: {v.get('note', '')} ({v.get('at', '')})")


if __name__ == "__main__":
    main(sys.argv[1:])
