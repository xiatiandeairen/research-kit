# Reddit

经 Agent Reach，免登录走公开网页：

- `agent-reach reddit search "<词>" --limit <n>`：帖子标题、链接、作者、时间、正文开头。
- `agent-reach reddit read <链接>`：帖子正文和热门评论。
- `agent-reach reddit subreddit <版块> --limit <n>`：某版块最新帖子。走的不是公开网页，2026-12-11 实测免登录时不可用（`UPSTREAM_BROKEN`）；想看某版块就用 search 加版块名（如 `"clipboard r/macapps"`）。

参数以 `agent-reach channels` 为准。

## 存成观察

一帖或一条评论一行：`kind: post`，url 用帖子或评论链接，quote 放原话。

## 局限

只返回 `--limit` 那么多条，没有总数，**不能做可重复的计数**，只用来找原话和当第二个独立来源。通用句式（"is there an app""I would pay"）不带方向词时结果几乎都是噪音。
