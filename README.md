# research-kit

[中文](README.zh-CN.md)

Claude Code / Codex skills for research work. One skill per kind of research; they share the tools in `tools/` and one data directory, and each skill only writes its own folder in it.

| Skill | What it does |
| --- | --- |
| `research-money` | Finds money-making paths that ordinary people have already made work, checks real cases and their revenue evidence, and tells you whether you can copy one, as a replication card |

More research skills (product opportunities, industry and tech insight) will be added one at a time.

## Install

Link each skill directory into your skills folder, then call it by name (for example `/research-money`). The skills are manual-only: they never trigger on their own.

```bash
ln -s "$PWD/research-money" ~/.claude/skills/research-money   # Codex: ~/.codex/skills/
```

Optional: `research-money` reads X through [Agent Reach](https://github.com/Panniantong/Agent-Reach); log in yourself with `agent-reach login twitter`. Without it, X is reported as a missing source and the rest still works.

## Your data

Data lives outside this repo, in `$RESEARCH_KIT_DATA`, else `$XDG_DATA_HOME/research-kit` (default `~/.local/share/research-kit`). `python3 tools/data.py dir` prints the path.

- `profile.md`: your language, region, whether you can receive foreign currency, skills, weekly hours and budget. Shared by all skills; a skill asks for missing fields and only adds them.
- `money/<path>/`: one folder per money-making path, written only by `research-money`: `path.md` (what the path is, how crowded it is over time), `cases.md` (cases and their evidence), one card per run (`<YYYY-MM-DD>.md`) and `outcomes.md` (what happened when you tried).

The skills never commit or push this directory. Whether you keep it in git, and where you sync it, is up to you.

## Layout

- `research-money/`: the skill; `references/sources.md` describes each data source, `evals/` holds its scenario evals.
- `tools/data.py`: prints the data directory, shared by all skills.
- Tests: `python3 -m unittest discover -s tests`.
