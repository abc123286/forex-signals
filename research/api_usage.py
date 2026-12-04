#!/usr/bin/env python3
"""Print how much of today's Twelve Data limit has been used (this check itself is free)."""
import os, requests
r = requests.get("https://api.twelvedata.com/api_usage", params={"apikey": os.getenv("TWELVEDATA_API_KEY")}, timeout=30).json()
print("USAGE", {k: r.get(k) for k in ("timestamp", "current_usage", "plan_limit", "daily_usage", "plan_daily_limit", "plan_category")})
