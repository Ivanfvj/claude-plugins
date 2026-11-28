---
name: decision-board
description: Build a local web board where a human reviews copy, wireframes or conflicting statements in their own browser, marks lines ✓/✗, comments, and decides in small rounds; then read the answers back verbatim and persist them. Use when a human must review or choose among many lines of copy, messaging, positioning, wireframes or contradictory sources, or asks for a board, a visual review, decision rounds, or to mark what they like.
---

The human decides; you build the board, read their answers and write them down. The kit in `assets/board/` is a stdlib-Python server plus static pages: copy-first wireframes, a statement board with a Decide tab, a mix view and a source viewer. Every answer lands in `votes.json` (✓/✗ marks, section verdicts) and `comments.json` (comment threads) at the board root.

## Start a board

1. Copy the kit: `cp -R <this skill>/assets/board <project>/board`. To see a filled demo, copy `assets/board` to a scratch folder, copy `assets/example/.` over it, and run `python3 wire/tools/sources.py` there.
   Done when: `<project>/board/server.py` exists.
2. From the board folder, run `python3 server.py` in the background (`BOARD_PORT`, default 8765; binds 127.0.0.1). On a remote machine the human opens it through `ssh -L 8765:127.0.0.1:8765 <host>`.
3. Fill it from the project's real material, following [references/kit.md](references/kit.md): wireframe pages in `wire/<page>/index.html` listed in `wire/pages.json`, statements in `wire/framework/cards.json`, the source files they cite in `inputs/`.
   Done when: `python3 wire/tools/sources.py` exits 0, and a bilingual board has an `es.json` for every page (`strings.py` lists what is missing).
4. Open every page in a browser yourself: a mark, a comment, N, EN/ES, the Decide tab and one source link. Your test answers land in the human's record, so delete `votes.json` and `comments.json` afterwards. Then send the human the URL and one line on what to do.
   Done when: the human has a URL and nothing to read outside the board.

## Run rounds

Each round is one pass of this loop; [references/rounds.md](references/rounds.md) has the formats, templates and validator prompts.

1. **Build** the round in `wire/framework/decide.json` (and new wireframe pages when copy is in play).
2. The human answers on the board.
3. **Read** the answers: `python3 wire/tools/feedback.py --since <when the round went live, UTC>`.
4. **Record** them verbatim in a dated decision record.
5. **Validate** with two fresh read-only agents; fix and re-check until both come back clean.
6. **Persist** to the project's docs, then build the next, smaller round.

Done when: the human has nothing left open, or says stop. The final round's `final` markdown is the decided result.

## Rules

Each rule fixed a real failure in an earlier run.

- **Copy first.** Wireframes are grayscale words and gray boxes with no styling, so the human judges words, not looks. Write the full copy of every section. The human reviews only in their own browser: the board is where they read, never raw agent output, JSON or long chat messages.
- **The board is add-only.** Every statement stays verbatim, with its id and source tag. Contradictions get a `conflicts` link with a neutral note saying what relates, never who is right. Dropping, merging, rewording or "resolving" statements is the human's call, made in a round.
- **Rounds shrink.** A round holds only what contradicts or is still open, grouped into decisions of 2–3 options, as few as unblock the next step. Hundreds of items are a burden, not a choice: the human reviewing is a person with limited time.
- **Read mechanically.** Every mark and comment comes from `feedback.py`, quoted verbatim with its key, page and time. The human's answers override older docs. Contradictory marks become one short follow-up question in the next round, never a guess; an unclear word stays OPEN in their exact words.
- **Validate with fresh eyes.** One agent checks the record against the raw marks word for word; another checks the persisted docs for overreach (deciding more than the human did), misses and broken structure. Neither wrote the record.
- **Persist both directions.** Per section: approved lines quoted exactly, and every rejected line with the human's note, date and id. A rejection bans only its rejected part: a ✗ on one wording bans that wording, not its topic.
- **The board ends at docs.** Outreach copy (email, DM, ad) without line-by-line approval is marked `Status: not approved to send`. Live external systems (email tools, CMS, ads, production) change only through a separate task the human asks for.
