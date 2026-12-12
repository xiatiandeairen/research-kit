# Hugging Face

公开接口，免登录。量的是模型和数据集的使用：采用阶梯里的安装下载层（模型方向）。

| 地址 | 拿到什么 |
| --- | --- |
| `https://huggingface.co/api/models?search=<词>&sort=downloads&limit=<n>` | 按下载排的模型：`id`、`downloads`（近 30 天）、`likes`、`tags` |
| `https://huggingface.co/api/models?sort=trendingScore&limit=<n>` | 当前热门模型（雷达用） |
| `https://huggingface.co/api/models/<org>/<model>` | 单个模型的下载、点赞、更新时间 |

## 存成观察

一个模型的下载和点赞：`kind: stats`，url 用模型页 `https://huggingface.co/<org>/<model>`，身份 `hf:<org>/<model>`（数据集、空间带前缀 `hf:datasets/…`、`hf:spaces/…`）。

## 可重复的计数

`downloads` 是从查询日往前滚的 30 天，只能快照，靠前后相减；比较时用同类模型之间的份额。

## 局限

量化版、转格式版（如 `…-GGUF`）由第三方发布，下载分散在多个仓库，算一个模型家族要把它们加起来，并写明加了哪些。
