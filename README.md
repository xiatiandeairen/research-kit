# research-kit

[中文](README.zh-CN.md)

Research skills for Claude Code / Codex. Ask a question about a market or about making money; it goes online to find who pays, whom they pay and how much, then gives you one path you can start on tomorrow, or tells you plainly that there is none.

| Skill | What to ask |
| --- | --- |
| `research-money` | Any market or money question: what opportunities there are around a group of people or an industry, whether you could copy a specific case, whether a software direction is worth building, "does X still work" |
| `research-tech` | Where a technology is heading: what is heating up or cooling down, a deep dive into one direction, or a pick between options; every call carries a probability and a due date and is scored when due |

Who does what: the skill thinks (what to look up, how far to trust it, when to stop, what to conclude); `tools/kit.py` is its hands (fetches pages and App Store data, stores facts, remembers which sites refuse reading, keeps the current verdict, reminds when one is due). `kit.py` never scores, ranks or concludes.

## Install

You need Python 3.9 or later (the one that comes with macOS is fine; no packages) and a Claude Code or Codex that can search the web.

```bash
git clone https://github.com/xiatiandeairen/research-kit.git && cd research-kit
mkdir -p ~/.claude/skills                                          # Codex: ~/.codex/skills
ln -s "$PWD/research-money" ~/.claude/skills/research-money
ln -s "$PWD/research-tech" ~/.claude/skills/research-tech
```

Start a new session and type `/research-money what opportunities are there around anime fans`. The first time it asks a few things about you (where you are, how you can get paid, what you can do, hours a week, budget), saves them to `profile.md` and does not ask again. The skills are manual-only: they never trigger on their own.

Optional: with `pdftotext` (poppler) it reads PDFs directly; with [Agent Reach](https://github.com/Panniantong/Agent-Reach) and your own login it reads X; GitHub data goes through `gh`.

## Platforms it may not read: you search, it reads

Xiaohongshu and Reddit do not allow programs, Xianyu search needs a login, and Douyin cannot be read from outside. It does not work around that. It answers with public data first, and only when one of those platforms could change the answer does it hand you at most three exact searches. Drop in the screenshots or text; it stores them and carries on.

## Your data

Lives in `$RESEARCH_KIT_DATA`, else `$XDG_DATA_HOME/research-kit` (default `~/.local/share/research-kit`). Pages it has read are cached in `$RESEARCH_KIT_CACHE` (default `~/.cache/research-kit`); deleting the cache loses nothing.

- `profile.md`: your situation and preferences, shared by all skills. It updates facts that changed and tells you; new preferences are written only after you agree.
- `topics.jsonl`: per topic, the verdict that counts now, the next step, when to ask how it went, and what happened when you tried. Due reminders show up only the next time you use `research-money`; nothing runs in the background. Append only; old verdicts stay as history.
- `money/<topic>/<date>.md`: the full answer, plus the evidence and candidates left out of it.
- `observations/`: facts with source and date, marked whether the quote was checked against the page.
- `clips/`, `clips.jsonl`: screenshots and text you brought back.
- `access.jsonl`: sites that refuse reading. `sources.md`: how to read an entry point and how its numbers mislead.
- `tech/`: `research-tech`'s calls.

The skills never commit or push this directory. It holds your situation and excerpts of other people's posts, so keep it private.

## Layout

- `research-money/`, `research-tech/`: the skills; `references/` is read when needed, `evals/` holds scenario evals.
- `sources/`: how to get each data source, what to store from it, how it misleads.
- `tools/kit.py`, `tools/fetch.py`: the command line tool; see `python3 tools/kit.py --help`.
- Tests: `python3 -m unittest discover -s tests`, no network needed.
