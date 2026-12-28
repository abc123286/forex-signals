"""Run one freqtrade strategy on one forex pair with freqtrade's own backtesting engine, offline.
Usage: python3 run_ft.py <StrategyName> <strategy_dir> <PAIR e.g. EUR/USD> <timerange 20140101-20200101> <fee> [futures]
Prints one JSON line with the per-trade profit ratios (after fee)."""
import sys, json, logging
logging.disable(logging.CRITICAL)
from unittest.mock import patch, PropertyMock
from freqtrade.configuration import Configuration
from freqtrade.enums import RunMode
from freqtrade.optimize.backtesting import Backtesting
from freqtrade.exchange import Exchange

def run_one(strat, sdir, pair, tr, fee, fut):
    base, quote = pair.split("/")
    sym = f"{pair}:{quote}" if fut else pair


    def market():
        m = {"id": sym.replace("/", "").replace(":", ""), "symbol": sym, "base": base, "quote": quote, "settle": quote if fut else None,
             "active": True, "spot": not fut, "swap": fut, "future": False, "option": False, "contract": fut, "linear": True if fut else None,
             "type": "swap" if fut else "spot", "contractSize": 1.0 if fut else None,
             "precision": {"amount": 0.00001, "price": 0.00001}, "limits": {"amount": {"min": 0.00001, "max": None},
             "cost": {"min": 0.0, "max": None}, "price": {"min": None, "max": None}, "leverage": {"min": 1, "max": 1}},
             "info": {}, "taker": fee, "maker": fee}
        return {sym: m}


    import os, tempfile
    _c = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump({"exchange": {"name": "binance", "key": "", "secret": "", "pair_whitelist": [sym]}, "stake_currency": quote, "stake_amount": 1000, "dry_run": True, "trading_mode": "futures" if fut else "spot", "margin_mode": "isolated" if fut else "", "pairlists": [{"method": "StaticPairList"}], "entry_pricing": {"price_side": "same", "use_order_book": False}, "exit_pricing": {"price_side": "same", "use_order_book": False}}, _c); _c.close()
    args = {"config": [_c.name], "strategy": strat, "strategy_path": sdir, "timerange": tr, "datadir": "/home/claude/ft/user_data/data/binance",
            "export": "none", "user_data_dir": "/home/claude/ft/user_data"}
    cfg = Configuration(args, RunMode.BACKTEST).get_config()
    cfg.update({"exchange": {"name": "binance", "key": "", "secret": "", "pair_whitelist": [sym], "pair_blacklist": [],
                             "skip_pair_validation": True},
                "stake_currency": quote, "stake_amount": 1000, "dry_run_wallet": 1e9, "max_open_trades": 1,
                "fee": fee, "trading_mode": "futures" if fut else "spot", "margin_mode": "isolated" if fut else "",
                "pairlists": [{"method": "StaticPairList"}], "dataformat_ohlcv": "feather", "candle_type_def": "futures" if fut else "spot",
                "entry_pricing": {"price_side": "same", "use_order_book": False}, "exit_pricing": {"price_side": "same", "use_order_book": False},
                "export": "none", "cache": "none", "enable_protections": False})
    cfg.pop("timeframe", None)

    mk = market()
    _orig_opt = Exchange.get_option
    with patch.object(Exchange, "_init_ccxt", lambda *a, **k: __import__("ccxt").binance()), \
         patch.object(Exchange, "reload_markets", lambda *a, **k: None), \
         patch.object(Exchange, "_load_async_markets", lambda *a, **k: None), \
         patch.object(Exchange, "validate_config", lambda *a, **k: None), \
         patch.object(Exchange, "markets", new_callable=PropertyMock, return_value=mk), \
         patch.object(Exchange, "get_fee", lambda *a, **k: fee), \
         patch.object(Exchange, "fill_leverage_tiers", lambda *a, **k: None), \
         patch.object(Exchange, "get_max_leverage", lambda *a, **k: 1.0), \
         patch.object(Exchange, "get_maintenance_ratio_and_amt", lambda *a, **k: (0.0, 0.0)), \
         patch.object(Exchange, "get_funding_fees", lambda *a, **k: 0.0), \
         patch.object(Exchange, "get_option", lambda self, name, default=None: False if name == "uses_leverage_tiers" else _orig_opt(self, name, default)):
        bt = Backtesting(cfg)
        data, timerange = bt.load_bt_data()
        bt.backtest_one_strategy(bt.strategylist[0], data, timerange)
        trades = bt.all_bt_content[strat]["results"]
    return ({"strategy": strat, "pair": pair, "tf": bt.strategy.timeframe, "n": len(trades),
                      "r": [round(float(x), 6) for x in trades["profit_ratio"]],
                      "t": [str(x) for x in trades["open_date"]], "short": [bool(x) for x in trades.get("is_short", [False] * len(trades))]})

import os, math
sys.path.insert(0, "/home/claude/repo/research"); import batch16_search as B
import pandas as pd
if __name__ == "__main__":
    strat, sdir, tr, mode = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
    for p in P:
        px = float(pd.read_feather(f"/home/claude/ft/user_data/data/binance/{p.replace('/', '_')}-1d.feather").close.median())
        fee = B.SPREAD[p] * B.pip(p) / 2 / px
        try:
            r = run_one(strat, sdir, p, tr, fee, mode == "futures")
        except Exception as e:
            r = {"strategy": strat, "pair": p, "error": repr(e)[:300]}
        print(json.dumps(r), flush=True)
