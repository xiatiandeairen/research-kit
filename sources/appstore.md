# App Store

全部免登录，直接用 `kit.py appstore`：`search <词> --country cn [--mac]`（存下结果数和今年首发数）、`lookup <id> ...`（存下价格和评分数）、`reviews <id> --pages 10 --stars 2`（差评，带评论 id）、`chart <榜单> --country cn [--genre <品类id>]`。它会自己隔开请求：苹果大约每分钟只让查 20 次，连着打会 403（2026-12-13 实测）。下面是它用的地址，要别的字段时再直接取。

| 地址 | 拿到什么 |
| --- | --- |
| `https://itunes.apple.com/<国家>/rss/<榜单>[/genre=<品类id>]/limit=<n>/json` | 榜单：`topgrossingapplications`、`toppaidapplications`、`topfreeapplications`、`newapplications`、`newpaidapplications`、`topgrossingmacapps`；国家如 `us`、`cn` |
| `https://itunes.apple.com/lookup?id=<app id>&country=<国家>` | 开发者（`sellerName`）、价格、评分数（`userRatingCount`）、平均分、首发（`releaseDate`）、最近更新（`currentVersionReleaseDate`）、品类、描述 |
| `https://itunes.apple.com/<国家>/rss/customerreviews/page=<1..10>/id=<app id>/sortby=mostrecent/json` | 最新评论，每页 50 条，最多 10 页（第 11 页为空）：星级 `im:rating`、标题、正文、版本、评论 id（`id.label`）|
| `https://itunes.apple.com/search?term=<关键词>&entity=software\|macSoftware&country=<国家>&limit=200` | 关键词下的 app：`resultCount`，每个的 `releaseDate`、`userRatingCount`、价格 |

## 存成观察

| 事实 | kind | url | 说明 |
| --- | --- | --- | --- |
| 某 app 在某榜第几 | `rank` | app 页面或 lookup 链接 | value 写"<国家> <榜单> 第 N" |
| 评分数、平均分、价格 | `stats` / `price` | 同上 | |
| 一条评论 | `review` | `https://itunes.apple.com/<国家>/review?id=<app id>` | 加 `"id": "<评论 id>"`，quote 放原话 |
| 关键词计数 | `count` | 搜索链接本身 | 身份含平台、国家、关键词，同一个链接就是同一种数法 |

## 可重复的计数

- 关键词计数：固定关键词、`entity`、国家，记 `resultCount` 和今年首发数。
- 差评计数：固定几个 app，读满最近 500 条（10 页），数含某关键词的 ≤2 星条数。没有单独链接，用 `"source": "appstore", "subject": "<app id 列表> 最近500条 ≤2星 含<词>"`。

## 局限

Mac：`toppaidmacapps`、`topgrossingmacapps` 返回空榜（`topfreemacapps` 有数据），Mac app 的 `userRatingCount` 恒为 0（2026-12-11 实测），所以 Mac 方向的卖点靠 TrustMRR、定价和评论数，不靠榜单和评分数。没有收入数据，按排名推算的一律标"推断"；搜索接口会混进不相关的 app，最多返回 200 个；榜单只代表当天；评论只能看到最近 500 条。
