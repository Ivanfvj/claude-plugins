# Board kit

What each file in `assets/board/` does, the formats you fill, and the keys answers are stored under. `assets/example/` is a small board (two wireframe variants, a statement board, a round; Spanish for `home-a` and part of the statement board): copy patterns from it.

## Layout

```
board/
  server.py              static files + /api/votes + /api/comments (Python 3 stdlib)
  votes.json             created on the first answer: line marks, section verdicts, mix picks
  comments.json          created on the first comment
  inputs/                the source files statements cite (yours to add)
  wire/
    index.html           hub, rendered from pages.json
    pages.json           page list for the hub and every page's nav
    wire.js, wire.css    the review kit every page loads
    <page>/index.html    one wireframe page; <page>/es.json its Spanish
    mix/                 pick the best version of each section across pages that share a group
    framework/           statement board: index.html, cards.json, decide.json, sources.json, source.html, es.json
    tools/               sources.py, strings.py, decide.py, feedback.py
```

`votes.json` and `comments.json` are the raw record the decision record cites. They hold the human's own words: ask before committing them to a shared repo.

## pages.json

```json
{ "title": "Board title", "intro": "One line for the hub.",
  "pages": [ { "id": "home-a", "title": "Home A · Outcome first", "title_es": "…", "group": "home", "summary": "…" },
             { "id": "framework", "title": "Statement board" } ] }
```

`id` is the folder under `wire/`. Pages sharing a `group` are variants of one page: the mix view lines up their sections by section id. Listing `framework` turns on the always-visible "Statement board ↔ Wireframes" switch.

## Wireframe page

```html
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Home A</title><link rel="stylesheet" href="../wire.css"></head>
<body data-page="home-a">
<main>
<nav class="pages" id="pages"></nav>
<div class="legend"><b>Home A · copy only, no visual style.</b> What the tags mean, what this page tries.</div>
<section id="hero">
  <span class="label">1 · Hero</span>
  <div><span class="tag new">NEW</span></div>
  <h1>Headline</h1>
  <span class="why">Why this line is here, or which earlier mark it answers.</span>
  <p class="alt"><b>Alt 1:</b> Another wording.</p>
  <div class="buttons"><span class="btn primary">Primary</span></div>
</section>
</main>
<script src="../wire.js"></script>
</body></html>
```

- `section[id]` is one reviewable section: it gets Agree/Disagree with a note, and a 💬. Its first child `.label` names it. Add class `novote` to skip the vote bar. Keep the same section ids across variants of one group.
- Markable lines are leaf `h1`–`h4`, `p`, `dt`, `dd`, `li`, `blockquote`, `.btn` and anything with `data-mark`. Lines inside `.why`, `.note`, `.label`, `.legend`, `.boxlabel` or `.nomk` are not.
- Notes, hidden by N: `.legend` (page intro), `.why` (moves to the right margin at ≥1180px, aligned to the line above it), `.note` (section footnote), `.alt` (alternative wording, still markable), `.tag` / `.tag.new` (DECIDED / NEW), `.label`. Section votes and the vote bar hide too. Line marks, comments and the switch stay visible.
- Visuals: `<div class="box"><span class="boxlabel">Visual · what it shows</span>…the exact text it would show…</div>`.
- Also styled: `.sub`, `.ph` ([placeholder]), `.grid.two` / `.grid.three`, `.card`, `dl.faq`.

## Statement board: wire/framework/cards.json

```json
{ "title": "Board title", "legend": "One paragraph: what the ids, tags and links mean.",
  "tabs": [ { "id": "household", "title": "Households" }, { "id": "voice", "title": "Voice" } ],
  "cards": [
    { "id": "value-prop", "title": "Value proposition", "hint": "one line", "kind": "variants",
      "items": [
        { "id": "B-VP-01", "text": "One statement.\nA second line renders as its own markable line.",
          "audience": "all", "status": "new", "tag": "Brief", "why": "one line: what it rests on",
          "sources": ["inputs/brief.md › Core promise"],
          "links": [ { "to": "S-VP-01", "rel": "conflicts", "note": "what relates, neutrally" } ] } ] } ] }
```

- A card with `"tab"` shows only in that tab, with all its items. Any other card shows in every tab, filtered by item `audience` (a tab id, or `all`).
- `kind`: `variants` (alternative versions of one thing, switched with ◀ ▶) or `list` (separate items, all shown). `internal: true` adds an INTERNAL tag: guides the copy, never printed.
- Ids: `<scope>-<SECTION>-<NN>` (e.g. `H-VP-03`), unique and stable. A new statement takes the next free number; numbers are never reused.
- `tag` names who or what the statement comes from; `status` is `decided` (approved wording, quoted exactly; the tag renders bold), `new` or `rejected`.
- `links[].rel`: `supports`, `conflicts`, `same-idea`, `answers`, `evidence-for`, `see-also`. Store each link on both items; the reverse of supports, evidence-for and answers is see-also. A link click jumps to its target, switching tabs and variants.
- Ids, tags and links stay visible with notes hidden.

## Citations: sources.py

`python3 wire/tools/sources.py` resolves every `sources` entry (or `source` string; split several with `;`) into `sources.json`, which turns each tag into a link to the exact passage in `source.html`. It exits 1 and lists every citation it could not pin down, and every statement link with no target or no link back. Forms:

| Citation | Links to |
|---|---|
| `https://…` | the URL |
| `inputs/notes.md:12` or `:12-20` | exactly those lines |
| `inputs/brief.md › Heading › phrase` | the last hit, searched in order; a heading highlights its section |
| `inputs/notes.md "quoted phrase"` | the line holding the phrase |
| `inputs/brief.md` | the whole file |
| `assumption: …` | nothing (labelled, no link) |

A file resolves from the board root, or by a unique basename anywhere under it. Only text files resolve (`md`, `txt`, `json`, `csv`, `html`, `py`, `yaml`), with no spaces in the path: save a PDF or doc as `.md` or `.txt` in `inputs/` and cite that.

## Decide tab: wire/framework/decide.json

Absent: no Decide tab. A **list** is conflict forks from `decide.py` (each fork shows one column per source tag): a first look at what contradicts, raw material for round 1. An **object** is a round:

```json
{ "round": 2, "intro": "One line: what this round asks and how to answer.",
  "questions": [ { "q": "Question?", "why": "One line quoting the human or the conflicting ids.",
                   "options": ["Option A, a concrete wording or rule.", "Option B."] } ],
  "answers":  [ { "q": "A question the human asked in a comment", "a": "The answer." } ],
  "recorded": [ "Each decision from earlier rounds, quoting the human." ],
  "final": "final.md" }
```

Each option renders as a markable line, so a ✓ is a pick; each question gets a note box and no Agree/Disagree. An option's mark belongs to its round and question: the same words on a wireframe or in another question carry their own mark. Rewording a question or option mid-round leaves its earlier answers behind under the old text. `final` (optional) is a markdown file path relative to `wire/framework/`, shown as the decided result: `##` headings, `>` notes, nested `-` and `1.` lists, `**bold**`. `decide.py` refuses to overwrite a round unless passed `--force`; `wire/framework/fork-rules.json` (`[{"q": "…", "keywords": ["…"]}]`) routes conflicts into named forks by their link notes.

## Keys

| Answer | Key | Value |
|---|---|---|
| Line mark | `wire/line/<djb2 hash of the normalized English text, base36>` | `{verdict: keep\|cut, note: the line text, page, at}` |
| Decide option | `wire/option/r<round>/<hash of the question>/<hash of the option>` | `{verdict, note: the option text, question, page, at}` |
| Question or fork note | `wire/framework/r<round>-<hash of the question>`, `wire/framework/fork-<hash of the fork and its statements>` | `{note, question, page, at}` |
| Section verdict | `wire/<page>/<section id>` | `{verdict: keep\|cut\|null, note, page, at}` |
| Mix pick | `wire/mix/<group>/<section id>` | `note` = the page id the human pressed Pick on |
| Comment thread | the line or section key | `[{id, text, page, anchor, at}]` in `comments.json` |

Identical text shares one mark on every page, except Decide options. Editing a line's text gives it a new key; old marks stay on the old text and `feedback.py` still lists them. Translation never changes keys.

## Spanish

`wire/<page>/es.json` maps each normalized English text node to Spanish: `{"Never buy the same thing twice.": "Nunca compres lo mismo dos veces."}`. Text splits at tags, so `<b>A</b> b` is two keys. `python3 wire/tools/strings.py wire/<page>/index.html` (or `wire/framework/cards.json wire/framework/decide.json`) prints the strings its `es.json` still lacks. The kit's chrome (nav, toggles, vote and comment buttons) is translated in `wire.js` (`UI`); another second language means editing `UI` and the `es` code there. The statement board's built-in labels ("Question 1 of 2", "Decide (2)", "Source:") and the text of `final` translate too if you add their exact text to `framework/es.json`; `strings.py` doesn't list them. The hub, and the mix view's section names and page titles, stay in English.

## Tools

| Command | Does |
|---|---|
| `python3 server.py` | serves the board; `BOARD_PORT`, `BOARD_HOST` |
| `python3 wire/tools/sources.py` | citations → `sources.json`; exit 1 on any unresolved citation or one-sided link |
| `python3 wire/tools/strings.py <file>…` | strings missing from that page's `es.json` |
| `python3 wire/tools/decide.py [--force]` | conflict links → forks in `decide.json` |
| `python3 wire/tools/feedback.py [--since <ISO time>] [--json]` | every answer, verbatim; `--since` is UTC; Decide answers name their question; `--json` merges marks and comments per key |

## Server and JS API

- `GET /api/votes`, `GET /api/comments`: the whole files.
- `POST /api/votes {key, verdict: keep|cut|null, note, page, question}`: a verdict or note left out keeps its stored value; a null verdict with an empty note deletes the entry. JSON content type only; anything too long is refused, never cut.
- `POST /api/comments {key, page, anchor, text}` appends; `{key, id, delete: true}` removes one.
- A failed save shows "Not saved": a line, section verdict or mix pick goes back to what was last saved, and a comment or note stays in its box, reloads included. If the saved answers can't be loaded, nothing is markable until a reload.
- `window.WIRE`: `pages()`, `translate(root, pageId)`, `lang()`, `t(s)`, `save(key, {verdict, note})`, `layout()`, `markLines(root)` (marks + 💬 on content added later), `votes()`. A page with `<body data-mode="mix">` skips auto-decoration and gets a `wire:ready` event instead; `wire:lang` fires on a language switch.
