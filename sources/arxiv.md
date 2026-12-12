# arXiv

公开接口，免登录，请求之间隔 3 秒。量的是研究界的投入：采用阶梯里的研究层。

| 地址 | 拿到什么 |
| --- | --- |
| `https://export.arxiv.org/api/query?search_query=<查询>&max_results=1` | Atom XML；`opensearch:totalResults` 是总数。`max_results=0` 会返回 500，用 1 |
| `https://export.arxiv.org/api/query?search_query=<查询>&sortBy=submittedDate&sortOrder=descending&max_results=<n>` | 最新论文：标题、摘要、链接 |
| `https://arxiv.org/abs/<id>` | 论文页 |

查询写法：短语加引号并 URL 编码，`abs:%22LLM+agents%22`；分类 `cat:cs.AI`；时间窗 `submittedDate:%5B<YYYYMMDD>0000+TO+<YYYYMMDD>2359%5D`；用 `+AND+` 连接。

## 存成观察

- 一篇论文：`kind: post`，url 用论文页，quote 放摘要里的关键句。身份 `arxiv:<id>`，去掉版本号。
- 月数：没有单独链接，`"source": "arxiv", "subject": "<短语> abs 月度"`，value 写"YYYY-MM：<数>"；对照用同一窗口的分类总数，存成另一条 `"subject": "cat:cs.AI 月度"`。

## 可重复的计数

整月窗口，可以回补任意月份。2026-12-12 实测同一窗口连查两次都是 198。只看占分类总数的比例（同期 cs.AI 6 月 5619、10 月 6639、11 月 5793，整体会波动）。

## 局限

刚结束的那个月可能还没收全（2026-11 各短语都偏低）：最近一个月只作参考，判断看前面几个月。摘要词会随叫法变化（"RAG" 说法换成 "agentic retrieval"），定数法时抽查前 20 条，必要时一个数法用两个短语。
