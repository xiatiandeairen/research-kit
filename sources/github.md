# GitHub

用 `gh`（或 `agent-reach github search|read`）：

- `gh search repos "<词>" --sort stars --limit <n> --json fullName,stargazersCount,updatedAt,description`：开源同类和 star 数。
- `gh search issues "<词>" --repo <owner/repo> --sort reactions --limit <n> --json title,url,commentsCount,state,createdAt`：按点赞排的功能请求和抱怨。
- `gh issue view <链接> --comments`：issue 正文和讨论。
- `gh api repos/<owner>/<repo> --jq '{stars:.stargazers_count,pushed:.pushed_at,open_issues:.open_issues_count}'`：star、最近推送、open issue 数。
- `gh api "repos/<owner>/<repo>/releases?per_page=30" --jq '.[].published_at'`：发版时间，算近 90 天发版次数。
- `gh api -X GET search/repositories -f q='topic:<topic> created:<起>..<止> stars:>=5' --jq .total_count`：某月新建、至少 5 star 的仓库数。
- `https://github.com/trending?since=weekly`（网页，非官方，雷达用）：本周 star 涨得快的仓库。

## 存成观察

- issue：`kind: issue`，url 用 issue 链接，value 写状态和评论数，quote 放原话。
- 仓库的 star 数、最近更新、近 90 天发版次数：`kind: stats`，url 用仓库链接。

## 可重复的计数

某 topic 某整月新建的仓库数，用 `"source": "github", "subject": "topic:<topic> created stars>=5 月度"`，value 写"YYYY-MM：<数>"，可以回补。必须加 `stars:>=5`：不加时 2026-11 的 `topic:ai-agents` 是 211,639 个（10 月 26,235，被批量建的仓库撑起来），加了是 1,727。门槛按查询当天的 star 算，老月份的仓库会继续涨 star，同一窗口隔段时间再查会变大：只比同一天查出来的几个月，不拿今天的数和上次存的数比。star 不能回补（要翻完全部加星记录），只存当天快照。

## 局限

只覆盖开源同类；star 多不等于好用，要看最近更新和 issue 是否有人回。
