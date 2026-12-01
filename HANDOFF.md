# 纳斯达克100 追涨回测：交接说明

给在另一台电脑上接手的 Claude 看。这个文件和脚本、数据放在同一个文件夹里。

## 网页在哪里

- 地址：https://claude.ai/artifact/BvKyUkky5ta7uXPPCHGNyx
- 类型：Dashboard。必须登录创建它的同一个 claude.ai 账号才能编辑。
- 改之前先用 Artifact 工具 `action: "read"` 读这个地址，再按返回的类型说明操作。内容不是发布文件，而是用 ArtifactData 写进它的数据库：
  - `dash/meta`：标题
  - `datasets/yearly`、`datasets/picks`、`datasets/top1`：数据源，指向上传的 CSV
  - `files/index.html`：页面，字段是 `{text}`
- 写入前读一下文档拿到当前 `version`，作为 `if_version` 传入。不要假设版本号。
- 换 CSV 的步骤：Artifact `publish` 加 `url`、`asset: true`、`file_path` 上传，再 `update` 对应 `datasets/<id>` 的 `source.url`、`source.name`、`updated`。
- 本文件夹的 `index.html` 是发布时的页面副本。以线上版本为准。

## 页面结构

- 标签页一 `p-top10`：策略一，上一年涨幅前十，等权。原样保留，用户明确要求不要删。
- 标签页二 `p-top1`：策略二，全仓上一年第一名。内容在 `<template id="tpl-top1">`，第一次打开时才克隆。
- 标签页三 `p-top3`：策略三，前三等权 + 回撤减半 + 8% 止损。内容在 `<template id="tpl-top3">`，数据集 `datasets/s3_yearly`、`datasets/s3_picks`（`s3.py` 生成）。
- 标签页四 `p-pk`：股票 PK，用户自选最多 8 只股票和日期区间对比。内容在 `<template id="tpl-pk">`；数据集 `datasets/pk_prices`、`datasets/pk_calendar`（`pk.py` 生成，日线对数价差分编码）。所选股票和日期存在页面参数 `pk_tickers`、`pk_start`、`pk_end`，只在页面里计算，不重新取数。
- 标签页五 `p-panic`：恐慌时买入。内容在 `<template id="tpl-panic">`；数据集 `datasets/panic_daily`（`panic.py` 生成：VIX、VXN 及其 3 年百分位，QQQ、SPY、SOXX 日线）。持有时间、门槛、指标、买入方式、起始时间、显示哪些线都是页面内的状态。
- 新策略继续加标签页，不要改动已有标签页。

## 策略口径

- 持有年 2011–2025 共 15 年。2026 年截至 2026-10-23，单独标注，不计入 15 年汇总。
- 用户的做法：每年年初全部卖出，把全部资金平分买入新名单，用刚结束那一年的涨幅选股。不能用当年涨幅，那是未来数据。
- 策略一候选：选股年年初的成分股。
- 策略二候选：选股年年初的成分股，加上当年任何时候加入指数的公司（`changes.json`）。必须有完整一年价格才能排序。
- 同一公司的两类股票只算一次（`bt2.py` 的 `CLASS`）。
- 不计手续费和税。

## 已得到的结果（2011–2025，1 单位滚动）

| 做法 | 倍数 | 年化 |
|---|---|---|
| QQQ（分红再投资） | 12.86 | 18.6% |
| 策略一：前十等权 | 9.72 | 16.4% |
| 策略二：第一名 | 5.52 | 12.1% |
| 前三等权（只在聊天里给过，未上网页） | 24.05 | 23.6% |

前 N 名对 N 非常敏感（前二 8.82，前四 14.28，前六 11.57），已向用户说明前三很可能是运气。

`dd.py` 测过 QQQ 的回撤控制（未上网页），到 2026-10-23：

| 做法 | 1999 年底起：倍数 / 年化 / 最大回撤 | 2010 年底起：倍数 / 年化 / 最大回撤 |
|---|---|---|
| 一直持有 QQQ | 9.15 / 8.6% / −83% | 14.74 / 18.6% / −35% |
| 200 日均线 | 8.76 / 8.4% / −57% | 7.96 / 14.0% / −22% |
| 10 个月均线 | 20.11 / 11.8% / −36% | 8.68 / 14.6% / −29% |
| 60% QQQ + 40% IEF | 6.94 / 7.5% / −60% | 6.28 / 12.3% / −28% |

用户可能想继续做的：可选前 N 名的标签页、回撤控制对比标签页、按月调仓的动量、均线过滤。都还没做，先问用户要哪个。

## 脚本和数据

先安装依赖，在本文件夹里运行，脚本都用相对路径：

```bash
pip install yfinance pandas requests lxml
```

| 文件 | 用途 |
|---|---|
| `bt2.py` | 策略一，生成 `yearly.csv`、`picks.csv`、`gaps.json`，也是其他脚本引用的核心 |
| `s2.py` | 策略二，生成 `top1.csv` |
| `pk.py` | 股票 PK 标签页的数据，生成 `pk_prices.json`、`pk_calendar.json` |
| `panic.py` | 恐慌时买入标签页的数据，生成 `panic_daily.json`；原始文件在 `data_src/`（GitHub 转存的 QQQ、SPY、SOXX，来源写在脚本开头） |
| `vxn.csv` | VXN 日收盘，2001-02-02 至 2026-10-20：2009-09-14 起是 Cboe 官方格式文件（GitHub rellis3/MacroFXModel 转存，与另两份转存逐日一致），之前是 FRED VXNCLS（GitHub NemesiP/volatility-forecasting 转存）；2010-04-27 的 Cboe 值是重复的旧值，改用 FRED。`source` 列标明出处 |
| `vix.py` | 用 VIX 管理 QQQ 仓位的各种做法（`--sens`、`--fear`、`--pct`），只打印；VIX 数据在 `vix.csv` |
| `s3.py` | 策略三（前三 + 回撤减半 + 止损），用日线逐日模拟，生成 `s3_yearly.csv`、`s3_picks.csv` |
| `topn.py` | 前 1 到 10 名对比，只打印 |
| `dd.py` | QQQ 回撤控制对比，只打印，运行时联网下载 |
| `refresh_px.py` | 按 `px.pkl` 现有的列重新下载 Yahoo 复权价，更新数据用这个 |
| `dl.py` | 下载 Yahoo 价格到 `px.pkl`。后来又手工补过改名和新增代码，单独重跑会丢数据，不要直接用 |
| `revs.py`、`parse.py`、`names.py`、`changes.py` | 从维基百科历史版本（`wt_*.txt`）解析成分股、公司名、变动表 |
| `need.py`、`fetchmt.py` | 找缺数据的代码，解析 Macrotrends 存档页面 |
| `px.pkl` / `px.csv.gz` | 日线复权价。`px.pkl` 读不了时运行：`python -c "import pandas as pd; pd.read_csv('px.csv.gz',index_col=0,parse_dates=True).to_pickle('px.pkl')"` |
| `s1_data.json` | 1stock1.com 的逐年涨跌，退市公司的主要来源 |
| `mt.json` | Macrotrends 网页存档的逐年涨跌 |
| `manual.json` | 手工计算的收益：Virgin Media 2013、21 世纪福克斯 2019、华纳兄弟探索 2026 |
| `delist.json` | 退市年份 |

## 数据来源和收益查找顺序

`bt2.py` 的 `yret()`：`manual.json` → Yahoo（`RENAME` 处理改名，`BAD` 排除被别的公司占用的代码）→ 1stock1 → Macrotrends 存档。

- Yahoo 已删除退市公司的历史，很多代码也被重新使用，所以不能只看代码有没有数据。
- 不要绕过网站的安全验证：Macrotrends、stockanalysis 直连会触发验证，Stooq 有工作量证明校验，都没有使用。Wayback Machine 有限流，请求要慢。1stock1.com 可以直接访问。

## 已知问题

1. `delist.json` 是凭记忆手写的。2026-11 用价格数据做过一轮核对：WLTW 原写 2016 年退市是错的（2022 年只是改代码为 WTW），已删除；FOX、FOXA 的代码 2019 年起被新的 Fox Corp 沿用，`bt2.py` 的 `gone()` 改成只对旧公司生效。改正后网页上的所有结果不变（`topn.py` 的前十含年中加入从 9.67 倍变为 9.74 倍）。其余条目与数据一致或有合理解释，但没有逐条查公告。
2. 策略一页面的数据缺口说明已改成如实的说法（缺口没有逐一核实，若有公司超过当年门槛，选股会不同），缺口数由页面从数据计算。
3. 退市公司的收益不含分红，Yahoo 的含分红，口径略有不一致。
4. 华纳兄弟探索 2026 年收益用的是 Yahoo 仅剩的一条价格（2026-10-05，30.95）除以 2025 年底收盘价，是否有分拆没有核实。
5. `dd.py` 的 10 个月均线原来多滞后一个月，已修正代码。2010 年底起点用 `px.pkl` 的 QQQ（现金按 0 收益）重算：7.75 倍、年化 13.8%、最大回撤 −29%（表中 8.68 倍是旧结果）。1999 年起点需要联网重跑，云端连不上 Yahoo，表中数字仍是旧结果。
5b. `dd.py` 里 SHY、IEF 在 2002 年中之前没有数据，收益按 0 处理，1999 年起点的结果因此偏低。
6. `yearly.csv` 里策略一的前十候选和 `topn.py` 不同（后者含年中加入的公司），所以前十分别是 9.72 倍和 9.67 倍。

7. 策略三：2015 年的 EA 没有日线（Yahoo 已删、云端连不上 Yahoo、Financial Datasets 余额为 0），无法判断是否触发卖出。汇总按全年涨跌计入，页面上标出并给出“开年即止损”情景。
8. `px.pkl` 的复权价绝对值和实际股价不一致（例如 CRWD 2023 年底约 255 美元，这里是 63.83），但相对涨跌正确，所以策略三只输出比例，不输出价格。
9. `names.json` 原为 GBK 编码，已转成 UTF-8。

10. 2026-11 做过一轮全面检查（本地模拟运行时 + 无界面浏览器，电脑和手机宽度）：修了手机宽度下恐慌页卡片溢出、柱状图年份标签被截断或重叠、横轴标签重叠；页面自带 `.mo [hidden]` 规则；卡片上的年份、年数改成从数据计算。

11. 2026-12：新建云端环境 ndx-backtest，网络放行 cdn.cboe.com、cdn-api.cboe.com、fred.stlouisfed.org、query1/query2.finance.yahoo.com、fc.yahoo.com。恐慌页数据改为官方来源：VIX、VXN（2009-09 起）用 Cboe 官方文件，ETF 用 Yahoo 复权价（SOXX 现在含分红；SOXX 2026-11-05 做了 1 拆 3，Yahoo 已调整）。FRED 直连返回 HTTP/2 错误，没用上。之前 GitHub 副本和 Cboe 官方逐日核对：VIX 全部一致，VXN 只有 2010-04-27 不同（现按官方 17.81）。2026-12-01 用 `refresh_px.py` 从 Yahoo 重新下载了 px.pkl（到 2026-11-30），重跑后 2011–2025 年所有结果不变，只有 2026 年至今的数字更新。px.pkl 的价格不再有之前的绝对值缩放问题。WBD 2026 仍用 manual.json 里 2026-10-05 的旧价格。

12. 2026-12：VIX/VXN 恐慌提醒（已搁置）。`monitor.py` 算最新值的 1 年、3 年分位并判断是否发邮件，状态存在网页数据库 `monitor/state`。两个定时任务（“VIX/VXN 恐慌提醒（盘中）”“（收盘后）”）已暂停：用工具创建的定时任务带不上 Gmail 连接器，发不了邮件。网页上的“当前状态”卡片和 `live_status` 数据集已删除。恢复时需要在 claude.ai 的定时任务页面给任务加上 Gmail，或接一个邮件发送服务。网络环境已放开到所有网站（用户要求）。

## 和用户沟通

- 用户用中文交流。
- 不提供个性化投资建议，页面和回复都说明这是历史回测。
