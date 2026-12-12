# GitHub

用 `gh`（或 `agent-reach github search|read`）：

- `gh search repos "<词>" --sort stars --limit <n> --json fullName,stargazersCount,updatedAt,description`：开源同类和 star 数。
- `gh search issues "<词>" --repo <owner/repo> --sort reactions --limit <n> --json title,url,commentsCount,state,createdAt`：按点赞排的功能请求和抱怨。
- `gh issue view <链接> --comments`：issue 正文和讨论。

## 存成观察

- issue：`kind: issue`，url 用 issue 链接，value 写状态和评论数，quote 放原话。
- 仓库的 star 数、最近更新：`kind: stats`，url 用仓库链接。

## 局限

只覆盖开源同类；star 多不等于好用，要看最近更新和 issue 是否有人回。
