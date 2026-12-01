"""“恐慌时买入”标签页的数据：panic_daily.json，每个交易日一行。
来源（2026-12 起改为官方来源直接下载，原始文件在 data_src/）：
- VIX：Cboe 官方 VIX_History.csv（cdn.cboe.com），1990 年起，存为 vix.csv 和 data_src/vix_cboe.csv
- VXN：2009-09-14 起为 Cboe 官方 VXN_History.csv（data_src/vxn_cboe.csv）；之前 Cboe 没有，用 FRED VXNCLS
       （GitHub NemesiP/volatility-forecasting 转存），合并存为 vxn.csv（source 列标明出处）
- QQQ、SPY、SOXX：Yahoo 财经日线，含分红和拆股的复权收盘价（data_src/yahoo_*.csv 的 adjclose 列）
vix_p / vxn_p：当天收盘在过去 3 年（756 个交易日，含当天）里的百分位（比它低的天数占比），只用过去的数据；
vix_p1 / vxn_p1：同样算法，过去 1 年（252 个交易日）。"""
import json, numpy as np, pandas as pd
vix = pd.read_csv('vix.csv', index_col=0, parse_dates=True)['CLOSE']
vxn = pd.read_csv('vxn.csv', index_col=0, parse_dates=True)['close']
yh = lambda t: pd.read_csv(f'data_src/yahoo_{t}.csv', index_col=0, parse_dates=True)['adjclose']
qqq, spy, soxx = yh('qqq'), yh('spy'), yh('soxx')
# 交易日历：QQQ 或 SPY 有收盘价的日子。各来源在休市日残留的行（如 VIX 的假日行）一律去掉，再算百分位
mkt = qqq.index.union(spy.index)
mkt = mkt[mkt.weekday < 5]
vix, vxn, soxx = vix[vix.index.isin(mkt)], vxn[vxn.index.isin(mkt)], soxx[soxx.index.isin(mkt)]
pct = lambda s, w=756: s.rolling(w).apply(lambda a: (a[:-1] < a[-1]).mean() * 100, raw=True)
vix_p, vxn_p = pct(vix), pct(vxn)
vix_p1, vxn_p1 = pct(vix, 252), pct(vxn, 252)
cal = mkt[mkt >= '1999-03-10']
df = pd.DataFrame({'vix': vix, 'vxn': vxn, 'qqq': qqq, 'spy': spy, 'soxx': soxx, 'vix_p': vix_p, 'vxn_p': vxn_p, 'vix_p1': vix_p1, 'vxn_p1': vxn_p1}).reindex(cal)
# 只在有交易的日子保留价格（不同来源的假日不一致时不前向填充，避免假的零收益）
rows = []
for d, r in df.iterrows():
    o = {'d': str(d.date())}
    for k in ('vix', 'vxn'): o[k] = None if np.isnan(r[k]) else round(float(r[k]), 2)
    for k in ('qqq', 'spy', 'soxx'): o[k] = None if np.isnan(r[k]) else float(f'{r[k]:.6g}')
    for k in ('vix_p', 'vxn_p', 'vix_p1', 'vxn_p1'): o[k] = None if np.isnan(r[k]) else round(float(r[k]), 1)
    rows.append(o)
json.dump(rows, open('panic_daily.json', 'w'), separators=(',', ':'))
if __name__ == '__main__':
    import os
    print(len(rows), 'rows', rows[0]['d'], '→', rows[-1]['d'], os.path.getsize('panic_daily.json') // 1024, 'KB')
    for k in ('vix', 'vxn', 'qqq', 'spy', 'soxx', 'vix_p', 'vxn_p', 'vix_p1', 'vxn_p1'):
        s = df[k].dropna(); print(f'{k:6s} {s.index[0].date()} → {s.index[-1].date()} n={len(s)}')
    # 抽查：2020-03-16 前后
    print(df.loc['2020-03-13':'2020-03-17'])
