"""Resolve every source citation in wire/framework/cards.json to a link; writes wire/framework/sources.json.

Citation forms: a URL; "path/file.md:12" or ":12-20" (exact lines); "file.md › Heading › phrase" or
'file.md "quoted phrase"' (searched in order, the last hit is linked); a bare file. Files resolve from
the board root, or by unique basename anywhere under it. Exits 1 if any citation does not resolve, or a
statement link has no target or is stored on one side only."""
import json, re, sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "wire/framework"
FILE = r"((?:[\w.-]+/)*[\w.-]+\.(?:md|txt|json|csv|html|py|yaml|yml))"
PASS = {"assumption", "summary"}
_lines = {}


def norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def locate(name):
    if (ROOT / name).is_file():
        return name
    hits = [p for p in ROOT.rglob(Path(name).name) if p.is_file() and ".git" not in p.parts and p.parent != FW]
    return str(hits[0].relative_to(ROOT)) if len(hits) == 1 else None


def lines(rel):
    if rel not in _lines:
        _lines[rel] = [norm(l) for l in (ROOT / rel).read_text(errors="ignore").splitlines()]
    return _lines[rel]


def span(ls, i):
    # a heading highlights its section; any other line, the rest of its paragraph (up to 8 lines)
    if ls[i].startswith("#"):
        j = i
        while j + 1 < len(ls) and not ls[j + 1].startswith("#") and j - i < 40:
            j += 1
        while j > i and not ls[j]:
            j -= 1
        return j
    j = i
    while j + 1 < len(ls) and ls[j + 1] and not ls[j + 1].startswith("#") and j - i < 8:
        j += 1
    return j


def link(rel, a=None, b=None):
    return f"source.html?f={quote(rel)}" + (f"&l={a}&e={b or a}" if a else "")


def resolve(tok):
    tok = tok.strip()
    if m := re.search(r"https?://\S+", tok):
        return {"label": tok, "href": m.group(0).rstrip(".,;)"), "exact": True}
    if norm(tok).split(" ")[0].rstrip(":") in PASS:
        return {"label": tok, "href": None, "exact": True}
    m = re.match(FILE + r"(?::(\d+)(?:-(\d+))?)?\s*(.*)$", tok)
    rel = locate(m.group(1)) if m else None
    if not rel:
        return {"label": tok, "href": None, "exact": False}
    if m.group(2):
        a, b = int(m.group(2)), int(m.group(3) or m.group(2))
        return {"label": tok, "href": link(rel, a, b), "exact": 1 <= a <= b <= len(lines(rel))}
    rest = m.group(4).strip()
    steps = re.findall(r"[“\"]([^”\"]+)[”\"]", rest) or [s for s in re.split(r"\s*[›>]\s*", rest) if s.strip()]
    if not steps:
        return {"label": tok, "href": link(rel), "exact": True}
    ls, pos, hit = lines(rel), 0, None
    for st in steps:
        st = norm(st.strip(" ()§:-#"))
        i = next((k for k in range(pos, len(ls)) if st and st in ls[k]), None)
        if i is None:
            return {"label": tok, "href": link(rel, hit + 1, span(ls, hit) + 1) if hit is not None else link(rel), "exact": False}
        pos = hit = i
    return {"label": tok, "href": link(rel, hit + 1, span(ls, hit) + 1), "exact": True}


def citations(it):
    if it.get("sources"):
        return it["sources"]
    return [it["source"]] if it.get("source") else []


def bad_links(cards):
    items = {it["id"]: it for c in cards.get("cards", []) for it in c.get("items", []) if it.get("id")}
    for i, it in items.items():
        for l in it.get("links", []):
            to = items.get(l["to"])
            if not to:
                yield f"{i} → {l['to']}  (no such id)"
            elif not any(b["to"] == i for b in to.get("links", [])):
                yield f"{i} → {l['to']}  (no link back on {l['to']})"


def main():
    cards = json.loads((FW / "cards.json").read_text())
    out, miss = {}, []
    for c in cards.get("cards", []):
        for it in c.get("items", []):
            for s in citations(it):
                if s in out:
                    continue
                out[s] = [resolve(t) for t in s.split(";") if t.strip()]
                miss += [(it.get("id"), r["label"], "no file" if not r["href"] else "passage not found") for r in out[s] if not r["exact"]]
    (FW / "sources.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"{len(out)} citations, {len(miss)} unresolved")
    for i, label, why in miss:
        print(f"  {i}: {label}  ({why})")
    bad = list(bad_links(cards))
    print(f"{len(bad)} broken links")
    for b in bad:
        print(f"  {b}")
    sys.exit(1 if miss or bad else 0)


if __name__ == "__main__":
    main()
