"""One-off: check the free Twelve Data plan returns hourly candles for the news-demo stocks (10 requests)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import news_demo as N
for i, s in enumerate(N.STOCKS):
    if i: time.sleep(8)
    try:
        c = N.fetch_stock(s, os.environ["TWELVEDATA_API_KEY"], 400)
        print(s, len(c), c[0]["time"], c[-1]["time"], c[-1]["close"], N.levels(c))
    except Exception as e:
        print(s, "ERROR", e)
