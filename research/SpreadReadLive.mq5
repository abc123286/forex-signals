//+------------------------------------------------------------------+
//| SpreadReadLive.mq5 - research helper SCRIPT. READ-ONLY: contains  |
//| no trading functions at all. Reads this broker's real tick        |
//| history (bid/ask) around the daily rollover (server midnight =    |
//| 6am MYT) and in a normal hour, for the last DAYS days, and writes |
//| per-minute spreads to Common\Files\sprL_<symbol>.csv.             |
//+------------------------------------------------------------------+
#property script_show_inputs
#property version "1.00"
input int DAYS = 60;
string BASE[] = {"EURUSD","GBPUSD","USDJPY","XAUUSD","AUDUSD","NZDUSD","USDCAD","USDCHF","EURGBP","EURJPY"};

string Resolve(string b)
{
   string c[] = {b + ".s", b, b + "s", b + "m"};
   for(int i = 0; i < ArraySize(c); i++)
      if(SymbolSelect(c[i], true)) return c[i];
   return "";
}

void Window(int fh, string s, datetime day, int m0, int m1, double pt)
{
   MqlTick t[];
   int nt = -1;
   for(int k = 0; k < 5 && nt < 0; k++)
   {
      nt = CopyTicksRange(s, t, COPY_TICKS_INFO, (ulong)(day + m0 * 60) * 1000, (ulong)(day + m1 * 60) * 1000);
      if(nt < 0) Sleep(500);
   }
   for(int m = m0; m < m1; m++)
   {
      datetime a = day + m * 60, b = a + 60;
      long n = 0; double sum = 0, mx = 0, mn = 1e18;
      for(int i = 0; i < nt; i++)
      {
         datetime tt = (datetime)(t[i].time_msc / 1000);
         if(tt < a || tt >= b || t[i].ask <= 0 || t[i].bid <= 0) continue;
         double sp = (t[i].ask - t[i].bid) / pt; n++; sum += sp;
         if(sp > mx) mx = sp; if(sp < mn) mn = sp;
      }
      if(n == 0) continue;
      FileWrite(fh, TimeToString(day, TIME_DATE), m, n, DoubleToString(sum / n, 1), DoubleToString(mn, 1), DoubleToString(mx, 1));
   }
}

void OnStart()
{
   int st = FileOpen("sprL_status.csv", FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   FileWrite(st, "base", "symbol", "days", "point", "server_now");
   datetime now = TimeTradeServer();
   datetime today = now - (now % 86400);
   for(int k = 0; k < ArraySize(BASE); k++)
   {
      string s = Resolve(BASE[k]); long days = 0;
      double pt = 0;
      if(s != "")
      {
         pt = SymbolInfoDouble(s, SYMBOL_POINT);
         int fh = FileOpen("sprL_" + BASE[k] + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
         FileWrite(fh, "day", "minute", "ticks", "avg_spread_pts", "min_spread_pts", "max_spread_pts");
         for(int d = DAYS; d >= 1; d--)
         {
            datetime day = today - d * 86400;
            MqlDateTime dt; TimeToStruct(day, dt);
            if(dt.day_of_week == 0 || dt.day_of_week == 6) continue;
            Window(fh, s, day, -15, 60, pt);
            Window(fh, s, day, 600, 630, pt);
            days++;
         }
         FileClose(fh);
      }
      FileWrite(st, BASE[k], s, days, DoubleToString(pt, 6), TimeToString(now));
      Print("SpreadReadLive ", BASE[k], " -> ", s, " done");
   }
   FileClose(st);
   Print("SpreadReadLive finished");
}
