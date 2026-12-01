"""VIX / VXN 恐慌提醒：取最新数值，算过去 1 年、3 年的百分位，判断要不要发邮件。

用法：python monitor.py --mode intraday|close --state 上次状态.json --out 输出目录
  intraday：VIX 用 Yahoo 的盘中价（约 15 分钟延迟）；VXN 盘中拿不到，用 Cboe 最新的官方收盘价
  close：VIX、VXN 都用 Cboe 官方收盘价
输出（写到 --out 目录）：
  status.json  网页“当前状态”卡片的数据（每个指数一行）
  state.json   新状态，下次运行时作为 --state 传回来
  emails.json  要发的邮件 [{subject, body}]，空列表表示不用发
规则：
  - 百分位 = 过去 252（1 年）/ 756（3 年）个交易日的收盘价里，比当前值低的天数占比，和网页的算法一致
  - 某个指数在 1 年或 3 年任一口径下达到 90 分位，就算“恐慌”
  - 只在状态变化时发邮件：从不恐慌变成恐慌发一封“进入”，从恐慌回到 90 分位以下发一封“解除”
  - 盘中的 VIX 只能触发“进入”，“解除”只按收盘价判断，避免盘中在门槛附近反复横跳
  - 交易日历用 SPY 的交易日（Cboe 的 VIX 文件在部分休市日也有一行，要去掉）
"""
import argparse, datetime as dt, io, json, os, time
from zoneinfo import ZoneInfo
import pandas as pd, requests

THR, W1, W3 = 90.0, 252, 756
UA = {'User-Agent': 'Mozilla/5.0'}
DASH = 'https://claude.ai/artifact/BvKyUkky5ta7uXPPCHGNyx#p-panic'


def get(url, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=40, **kw)
            if r.ok: return r
        except requests.RequestException: pass
        time.sleep(3 + 5 * i)
    raise RuntimeError('下载失败：' + url)


def cboe(sym):
    t = get(f'https://cdn.cboe.com/api/global/us_indices/daily_prices/{sym}_History.csv').text
    df = pd.read_csv(io.StringIO(t))
    return pd.Series(df.CLOSE.values, index=pd.to_datetime(df.DATE, format='%m/%d/%Y')).astype(float)


def yahoo(sym, rng='5y'):
    j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}', params=dict(range=rng, interval='1d')).json()['chart']['result'][0]
    return j


def pctile(hist, x, n):
    w = hist.iloc[-n:]
    return float((w < x).mean() * 100), float(w.sort_values().iloc[int(len(w) * 0.9)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['intraday', 'close'], required=True)
    ap.add_argument('--state', default='')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    prev = json.load(open(a.state)) if a.state and os.path.exists(a.state) else {}
    now = dt.datetime.now(dt.timezone.utc)

    spy = yahoo('SPY')
    mkt = set(pd.to_datetime(spy['timestamp'], unit='s').normalize())
    closes = {k: s[s.index.isin(mkt)] for k, s in (('VIX', cboe('VIX')), ('VXN', cboe('VXN')))}

    # 当前值：默认是最新官方收盘；盘中模式下 VIX 用 Yahoo 盘中价（只在它比最新收盘新的时候）
    cur = {k: dict(value=float(s.iloc[-1]), at=s.index[-1].strftime('%Y-%m-%d'), kind='收盘', live=False) for k, s in closes.items()}
    if a.mode == 'intraday':
        m = yahoo('^VIX', '1d')['meta']
        t = dt.datetime.fromtimestamp(m['regularMarketTime'], dt.timezone.utc)
        if t.date() > closes['VIX'].index[-1].date() and m.get('regularMarketPrice'):
            et = t.astimezone(ZoneInfo('America/New_York'))
            cur['VIX'] = dict(value=float(m['regularMarketPrice']), at=et.strftime('%Y-%m-%d %H:%M 美东'), kind='盘中，约 15 分钟延迟', live=True)

    rows, state, emails = [], dict(prev), []
    for k in ('VIX', 'VXN'):
        c, s = cur[k], closes[k]
        # 盘中值和过去 N 个收盘比；收盘值和它之前的 N 个收盘比（不含当天本身）
        hist = s if c['live'] else s.iloc[:-1]
        p1, cut1 = pctile(hist, c['value'], W1)
        p3, cut3 = pctile(hist, c['value'], W3)
        panic = p1 >= THR or p3 >= THR
        rows.append(dict(name=k, value=round(c['value'], 2), at=c['at'], kind=c['kind'], p1=round(p1, 1), p3=round(p3, 1),
                         cut1=round(cut1, 2), cut3=round(cut3, 2), panic=panic, checked=now.strftime('%Y-%m-%d %H:%M UTC')))
        was = prev.get(k, {}).get('panic', False)
        if c['live'] and not panic:
            continue  # 盘中不判断“解除”，状态保持不变
        if c['live'] and panic and was:
            continue  # 盘中仍在恐慌：不重复发
        if not c['live'] and prev.get(k, {}).get('close_at') == c['at'] and not (panic and not was):
            continue  # 这个收盘已经判断过了
        state[k] = dict(panic=panic, close_at=c['at'] if not c['live'] else prev.get(k, {}).get('close_at'), since=c['at'] if panic and not was else prev.get(k, {}).get('since'))
        if panic != was:
            which = '、'.join(n for n, p in (('1 年', p1), ('3 年', p3)) if p >= THR) or '—'
            if panic:
                subj = f'【恐慌提醒】{k} {c["value"]:.2f}，进入恐慌区间'
                lead = f'{k} 达到了恐慌门槛（过去 {which}的 90 分位以上）。'
            else:
                subj = f'【恐慌解除】{k} {c["value"]:.2f}，回到 90 分位以下'
                lead = f'{k} 收盘回到了过去 1 年和 3 年的 90 分位以下，恐慌解除。'
            body = (f'{lead}\n\n'
                    f'{k}：{c["value"]:.2f}（{c["kind"]}，{c["at"]}）\n'
                    f'过去 1 年百分位：{p1:.1f}（90 分位线 {cut1:.2f}）\n'
                    f'过去 3 年百分位：{p3:.1f}（90 分位线 {cut3:.2f}）\n\n'
                    + ''.join(f'{r["name"]}：{r["value"]:.2f}（{r["kind"]}，{r["at"]}），1 年 {r["p1"]:.1f} 分位，3 年 {r["p3"]:.1f} 分位\n' for r in rows if r['name'] != k)
                    + f'\n网页：{DASH}\n'
                    '数据：收盘价来自 Cboe 官方历史文件，盘中 VIX 来自 Yahoo 财经（约 15 分钟延迟）。\n'
                    '这是按历史数据设定的提醒，不是投资建议。')
            emails.append(dict(subject=subj, body=body))
    # 第二个指数的行可能在发邮件之后才算出来：补全邮件里“另一个指数”的信息
    for e in emails:
        for r in rows:
            line = f'{r["name"]}：{r["value"]:.2f}（{r["kind"]}，{r["at"]}），1 年 {r["p1"]:.1f} 分位，3 年 {r["p3"]:.1f} 分位\n'
            if r['name'] not in e['subject'] and line not in e['body']:
                e['body'] = e['body'].replace('\n网页：', line + '\n网页：', 1)
    state['checked'] = now.strftime('%Y-%m-%d %H:%M UTC')
    json.dump(rows, open(os.path.join(a.out, 'status.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(state, open(os.path.join(a.out, 'state.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(emails, open(os.path.join(a.out, 'emails.json'), 'w'), ensure_ascii=False, indent=1)
    for r in rows: print(r)
    print('emails:', [e['subject'] for e in emails])


if __name__ == '__main__':
    main()
