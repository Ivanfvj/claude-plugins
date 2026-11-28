"""Group every "conflicts" link in wire/framework/cards.json into decision forks; writes wire/framework/decide.json.

Optional wire/framework/fork-rules.json: [{"q": "Question to decide?", "keywords": ["word in the link note", ...]}].
A conflict goes to the first rule whose keyword is in its note, else to "Other disagreements". Each fork shows one
column per source tag. Refuses to overwrite a decide.json that already holds a round (an object, not a list)."""
import json, sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1] / "framework"


def main():
    out_path = FW / "decide.json"
    if out_path.exists() and isinstance(json.loads(out_path.read_text()), dict) and "--force" not in sys.argv:
        sys.exit("decide.json holds a round; pass --force to replace it with conflict forks")
    cards = json.loads((FW / "cards.json").read_text())
    rules = json.loads((FW / "fork-rules.json").read_text()) if (FW / "fork-rules.json").exists() else []
    byid = {i["id"]: i for c in cards["cards"] for i in c["items"] if i.get("id")}
    forks = [{"q": r["q"], "kw": [k.lower() for k in r.get("keywords", [])], "notes": [], "sides": {}} for r in rules]
    other = {"q": "Other disagreements", "kw": [], "notes": [], "sides": {}}
    seen = set()
    for it in byid.values():
        for l in it.get("links", []):
            if l.get("rel") != "conflicts" or l.get("to") not in byid:
                continue
            pair = tuple(sorted((it["id"], l["to"])))
            if pair in seen:
                continue
            seen.add(pair)
            note = l.get("note", "")
            f = next((f for f in forks if any(k in note.lower() for k in f["kw"])), other)
            if note and note not in f["notes"]:
                f["notes"].append(note)
            for x in pair:
                ids = f["sides"].setdefault(byid[x].get("tag") or "Untagged", [])
                if x not in ids:
                    ids.append(x)
    out = [{"q": f["q"], "notes": f["notes"], "sides": [{"label": k, "ids": v} for k, v in f["sides"].items()]}
           for f in forks + [other] if f["sides"]]
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(len(seen), "conflict pairs ->", len(out), "forks")
    for f in out:
        print(f"  {sum(len(s['ids']) for s in f['sides']):>3} statements  {f['q']}")
    if len(out) > 10:
        print("More than 10 forks: too many for one round. Ask only the ones that block the next step.")


if __name__ == "__main__":
    main()
