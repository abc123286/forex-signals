//+------------------------------------------------------------------+
//| SpreadExport.mq5 - research helper, Strategy Tester only.         |
//| Never trades. For the D-shape test: reads this broker's real      |
//| bid/ask history around the daily rollover (server midnight) and   |
//| in a normal hour, for the last DAYS days, and writes per-minute   |
//| spreads to Common\Files\spr_<symbol>.csv plus spr_status.csv.     |
//| Columns: day, minute (minutes from server midnight, -15..+59 and  |
//| 600..629 as a normal-hour reference), ticks, avg/max spread in    |
//| points from real ticks, and the M1 bar spread field.              |
//+------------------------------------------------------------------+
#property version "1.00"
input int DAYS = 120;
string BASE[] = {"EURUSD","GBPUSD","USDJPY","XAUUSD","AUDUSD","NZDUSD","USDCAD","USDCHF","EURGBP","EURJPY"};

string Resolve(string b)
{
   string c[] = {b, b + ".s", b + "s", b + ".", b + "m"};
   for(int i = 0; i < ArraySize(c); i++)
      if(SymbolSelect(c[i], true)) return c[i];
   return "";
}

void Window(int fh, string s, datetime day, int m0, int m1)
{
   MqlRates r[];
   int nr = CopyRates(s, PERIOD_M1, day + m0 * 60, day + m1 * 60, r);
   MqlTick t[];
   int nt = CopyTicksRange(s, t, COPY_TICKS_INFO, (ulong)(day + m0 * 60) * 1000, (ulong)(day + m1 * 60) * 1000);
   double pt = SymbolInfoDouble(s, SYMBOL_POINT);
   for(int m = m0; m < m1; m++)
   {
      datetime a = day + m * 60, b = a + 60;
      long n = 0; double sum = 0, mx = 0;
      for(int i = 0; i < nt; i++)
      {
         datetime tt = (datetime)(t[i].time_msc / 1000);
         if(tt < a || tt >= b || t[i].ask <= 0 || t[i].bid <= 0) continue;
         double sp = (t[i].ask - t[i].bid) / pt; n++; sum += sp; if(sp > mx) mx = sp;
      }
      int barsp = -1;
      for(int i = 0; i < nr; i++) if(r[i].time == a) { barsp = r[i].spread; break; }
      if(n == 0 && barsp < 0) continue;
      FileWrite(fh, TimeToString(day, TIME_DATE), m, n, n ? DoubleToString(sum / n, 1) : "", n ? DoubleToString(mx, 1) : "", barsp);
   }
}

int OnInit()
{
   if(!(bool)MQLInfoInteger(MQL_TESTER)) { Print("SpreadExport runs in the Strategy Tester only."); return(INIT_FAILED); }
   int st = FileOpen("spr_status.csv", FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   FileWrite(st, "base", "symbol", "rows", "point", "server_now");
   datetime now = TimeCurrent();
   datetime today = now - (now % 86400);
   for(int k = 0; k < ArraySize(BASE); k++)
   {
      string s = Resolve(BASE[k]); long rows = 0;
      if(s != "")
      {
         int fh = FileOpen("spr_" + BASE[k] + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
         FileWrite(fh, "day", "minute", "ticks", "avg_spread_pts", "max_spread_pts", "m1_spread_pts");
         for(int d = DAYS; d >= 1; d--)
         {
            datetime day = today - d * 86400;
            MqlDateTime dt; TimeToStruct(day, dt);
            if(dt.day_of_week == 0 || dt.day_of_week == 6) continue;   // weekend server days
            Window(fh, s, day, -15, 60);
            Window(fh, s, day, 600, 630);
            rows++;
         }
         FileClose(fh);
      }
      FileWrite(st, BASE[k], s, rows, s != "" ? DoubleToString(SymbolInfoDouble(s, SYMBOL_POINT), 6) : "", TimeToString(now));
   }
   FileClose(st);
   Print("SpreadExport done");
   return(INIT_SUCCEEDED);
}

void OnTick() {}
