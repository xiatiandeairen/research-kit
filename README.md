# research-kit

[中文](README.zh-CN.md)

Claude Code / Codex skills for research work. One skill per kind of research; they share `tools/kit.py`, the source notes in `sources/` and one data directory. Facts they read go into an observation log shared by all skills; judgments go only into each skill's own folder.

| Skill | What it does |
| --- | --- |
| `research-money` | Works like a market researcher on a group of people, an industry or a specific activity: who pays, who already serves them, whether you could, and how sure each call is; once you pick a path, checks real cases and their revenue evidence and writes a replication card |
| `research-product` | Judges whether a software product direction has value (real need, current options fall short) and a selling point (people pay), as an opportunity card |
| `research-tech` | Judges where a technology is heading: a radar of what is heating up or cooling down, a deep dive into one direction, or a pick between options; counts adoption along a ladder (research, discussion, open source, installs, dependents, hiring) and writes every call as a dated, probability-tagged claim that is scored when it comes due |

More research skills (industry insight) will be added one at a time.

## Install

Link each skill directory into your skills folder, then call it by name (for example `/research-product`). The skills are manual-only: they never trigger on their own.

```bash
ln -s "$PWD/research-money" ~/.claude/skills/research-money       # Codex: ~/.codex/skills/
ln -s "$PWD/research-product" ~/.claude/skills/research-product
ln -s "$PWD/research-tech" ~/.claude/skills/research-tech
```

Optional: X and Reddit are read through [Agent Reach](https://github.com/Panniantong/Agent-Reach). X needs you to log in yourself with `agent-reach login twitter`; without it, X is reported as a missing source and the rest still works. GitHub uses `gh`.

## Your data

Data lives outside this repo, in `$RESEARCH_KIT_DATA`, else `$XDG_DATA_HOME/research-kit` (default `~/.local/share/research-kit`). `python3 tools/kit.py dir` prints the path.

- `profile.md`: your language, region, whether you can receive foreign currency, skills, weekly hours and budget. Shared by all skills; a skill asks for missing fields and only adds them; preferences `research-money` notices are written only after you agree.
- `sources.md`: what this machine has learned about getting data (which entry points fail, how a source is biased, when it was tested); currently read and written by `research-money`.
- `observations/<source>.jsonl`: the shared observation log. Each line is one fact seen at a source on a given day (revenue, rank, rating count, downloads, dependents, a count, an excerpt of a review, post or paper). Append only: written by `kit.py add`, searched with `kit.py find`. An item's key is derived from its link, so its history stays together.
- `<skill>/<topic>/`: each skill's judgments, laid out the same way: `about.md` (what the topic is, how each count is taken and its values), `evidence.md` (the evidence ledger: one case per section for money, one pain point per section for product, one route or option per section for tech), one card per run (`<YYYY-MM-DD>.md`) and `outcomes.md` (what happened when you tried; for tech also how each due claim turned out and the running Brier score).
- `<skill>/scans/<YYYY-MM-DD>.md`: every candidate from a scan and what became of it.

The skills never commit or push this directory. Whether you keep it in git, and where you sync it, is up to you; the observation log holds excerpts of reviews and posts, so keep the directory private.

## Layout

- `research-money/`, `research-product/`, `research-tech/`: the skills; `references/mining.md` says what each skill digs for in each source, `evals/` holds its scenario evals.
- `sources/`: how to read each data source, what to record from it and which repeatable counts it supports; shared by all skills.
- `tools/kit.py`: the data directory and the observation log (`dir`, `add`, `find`), shared by all skills.
- Tests: `python3 -m unittest discover -s tests`.
