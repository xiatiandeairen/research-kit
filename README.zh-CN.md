# research-kit

[English](README.md)

给 Claude Code / Codex 用的研究型 skill。每种研究一个 skill；它们共用 `tools/` 下的工具和同一个数据目录，每个 skill 只写数据目录里自己的那一份。

| Skill | 做什么 |
| --- | --- |
| `research-money` | 找普通人已经跑通的赚钱路子，核对真实案例和收入证据，判断你能不能照着做，出复刻卡 |

产品机会、行业洞察、技术洞察等研究 skill 之后一个一个加。

## 安装

把每个 skill 目录软链到 skills 目录，在会话里输入名字调用（比如 `/research-money`）。这些 skill 只能手动调用，不会自己触发。

```bash
ln -s "$PWD/research-money" ~/.claude/skills/research-money   # Codex：~/.codex/skills/
```

可选：`research-money` 通过 [Agent Reach](https://github.com/Panniantong/Agent-Reach) 读 X，需要你自己运行 `agent-reach login twitter` 登录。没装或没登录时，X 会被列为缺源，其余照常工作。

## 你的数据

数据不放在这个仓库里，放在 `$RESEARCH_KIT_DATA`，没设时用 `$XDG_DATA_HOME/research-kit`（默认 `~/.local/share/research-kit`）。`python3 tools/data.py dir` 输出这个路径。

- `profile.md`：你的语言、地区、能不能收外币、技能、每周可投入时间、预算。所有 skill 共用；缺字段时 skill 会问你，只补不改。
- `money/<路子>/`：每条赚钱路子一个目录，只由 `research-money` 写：`path.md`（这条路是什么、随时间挤不挤）、`cases.md`（案例和证据）、每次一张复刻卡（`<YYYY-MM-DD>.md`）、`outcomes.md`（你动手后的结果）。

skill 不会提交或推送这个目录。要不要用 git 管、同步到哪里，由你自己决定。

## 目录

- `research-money/`：skill 本体；`references/sources.md` 说明每个数据源，`evals/` 放场景评测。
- `tools/data.py`：输出数据目录，所有 skill 共用。
- 测试：`python3 -m unittest discover -s tests`。
