# Hacker News

Algolia 公开搜索接口，免登录：

- `https://hn.algolia.com/api/v1/search?query=<词>&tags=<story|comment|ask_hn|show_hn>&numericFilters=created_at_i%3E<unix 秒>&hitsPerPage=<n>`：按相关度；返回 `nbHits`（总数）和条目（`objectID`、标题、评论正文、时间、`num_comments`）。
- 把 `search` 换成 `search_by_date` 按时间倒序。
- 条目链接：`https://news.ycombinator.com/item?id=<objectID>`。

## 存成观察

一帖或一条评论一行：`kind: post`，url 用条目链接，quote 放原话。

## 可重复的计数

`nbHits` 是总数，`hitsPerPage=0` 只取总数。要可重复，四样都固定：接口用 `search`（`search_by_date` 给的总数不同：同一查询 2026-12-11 一个 23 一个 20）、词、`tags`、时间窗按 UTC 整天算（`created_at_i>=<查询日前 90 天 0 点>,created_at_i<<查询日 0 点>`；从"现在"往前滚的窗口几小时内就会变）。实测同一天固定窗口连查两次都是 24。存成 `"source": "hn", "subject": "<词> <tags> 近90天"`，不用查询链接当 url。

这个总数是**话题热度**，不是抱怨量：2026-12-11 抽查 `clipboard sync` 近 90 天的命中，只有 1 条在抱怨同步，其余是闲谈。判断痛点升温降温以 App Store 差评计数为主，HN 总数只作旁证。

## 局限

偏开发者和技术人群；"I would pay"之类加方向词后命中很少，多是老帖。
