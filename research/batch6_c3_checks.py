import sys, random, statistics
sys.path[:0]=['research','.']
import batch6_test as T, save_history as SH, signals as S
from datetime import timedelta
h1s={p:SH.load(p) for p in SH.PAIRS}
cot=T.load_cot()
# weekly returns table per market (side=+1 currency long), and C3 signal per (ccy, k)
def table(th=0.10, lb=156, hold=1, lag=6):
    rows=[]  # (t0, pair, ret_if_currency_long_in_ATR, cost)
    for ccy,(p,sgn) in T.COT_PAIRS.items():
        dly=T.daily(h1s[p]); idx={c['time']:i for i,c in enumerate(dly)}; atr=T.atr20(dly); pip=S.pip_size(p)
        w=cot[ccy]
        for k in range(len(w)):
            t0=w[k]['date']+timedelta(days=lag); t1=t0+timedelta(days=7*hold)
            if t0<T.START or t0 not in idx or t1 not in idx or atr[idx[t0]-1] is None: continue
            a=atr[idx[t0]-1]; mv=(dly[idx[t1]]['open']-dly[idx[t0]]['open'])*sgn/a
            sig=0
            if k>=lb:
                past=sorted(y['nc'] for y in w[k-lb:k]); lo=past[int(th*lb)]; hi=past[int((1-th)*lb)-1]
                x=w[k]['nc']; sig=-1 if x>hi else 1 if x<lo else 0
            rows.append((t0,ccy,mv,T.SPREAD[p]*pip/a,sig,k))
    return rows
def score(rows, sigs=None):
    return sum((s*r[2]-r[3]) for r,s in zip(rows, sigs or [r[4] for r in rows]) if s)
base=table()
real=score(base)
# circular time shift: same random offset (weeks) for all markets -> keeps persistence + cross-market links
dates=sorted({r[0] for r in base}); di={d:i for i,d in enumerate(dates)}
sig_by={(r[1],di[r[0]]):r[4] for r in base}
rng=random.Random(9); n=len(dates); beats=0; N=2000; sims=[]
for _ in range(N):
    off=rng.randrange(26,n-26)
    s=[sig_by.get((r[1],(di[r[0]]+off)%n),0) for r in base]
    v=score(base,s); sims.append(v); beats+=real>v
print('C3 real',round(real,1),'| beats time-shifted signals %',round(100*beats/N,1),'sim mean/sd',round(statistics.mean(sims),1),round(statistics.pstdev(sims),1))
# same-week coin (one flip per week shared by all markets)
beats=0
for _ in range(N):
    f={d:rng.choice((1,-1)) for d in dates}
    beats+= real> score(base,[r[4]*f[r[0]] for r in base])
print('beats one-coin-per-week %',round(100*beats/N,1))
for th in (0.05,0.10,0.15,0.20):
  for lb in (104,156,260):
    print('th',th,'lb',lb, round(score(table(th,lb)),1))
print('hold 2 weeks', round(score(table(hold=2)),1), '| start Tuesday after release (lag 7)', round(score(table(lag=7)),1))
# by year
yr={}
for r in base:
    if r[4]: yr[r[0].year]=yr.get(r[0].year,0)+r[4]*r[2]-r[3]
print('by year',{k:round(v,1) for k,v in sorted(yr.items())})
