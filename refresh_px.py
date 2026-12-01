"""重新下载 px.pkl 里所有股票的日线复权收盘价（Yahoo 财经 chart 接口），替换 px.pkl 和 px.csv.gz。
不用 dl.py：dl.py 只按成分股名单下载，会丢掉后来手工补的改名和新增代码。这里按 px.pkl 现有的列逐个下载。
Yahoo 已经没有数据的列（退市公司）保持为空。需要网络能访问 query1.finance.yahoo.com。
用法：python refresh_px.py；之后依次运行 bt2.py、s2.py、s3.py、pk.py。"""
import json, time, requests, pandas as pd
old = pd.read_pickle('px.pkl')
s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'
new, fail = {}, []
for t in [c for c in old.columns if old[c].notna().any()]:
    for attempt in range(3):
        try:
            r = s.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{t}', timeout=40,
                      params=dict(period1=1228089600, period2=int(time.time()) + 86400, interval='1d', events='div,split', includeAdjustedClose='true'))
            if r.status_code == 200:
                j = r.json()['chart']['result'][0]
                ser = pd.Series(j['indicators']['adjclose'][0]['adjclose'], index=pd.to_datetime(j['timestamp'], unit='s').normalize(), dtype=float).dropna()
                new[t] = ser[~ser.index.duplicated(keep='last')]; break
        except Exception: pass
        time.sleep(2 + 3 * attempt)
    else: fail.append(t)
    time.sleep(0.25)
px = pd.DataFrame(new).reindex(columns=old.columns); px = px[px.index >= '2008-12-01']
px.to_pickle('px.pkl'); px.to_csv('px.csv.gz')
print(len(new), 'tickers,', px.index[0].date(), '→', px.index[-1].date(), '| failed:', fail)
