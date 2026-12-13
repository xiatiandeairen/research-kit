# research-kit

[English](README.md)

给 Claude Code / Codex 用的研究型 skill。每种研究一个 skill；它们共用 `tools/kit.py`、`sources/` 下的数据源说明和同一个数据目录。读到的事实存进所有 skill 共享的观察层，判断只写进各自的目录。

| Skill | 做什么 |
| --- | --- |
| `research-money` | 像市场研究员一样研究人群、行业和具体的事：谁在付钱、谁已经在做、你能不能做，每个判断写明把握多大；选中一条路后核对真实案例和收入证据，出复刻卡 |
| `research-product` | 判断一个软件产品方向有没有价值（需求真实、现有方案不够好）、有没有卖点（有人付钱），出机会卡 |
| `research-tech` | 判断技术往哪走：雷达看最近哪些在升温降温、深挖一个方向、在几个选项里选一个；沿采用阶梯（研究、讨论、开源、安装下载、被依赖、招聘）计数，每条判断写成带概率和到期日的命题，到期后打分 |

行业洞察等研究 skill 之后一个一个加。

## 安装

把每个 skill 目录软链到 skills 目录，在会话里输入名字调用（比如 `/research-product`）。这些 skill 只能手动调用，不会自己触发。

```bash
ln -s "$PWD/research-money" ~/.claude/skills/research-money       # Codex：~/.codex/skills/
ln -s "$PWD/research-product" ~/.claude/skills/research-product
ln -s "$PWD/research-tech" ~/.claude/skills/research-tech
```

可选：通过 [Agent Reach](https://github.com/Panniantong/Agent-Reach) 读 X 和 Reddit。X 需要你自己运行 `agent-reach login twitter` 登录；没装或没登录时，X 会被列为缺源，其余照常工作。GitHub 用 `gh`。

## 你的数据

数据不放在这个仓库里，放在 `$RESEARCH_KIT_DATA`，没设时用 `$XDG_DATA_HOME/research-kit`（默认 `~/.local/share/research-kit`）。`python3 tools/kit.py dir` 输出这个路径。

- `profile.md`：你的语言、地区、能不能收外币、技能、每周可投入时间、预算。所有 skill 共用；缺字段时 skill 会问你，只补不改；`research-money` 看出的新偏好，你点头才写进去。
- `sources.md`：你这台机器上积累的取数经验（哪个入口读不了、有什么偏差、哪天测的），目前由 `research-money` 读写。
- `observations/<源>.jsonl`：共享的观察层。每行是某天在某个来源看到的一条事实（收入、排名、评分数、下载量、依赖方数、计数、评论、帖子或论文原话的摘录），只追加，由 `kit.py add` 写入、`kit.py find` 查找。同一个条目的身份由链接推出，所以历史排在一起。
- `<skill>/<主题>/`：每个 skill 的判断，各 skill 结构相同：`about.md`（主题是什么、计数的数法和每次的数值）、`evidence.md`（证据账本：money 一案一节，product 一类痛点一节，tech 一条路线或一个候选一节）、每次一张卡（`<YYYY-MM-DD>.md`）、`outcomes.md`（你动手后的结果；tech 还记每条到期判断的结果和累计 Brier 分）。
- `<skill>/scans/<YYYY-MM-DD>.md`：每次扫描的全部候选和去向。

skill 不会提交或推送这个目录。要不要用 git 管、同步到哪里，由你自己决定；观察层里有评论和帖子的摘录，数据目录宜保持私有。

## 目录

- `research-money/`、`research-product/`、`research-tech/`：skill 本体；`references/mining.md` 写这个 skill 从各个源挖什么，`evals/` 放场景评测。
- `sources/`：每个数据源怎么取、存成什么观察、能做哪种可重复的计数，所有 skill 共用。
- `tools/kit.py`：数据目录和观察层（`dir`、`add`、`find`），所有 skill 共用。
- 测试：`python3 -m unittest discover -s tests`。
