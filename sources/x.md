# X

用 `agent-reach twitter search "<词>" --limit <n>`、`profile <账号>`、`tweets <账号> --limit <n>`、`thread <链接>`；参数以 `agent-reach channels` 为准。返回 `NEED_LOGIN` 时按缺源处理，提示用户可以自己运行 `agent-reach login twitter`，不替用户登录。

## 存成观察

一条推文一行：`kind: post`（晒收入时 `revenue`，证据档按截图或自述），url 用推文链接，quote 放原话。

## 局限

要登录；多为自述；成功的人才发帖。只返回少量结果，不做计数。
