import pandas as pd, os
P=["XAU/USD","EUR/USD","GBP/USD","USD/JPY","AUD/USD","NZD/USD","USD/CAD","USD/CHF","EUR/GBP","EUR/JPY"]
out="/home/claude/ft/user_data/data/binance"
for p in P:
    d=pd.read_csv(f"research/data/mt5_m5v/{p.replace('/','')}_5m.csv.gz")
    d.index=pd.to_datetime(d.time,utc=True); d=d[["open","high","low","close","tick_volume"]].rename(columns={"tick_volume":"volume"})
    d=d[d.index>="2014-01-01"]
    for tf,rule in [("5m","5min"),("15m","15min"),("30m","30min"),("1h","1h"),("4h","4h"),("1d","1D")]:
        if tf=="1d":
            ny=(d.index.tz_convert("America/New_York")+pd.Timedelta(hours=7)).normalize().tz_localize(None).tz_localize("UTC")
            g=d.groupby(ny)
        else:
            g=d.resample(rule)
        b=g.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna()
        b.index.name="date"; b=b.reset_index(); b["volume"]=b["volume"].astype(float)
        b.to_feather(f"{out}/{p.replace('/','_')}-{tf}.feather")
    print(p,len(d))
