"""Print the translatable strings of a board page as JSON, normalized the way wire.js keys es.json.

  python3 wire/tools/strings.py wire/<page>/index.html          # a wireframe page (text inside <main>)
  python3 wire/tools/strings.py wire/framework/cards.json [decide.json]   # statement board data
Merge the output into wire/<page>/es.json as {"<string>": "<translation>"}; strings already there are skipped."""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path

SKIP_KEYS = {"ids", "id", "to", "rel", "kind", "audience", "status", "tab", "final", "sources", "source", "round", "angle"}


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip, self.inmain, self.out = 0, False, []

    def handle_starttag(self, tag, a):
        self.inmain |= tag == "main"
        self.skip += tag in ("script", "style", "textarea")

    def handle_endtag(self, tag):
        self.inmain &= tag != "main"
        self.skip -= tag in ("script", "style", "textarea")

    def handle_data(self, d):
        if self.inmain and not self.skip:
            self.out.append(d)


def walk(x, out, key=None):
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in SKIP_KEYS:
                walk(v, out, k)
    elif isinstance(x, list):
        for v in x:
            walk(v, out, key)
    elif isinstance(x, str):
        out.extend(x.split("\n"))   # the board renders each line of a statement as its own <p>


def strings(path):
    raw = []
    if path.endswith(".json"):
        walk(json.loads(Path(path).read_text()), raw)
    else:
        p = Page(); p.feed(Path(path).read_text(encoding="utf-8")); raw = p.out
    seen, out = set(), []
    for s in map(norm, raw):
        if s and re.search(r"[A-Za-z]", s) and s not in seen:
            seen.add(s); out.append(s)
    return out


if __name__ == "__main__":
    have = {}
    es = Path(sys.argv[1]).parent / "es.json"
    if es.exists():
        have = json.loads(es.read_text())
    todo = [s for f in sys.argv[1:] for s in strings(f) if s not in have]
    print(json.dumps(list(dict.fromkeys(todo)), ensure_ascii=False, indent=1))
