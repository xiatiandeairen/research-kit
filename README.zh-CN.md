# research-kit

[English](README.md)

给 Claude Code / Codex 用的研究型 skill。你问一个市场或赚钱的问题，它上网查谁在付钱、付给谁、付多少，再给你一条明天就能动手的路；没有合适的就直说。

| Skill | 问什么 |
| --- | --- |
| `research-money` | 任何市场和赚钱问题：某群人或某个行业有什么机会（“二次元的人，有什么赚钱机会”）、某个案例能不能照做、某个软件方向值不值得做、“X 现在还能不能做” |
| `research-tech` | 技术往哪走：最近哪些在升温降温、深挖一个方向、在几个选项里选一个；每条判断带概率和到期日，到期后打分 |

分工：skill 负责想（查什么、信多少、什么时候停、怎么判断），`tools/kit.py` 负责手脚（取网页和 App Store 数据、存事实、记住哪些网站不让读、保存现在算数的判断、到期提醒）。`kit.py` 不打分、不排名、不下结论。

## 安装

要有 Python 3.9 以上（macOS 自带的就行，不用装别的包）和能联网搜索的 Claude Code 或 Codex。

```bash
git clone https://github.com/xiatiandeairen/research-kit.git && cd research-kit
mkdir -p ~/.claude/skills                                          # Codex：~/.codex/skills
ln -s "$PWD/research-money" ~/.claude/skills/research-money
ln -s "$PWD/research-tech" ~/.claude/skills/research-tech
```

开一个新会话，输入 `/research-money 二次元的人，有什么赚钱机会`。第一次用会先问你几件事（人在哪、怎么收款、会什么、每周多少时间、能花多少钱），存进 `profile.md`，以后不再问。这些 skill 只能手动调用，不会自己触发。

可选：装了 `pdftotext`（poppler）时能直接读 PDF；装了 [Agent Reach](https://github.com/Panniantong/Agent-Reach) 并自己登录后能读 X；GitHub 数据用 `gh`。

## 读不到的平台：你搜，它来读

小红书、Reddit 不许程序读，闲鱼搜索要登录，抖音站内也读不到。它不会绕过去，而是先用公开数据给出当前的答案；只有会改变结论时，才给你最多三个精确的搜索词。你把截图或文字丢进来，它存好再接着分析。

## 你的数据

放在 `$RESEARCH_KIT_DATA`，没设时用 `$XDG_DATA_HOME/research-kit`（默认 `~/.local/share/research-kit`）。读过的网页缓存在 `$RESEARCH_KIT_CACHE`（默认 `~/.cache/research-kit`），删掉不影响数据。

- `profile.md`：你的情况和偏好，所有 skill 共用。情况变了会更新并告诉你，新偏好要你点头才写。
- `topics.jsonl`：每个主题现在算数的判断、下一步、哪天回来问结果、你动手后的结果。到期提醒只在你下次用 `research-money` 时出现，没有后台通知。只追加，旧判断留作历史。
- `money/<主题>/<日期>.md`：给你看的全文，加上没放进去的证据和候选。
- `observations/`：读到的事实，每条有出处和日期，注明引文有没有和原文核对过。
- `clips/`、`clips.jsonl`：你带回来的截图和文字。
- `access.jsonl`：哪些网站不让读。`sources.md`：哪个入口怎么读、数字有什么偏差。
- `tech/`：`research-tech` 的判断。

skill 不会提交或推送这个目录。里面有你的个人情况和别人帖子的摘录，宜保持私有。

## 目录

- `research-money/`、`research-tech/`：skill 本体；`references/` 按需读，`evals/` 是场景评测。
- `sources/`：每个数据源怎么取、存成什么、有什么偏差。
- `tools/kit.py`、`tools/fetch.py`：命令行工具，用法见 `python3 tools/kit.py --help`。
- 测试：`python3 -m unittest discover -s tests`，不连外网。
