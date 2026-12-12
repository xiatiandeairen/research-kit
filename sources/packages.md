# 包注册表：npm、PyPI、crates.io、deps.dev

全部免登录。量的是"有人在装、有包在依赖"：采用阶梯里的安装下载层和被依赖层。

| 地址 | 拿到什么 |
| --- | --- |
| `https://api.npmjs.org/downloads/range/<起>:<止>/<包>` | npm 每日下载，起止为 `YYYY-MM-DD`，最长 18 个月；作用域包照写 `@scope/name` |
| `https://pypistats.org/api/packages/<包>/overall?mirrors=false` | PyPI 近 180 天每日下载（`category: without_mirrors`），按月相加 |
| `https://crates.io/api/v1/crates/<包>/downloads` | crates.io 近 90 天每日下载（按版本，按日相加）；请求要带 User-Agent |
| `https://crates.io/api/v1/crates/<包>` | 总下载、近 90 天下载、最近更新 |
| `https://pypi.org/pypi/<包>/json`、`https://registry.npmjs.org/<包>` | 最新版本、各版本发布时间（算发版频率） |
| `https://api.deps.dev/v3alpha/systems/<npm\|pypi\|cargo>/packages/<包，URL 编码>/versions/<版本>:dependents` | 依赖这个版本的包数：`dependentCount`、`directDependentCount` |
| `https://api.deps.dev/v3/systems/<系统>/packages/<包>` | 全部版本，`isDefault` 标出当前默认版本（查依赖方时用它） |

## 存成观察

| 事实 | kind | url | 说明 |
| --- | --- | --- | --- |
| 某包某个整月的下载 | `count` | 下载接口链接 | value 写"YYYY-MM：<数>"；一个月一行 |
| 依赖方数 | `stats` | deps.dev 链接 | value 写版本和三个数；只能当天快照 |
| 发版频率、最新版本 | `stats` | 注册表链接 | 如"近 90 天发版 9 次，最新 1.32.2" |

同一个包的注册表、下载统计、deps.dev 链接推出同一个身份（`npm:<包>`、`pypi:<包>`、`crates:<包>`），下载、依赖、版本排在一条历史里。PyPI 包名按规范化处理（大小写、`_` `.` `-` 视为同一个）。

## 可重复的计数

- 用整月窗口，回补 6 个月（PyPI 只留 180 天）。同一天补的历史窗口会被 `add` 报成"第 N 次（上次同一天）"，那是补历史，不是重查。
- PyPI 的 180 天窗口，最早那个月往往不完整（2026-12-12 查时 6 月只有 17 天）：按月相加前数一下天数，不完整的月不用。
- 只看份额或对照，不看原始数：全站下载会整体波动（2026-12-12 实测：PyPI `requests` 日均 6～8 月约 5,500 万，9 月掉到约 4,000 万，很多包 8→9 月同时大跌）。两种算法：
  - 同类份额：候选包各自除以候选总和（选型、路线内比较首选）。
  - 基线包：PyPI 除以 `requests`，npm 除以 `react`，存基线包本身的计数。
- 依赖方没有历史，靠每次快照相减；取当前默认版本，版本变了照记，写明版本。

## 局限

下载含 CI 和镜像（PyPI 已去镜像），被别的包依赖会把下载带上去：下载是采用的代理，不是用户数，要和依赖方、招聘、一手资料同向才下"事实"。包改名（如 TensorFlow Lite 改名 LiteRT）时同一数法记两个包名一起数。deps.dev 对部分 PyPI 包查不到依赖方（2026-12-12：`langgraph` 返回 not found）。
