"""Every answer on the board, read mechanically from votes.json and comments.json.

  python3 wire/tools/feedback.py [--since 2026-01-31T18:00] [--json]
--since takes UTC, as the server stamps answers. Marks on current Decide options always show.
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
    since = argv[argv.index("--since") + 1] if "--since" in argv else ""
    votes, comments = load("votes.json"), load("comments.json")
    comments = {k: [c for c in th if c.get("at", "") >= since] for k, th in comments.items()}
    comments = {k: th for k, th in comments.items() if th}
    # a mark on a Decide option is keyed by its text alone; name the question it answers
    decide = load("wire/framework/decide.json")
    option_of = {o: f"Q{n} {q['q']}" for n, q in enumerate(decide.get("questions", []) if isinstance(decide, dict) else [], 1) for o in q["options"]}
    # an option reusing an older statement's text carries that statement's earlier mark: keep it, flagged
    votes = {k: v for k, v in votes.items() if v.get("at", "") >= since or v.get("note") in option_of}
    lines = sorted(((k, v) for k, v in votes.items() if k.startswith("wire/line/")), key=lambda kv: kv[1].get("at", ""))
    sections = sorted(((k, v) for k, v in votes.items() if not k.startswith(("wire/line/", "wire/mix/"))), key=lambda kv: kv[0])
    mixes = [(k, v) for k, v in votes.items() if k.startswith("wire/mix/")]

    if "--json" in argv:
        out = []
        for k, v in lines + sections:
            out.append({"key": k, "page": v.get("page"), "at": v.get("at"), "verdict": v.get("verdict"),
                        "text": v.get("note") if k.startswith("wire/line/") else None, "answers": option_of.get(v.get("note")),
                        "note": None if k.startswith("wire/line/") else v.get("note"), "comments": comments.pop(k, [])})
        for k, th in comments.items():   # comments on lines or sections with no verdict
            out.append({"key": k, "page": th[0].get("page"), "at": th[0].get("at"), "verdict": None,
                        "text": next((c["anchor"] for c in th if c.get("anchor")), None), "note": None, "comments": th})
        out += [{"key": k, "page": "mix", "at": v.get("at"), "verdict": None, "text": None, "note": v.get("note"), "comments": []} for k, v in mixes]
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return

    print("# Board answers" + (f" since {since}" if since else "") + "\n\n## Sections")
    for k, v in sections:
        print(f"- `{k}`: {V.get(v.get('verdict'))}" + (f" · note: {v['note']}" if v.get("note") else "") + f" ({v.get('at', '')})")
    print("\n## Lines")
    for k, v in lines:
        q = option_of.get(v.get("note"))
        print(f"- {V.get(v.get('verdict'))} [{v.get('page', '')}] {v.get('note', '')} ({v.get('at', '')}, `{k}`)" + (f" → answers {q}" if q else "") + (" (marked before --since)" if v.get("at", "") < since else ""))
    print("\n## Comments")
    for k, th in comments.items():
        for c in th:
            print(f"- [{c.get('page', '')}] on \"{c.get('anchor') or k}\" ({c.get('at', '')}, `{k}`): {c['text']}")
    print("\n## Mix picks")
    for k, v in mixes:
        print(f"- `{k}`: {v.get('note', '')}")


if __name__ == "__main__":
    main(sys.argv[1:])
