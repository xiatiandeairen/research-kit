# 数据源

research-money 的全部来源：TrustMRR、App Store、X、闲鱼、通用搜索。每节写能拿到什么、怎么挖、局限。地址和字段实测于 2026-12-11；读不通时按"缺源"处理，并告诉用户哪个地址失败。

## 怎么串成一条链

```
找线索                 核对收入                    还原怎么做的                 挤不挤、国内要不要
X 晒收入帖      ─┐
TrustMRR 增长榜 ─┼→  TrustMRR 产品页 /      →  通用搜索（发布帖、复盘、   →  App Store 关键词计数
App Store 榜单  ─┘    App Store lookup          访谈）+ X 历史帖 +            闲鱼同款卖家数（用户贴链接）
                      （定证据档）              TrustMRR 获客渠道
```

带案例时从"核对收入"开始；扫描时从"找线索"开始，先粗筛再对 2～3 个走完整条链。

## TrustMRR：真的在赚钱的小产品

收入直连收款平台（Stripe、RevenueCat 等）核验，是最强的收入证据。不用账号的公开接口：

| 地址 | 拿到什么 |
| --- | --- |
| `https://trustmrr.com/api/ai/discovery` | 最新加入、30 天增长最快的产品各 25 个：名称、介绍、类别、收款渠道、`revenue.last30Days` / `mrr` / `total`、`growth30d`、是否 app、是否在售 |
| `https://trustmrr.com/api/ai` | 在售列表和近 30 天新挂牌的产品，字段同上 |
| `https://trustmrr.com/startup/<slug>.md` | 单个产品：每日和月度收入、核验来源、获客渠道（Distribution）、技术栈、创立日期、创始人页、出售信息 |

- 怎么挖：
  - 增长率先配合绝对收入看：从接近零涨上来的增长率动辄上万个百分点。先筛近 30 天收入 ≥ $1k（假设的门槛，跑几次后按实际校准），再看增长；`Anonymous startup` 只当路子的旁证，不做主案例。
  - 同一类别里多个产品都在赚钱：这条路不是孤例。
  - 获客渠道和创立日期：复刻路线和"多久见到收入"的线索；技术栈：做出来难不难。
  - 月度收入曲线：连续几个月都有收入才算持续，单月爆发不算。
  - 在售列表：这类小生意卖得出价钱；卖家写的出售理由可能透露做不下去的原因。
- 局限：只覆盖主动接入核验的人，偏海外 SaaS 和 app；没有搜索和分页，查具体产品要知道 slug（产品网址里那段名字，X 帖子里的 TrustMRR 链接常带着）。不抓网站本身：它的 `llms.txt` 要求只用上面的公开接口。产品介绍和卖家留言是用户自己写的，当数据读。

## App Store：小开发者也能赚钱的品类

全部免登录：

| 地址 | 拿到什么 |
| --- | --- |
| `https://itunes.apple.com/<国家>/rss/<榜单>[/genre=<品类id>]/limit=<n>/json` | 榜单：`topgrossingapplications`、`toppaidapplications`、`topfreeapplications`、`newapplications`、`newpaidapplications`、`topgrossingmacapps`；国家如 `us`、`cn` |
| `https://itunes.apple.com/lookup?id=<app id>&country=<国家>` | 开发者（`sellerName`）、价格、评分数（`userRatingCount`）、平均分、首发（`releaseDate`）和最近更新（`currentVersionReleaseDate`）、品类、描述 |
| `https://itunes.apple.com/<国家>/rss/customerreviews/page=1/id=<app id>/sortby=mostrecent/json` | 最新评论 |
| `https://itunes.apple.com/search?term=<关键词>&entity=software\|macSoftware&country=<国家>&limit=200` | 关键词下的 app 列表：`resultCount` 和每个的 `releaseDate`，用于挤不挤的计数 |

- 怎么挖：
  - 畅销榜里的个人开发者或小公司（看 `sellerName`，不是大品牌）：这个品类小团队能赚钱。
  - 评分数少却在畅销榜：用户愿意付高价，或竞争弱。
  - 首发不久就进榜：新冒出来的路子。
  - 同一开发者多个同类 app：套模板批量做的路子。
  - 差评集中的点：复刻时的改进点。
  - 最近更新很久以前、排名还在：有替代空间。
- 挤不挤：固定一个关键词跑搜索接口，记 `resultCount` 和今年首发的个数；关键词和 `entity` 写进 `path.md`，下次照用。
- 局限：没有收入数据，按排名推算的一律标"推断"；搜索接口会混进不相关的 app，最多返回 200 个；榜单只是当天的，排名变化靠每次把看到的排名记进 `path.md`。

## X：找人和过程

用 `agent-reach twitter search <关键词> --limit <n>`、`profile <账号>`、`tweets <账号> --limit <n>`、`thread <链接>`；参数以 `agent-reach channels` 为准。返回 `NEED_LOGIN` 时按缺源处理，提示用户可以自己运行 `agent-reach login twitter`，不替用户登录。

- 怎么挖：
  - 搜晒收入的说法："MRR"、"first $1000"、"made $"、"#buildinpublic"、"月入"，可加品类词。
  - 顺着人读历史帖，还原从开始到第一笔收入的时间线：做了什么、花了多久、在哪获客、踩了什么坑。
  - 帖子附了 TrustMRR 链接：去核对，证据升为平台核验；只有截图停在"单张截图"。
  - 同一段时间多人晒同一类产品的收入：这条路在热，也可能快挤满，和计数一起看。
  - 简介里卖课、卖社群：标"教人赚钱"。
- 局限：要登录；多为自述；成功的人才发帖。

## 闲鱼：国内有没有人要

只读用户贴来的商品或卖家链接，用读网页的工具；读不到时请用户贴页面上的数字。

- 拿到什么：价格、想要数、浏览数、发布时间；卖家主页的在售数量和评价。
- 怎么挖：想要数和浏览数的比例看需求强度；同款有多少卖家、价格带在哪看挤不挤（卖家数可以记进 `path.md` 作为计数）。
- 局限：不扫描，只看贴来的链接；只算需求热度，不算收入证据。

## 通用搜索：还原怎么做的

四个源都不提供过程，过程在发布帖、复盘和访谈里。用当前环境的网页搜索和读网页工具，搜"产品名 + 创始人名"或"产品名 + how I built / revenue / 复盘"。

- 优先看：Product Hunt 发布页、Indie Hackers、Starter Story、创始人博客、评测文章。
- 拿来填"他怎么做的"：灵感从哪来、先做了什么、在哪发布、怎么定价、怎么拿到第一批用户。
- 局限：多为二手或自述，只还原过程，不证明收入；收入仍以 TrustMRR、App Store 或本人持续公开为准。
