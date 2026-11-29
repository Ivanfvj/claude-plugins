# Rounds

One round = build, the human answers, read, record, validate, persist. Each step below ends on its done-condition.

## 1. Build the round

- Start from the open set: conflict forks (`decide.py`), lines the human ✗'d or commented on with no replacement yet, and every OPEN item in the latest decision record. Anything already decided stays out of the round; it lives in `recorded`.
- One question per real fork. 2–3 options each, every option a concrete wording or a concrete rule the human can pick as is. Reuse an existing statement verbatim when one fits.
- `why`: one line quoting the human's own words or naming the conflicting ids.
- As few questions as unblock the next step; about eight is the ceiling. If more remain, ask the ones that block and say in `intro` how many are left.
- Move the previous round's decisions into `recorded`. Answer every question the human asked in a comment in `answers`.
- Copy in play: build a new page (e.g. `home-v2`) from their mix picks and marks. Each rejected line gets a pick and two alternatives, each with a `.why` naming the mark it answers. Approved lines are used exactly, tagged DECIDED.
- Check the round on a copy and confirm the real board responds (SKILL.md, Start steps 3–5).
- Note the time the round goes live in UTC (the server stamps answers in UTC), then send the URL and one line ("3 questions on the Decide tab").

Done when: every question traces to a conflict, a ✗, a comment or an OPEN item, and the round fits on one screen per question.

## 2. Read the answers

Run `python3 wire/tools/feedback.py --since <go-live time>` (and `--json` for the record). Read it the same way every time:

| Board state | Means |
|---|---|
| ✓ on one option | that option is picked |
| ✓ on two options of one question, or a note that disagrees with the mark | contradiction: one short follow-up question next round |
| ✗ on an option | that option is ruled out; it is not a vote for the others |
| A question with no mark and no note | still open; silence decides nothing |
| A section with no mix pick | still open; looking at versions picks nothing |
| A comment | quoted verbatim, wherever it sits |
| The same words marked on a wireframe or statement | that line's own mark; it answers no Decide question |
| A question's note with no ✓ | the answer is the note, in the human's words; OPEN if it picks nothing |
| Section ✗ with a note | the note says what is wrong; the section's lines keep their own marks |
| A word with two readings ("might", "around 1k") | OPEN, in the human's exact words, until they confirm |

The human's answers override older docs; note which older text each one overrides.

Done when: every entry `feedback.py` printed is accounted for in the record.

## 3. Write the decision record

A dated file wherever the project keeps decisions (e.g. `docs/decisions/2026-01-15.md`):

```markdown
# Decisions, 2026-01-15 (board round 2)

Source: votes.json and comments.json at <board path>, 2026-01-15T18:02–18:40Z.
These decisions rule: where older docs disagree, the docs change. Quotes are verbatim.

## D1 · <short title>
- ✓ "<line text>" (<statement id or page>, <time>)
- ✗ "<line text>" (<id>, <time>). Comment: "<verbatim>"
- Decided: <one sentence, no wider than the marks above>
- OPEN: <what the marks leave undecided, in the human's words>

## Still open
- <each question with no mark and no note, quoted>
```

Every D cites its marks. "Decided" restates; it never extends. Your interpretation is labelled "(our reading, OPEN until confirmed)".

Done when: each decision carries its raw marks, and nothing outside "Still open" lacks a mark, note or comment behind it.

## 4. Validate

Spawn two read-only agents in parallel, fresh (they did not write the record), with no edit tools. Hand them file paths, not your conclusions.

**Record vs raw:**
> Read `<board>/votes.json` and `<board>/comments.json` (entries since `<go-live time>`) and `<decision record>`. For every mark and comment, check the record has it with the same verdict and its text quoted word for word. For every quote in the record, check it exists exactly in the raw files. Report missing answers, misquotes, wrong verdicts and quotes with no raw source, each with the key or line. Edit nothing.

**Persisted docs:**
> Read `<decision record>` and the doc changes in `<diff or file list>`. Report: overreach (a doc decides more or more firmly than the record: a ✗ on one wording turned into a ban on a topic, an OPEN item written as decided, our reading presented as the human's words); misses (a decision not reflected where it applies); broken structure (dangling links, duplicated or contradictory rules, rejected lines missing their note, date or id). Edit nothing.

Fix every finding, then re-run both with new agents.

Done when: both agents report nothing.

## 5. Persist

In the project's living doc for the topic (messaging guide, copy SOP, spec), per section:

```markdown
### <Section>
**Approved** (use exactly):
- "<line>" (<id>, 2026-01-15)

**Rejected** (each bans only the quoted wording):
- ✗ "<line>" (<id>, 2026-01-15). "<the human's note, verbatim>"

**Open:** <item, in the human's words>
```

- Approved and rejected sit side by side, so the next writer sees both directions.
- Outreach copy without line-by-line approval carries `Status: not approved to send`.
- Write the decided result into the round's `final` markdown (approved lines only; rejected ones stay in the record) and move the decisions into `recorded`.
- Live systems (email sequences, CMS, ads, production) change only through a separate task the human asks for.

Done when: the docs, the record and `decide.json` agree, and the next round's open set is known.
