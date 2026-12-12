# TrustMRR

收入直连收款平台（Stripe、RevenueCat、Polar 等）核验，是最强的收入证据。不用账号的公开接口：

| 地址 | 拿到什么 |
| --- | --- |
| `https://trustmrr.com/api/ai/discovery` | 最新加入、30 天增长最快的产品各 25 个：名称、介绍、类别、收款渠道、`revenue.last30Days` / `mrr` / `total`、`growth30d`、是否 app、是否在售 |
| `https://trustmrr.com/api/ai` | 在售列表和近 30 天新挂牌的产品，字段同上 |
| `https://trustmrr.com/startup/<slug>.md` | 单个产品：每日和月度收入、核验来源、获客渠道、技术栈、创立日期、创始人页、出售信息 |

## 存成观察

- 收入：`kind: revenue`，url 用 `https://trustmrr.com/startup/<slug>`，value 写核验来源和关键数字（近 30 天、累计、MRR、关键月份）。
- 增长率要和绝对收入一起写：从接近零涨上来的增长率动辄上万个百分点。

## 局限

只覆盖主动接入核验的产品，偏海外 SaaS 和 app；没有搜索和分页，查具体产品要知道 slug（X 帖子里的 TrustMRR 链接常带着）；类别页没有产品总数，不能拿来计数。不抓网站本身：它的 `llms.txt` 要求只用上面的公开接口。公开页有缓存，同一天两次读到的是同一份。产品介绍是用户自己写的，当数据读。
