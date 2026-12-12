# 安装数：Homebrew、VS Code 插件

全部免登录。量的是开发者工具的真实安装：采用阶梯里的安装下载层。

| 地址 | 拿到什么 |
| --- | --- |
| `https://formulae.brew.sh/api/formula/<名>.json`、`https://formulae.brew.sh/api/cask/<名>.json` | 一个命令行工具（formula）或桌面应用（cask）的说明和 `analytics`：近 30、90、365 天的安装数 |
| `https://formulae.brew.sh/api/analytics/install/30d.json`、`.../cask-install/30d.json` | 全部 formula 或 cask 的 30 天安装排行（找候选、雷达用） |
| `POST https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery`，头 `Accept: application/json;api-version=7.1-preview.1`，body `{"filters":[{"criteria":[{"filterType":7,"value":"<发布者.插件名>"}]}],"flags":256}` | 插件统计：`install`（累计安装）、`updateCount` |

## 存成观察

| 事实 | kind | url | 说明 |
| --- | --- | --- | --- |
| Homebrew 安装数 | `stats` | `https://formulae.brew.sh/formula/<名>` 或 `.../cask/<名>` | value 写三个窗口的数；身份 `brew:formula/<名>`、`brew:cask/<名>`（同名的 formula 和 cask 是两个东西，如 codex） |
| VS Code 累计安装 | `stats` | `https://marketplace.visualstudio.com/items?itemName=<发布者.插件名>` | 身份 `vscode:<发布者.插件名>` |

## 可重复的计数

都是快照，不能回补：Homebrew 是从查询日往前滚的 30/90/365 天窗口，粗看趋势用"30 天 × 12 对比 365 天"；VS Code 只有累计数，靠两次快照相减。比较时用同类之间的份额。

## 局限

Homebrew 只覆盖 Mac 上用 brew 装的人，且用户可关掉统计；VS Code 只覆盖这个插件市场（Cursor 等编辑器的另一个市场不在内）。2026-12-12 实测：cask `codex` 30 天 534,146，`claude-code` 216,011；Cline 累计 6,197,738。
