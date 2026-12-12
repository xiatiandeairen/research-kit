# Hacker News

Algolia 公开搜索接口，免登录：

- `https://hn.algolia.com/api/v1/search?query=<词>&tags=<story|comment|ask_hn|show_hn>&numericFilters=created_at_i%3E<unix 秒>&hitsPerPage=<n>`：按相关度；返回 `nbHits`（总数）和条目（`objectID`、标题、评论正文、时间、`num_comments`、`points`）。
- 把 `search` 换成 `search_by_date` 按时间倒序。
- 高分帖：`numericFilters` 里加 `points%3E<n>`。
- 条目链接：`https://news.ycombinator.com/item?id=<objectID>`。

## 存成观察

一帖或一条评论一行：`kind: post`，url 用条目链接，quote 放原话。

## 可重复的计数

`nbHits` 是总数，`hitsPerPage=0` 只取总数。要可重复，这几样都固定：

- 接口用 `search`（`search_by_date` 给的总数不同：同一查询 2026-12-11 一个 23 一个 20）。
- 关掉模糊匹配：加 `typoTolerance=false&queryType=prefixNone`。不加时 "RAG" 会匹配到 "Rage" 等词：2026-12-12 同一个月的 story，默认 1775 条，关掉后 28 条。
- 词和 `tags`。
- 时间窗按 UTC 整天算：`created_at_i>=<起点 0 点>,created_at_i<<终点 0 点>`，用整月或"查询日前 90 天"；从"现在"往前滚的窗口几小时内就会变。实测同一天固定窗口连查两次结果一样。

没有单独链接，存成 `"source": "hn", "subject": "<词> <tags> 精确 <窗口说法>"`，不用查询链接当 url；整月窗口的 value 写"YYYY-MM：<数>"。2026-12-12 之前的 HN 计数没关模糊匹配，subject 里没有"精确"，算旧数法：不和新数法的数比，重数时按新参数另起一条。

讨论数是**话题热度**，不是抱怨量，也不是采用：2026-12-11 抽查 `clipboard sync` 近 90 天的命中，只有 1 条在抱怨同步，其余是闲谈。判断痛点升温降温以 App Store 差评计数为主，HN 只作旁证。

## 招聘帖：Who is hiring

每月 1 日 `whoishiring` 账号发 "Ask HN: Who is hiring? (<月份>)"。公司把招聘发成顶层回复，求职者和讨论在下面一层；可以一直回补到 2011 年。

- 找帖：`search_by_date?tags=story,author_whoishiring&query=who%20is%20hiring`，取标题以 "Ask HN: Who is hiring" 开头的。
- 取顶层帖：`https://hn.algolia.com/api/v1/items/<帖子 id>`，返回整棵树，`children` 就是顶层帖（有正文的才算）；文件较大，超时设 2 分钟并重试。
- 数某词：对每个顶层帖去掉 HTML 标签后按正则匹配，如 agent 用 `\bagents?\b|\bagentic\b`（不分大小写），MCP 用 `\bMCP\b`（区分大小写）；分母是当月顶层帖数。
- 只数已结束的月份：当月的帖还在陆续增加。
- 存成 `"source": "hn", "subject": "hiring 顶层 <词或正则> 月度"`，value 写"YYYY-MM：<命中>/<顶层帖数>"。

不要用搜索接口加 `tags=comment,story_<id>` 来数：它把求职者的回帖也算进去，2026-11 "agent" 的命中里只有 13/20 是招聘。按顶层帖数，2026-10、11、12 月是 67/248、63/233、66/221（12-12 查，12 月未完），同一天连查两次一样；抽查 11 月 20 条，19 条是讲 AI agent 的公司招聘，1 条是放错层的求职帖（以 "Location:" 开头）。定数法时都要这样抽查，相关少于 15 条就换词。

## 局限

偏开发者和技术人群，招聘帖偏美国创业公司；"I would pay"之类加方向词后命中很少，多是老帖。
