//+------------------------------------------------------------------+
//| AlgovibesNQ.mq5 - intraday Nasdaq 100 momentum (5-minute bars)   |
//| Rules as published by Algovibes (YouTube, 6 Dec 2026), rebuilt   |
//| and tested independently (Stock Picks project, Test 17).         |
//|                                                                  |
//| LONG when ALL are true at a 5-min candle close, 09:40-15:00 NY:  |
//|  - close above a RISING 16-candle average                        |
//|  - close above the highest high of the previous 8 candles        |
//|  - efficiency ratio (20 candles) above 0.40                      |
//|  - close above the noise band (average move from the 09:30 open  |
//|    at that time of day over the last 14 sessions)                |
//| SHORT: mirror image.                                             |
//| Stop 2 x ATR(14); trailing stop 3.5 x ATR(14); flat at 15:55 NY. |
//| Size: RiskPct of equity lost if the initial stop is hit.         |
//| Main case (9 Dec 2026 combined deck, with gotobi at 1.75%):      |
//|  - risk 0.5% per trade, position capped at 20x the account       |
//|  - skip the trade when the round-trip cost (2 x CostPerFillPts)  |
//|    is more than MaxCostShare (10%) of the stop distance          |
//|                                                                  |
//| Runs on any chart; always uses 5-minute data of `Sym`.           |
//| Use a separate magic number from GammaStrategies.                |
//| Not investment advice. Start with TradeEnabled=false or a demo.  |
//+------------------------------------------------------------------+
#property copyright "Nuno - Algovibes NQ rebuild"
#property version   "1.22"

#include <Trade\Trade.mqh>

input group "Market"
input string Sym          = "NDX";    // Nasdaq 100 symbol at your broker
input group "Rules (as published)"
input int    SmaN         = 16;
input int    BreakN       = 8;
input int    ErN          = 20;
input double ErMin        = 0.40;
input int    AtrN         = 14;
input int    NoiseN       = 14;       // sessions for the noise band
input double StopAtr      = 2.0;
input double TrailAtr     = 3.5;
input bool   UseTrailing  = true;     // false = initial stop + 15:55 exit only
input bool   AllowShorts  = true;     // shorts added little before 2020 in our test
input group "Size and safety"
input double RiskPct      = 0.5;      // % of equity lost if the initial stop is hit (main case 0.5%)
input double MaxLeverage  = 20.0;     // cap: position value <= this x equity (main case 20x, the EU retail limit)
input double CostPerFillPts = 0.79;   // your cost per buy or sell, index points (backtest: 0.79)
input double MaxCostShare = 0.10;     // skip if 2 x CostPerFillPts > this share of the stop distance (0 = off)
input int    MaxSpreadPts = 0;        // 0 = off; skip entries if spread (in points of price) is wider
input bool   TradeEnabled = false;    // false = signals only
input bool   PhoneAlerts  = true;
input ulong  Magic        = 270001;

CTrade   trade;
datetime g_lastBar = 0;
datetime g_lastWarn = 0;      // last "cannot close" warning (so it is not repeated every 5 s)
datetime g_lastFlatMsg = 0;   // last "flat at 15:55" message

bool CanTrade()
{
   return TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED) && AccountInfoInteger(ACCOUNT_TRADE_EXPERT);
}

// Close at 15:55 NY. If Algo Trading is off, say so once every 10 minutes (phone too) instead of retrying in silence.
void CloseAtEnd(ulong tk, int dir)
{
   if(!TradeEnabled) { if(TimeCurrent() - g_lastFlatMsg >= 300) { g_lastFlatMsg = TimeCurrent(); Notify(StringFormat("AlgovibesNQ: flat at 15:55 NY (%s) - signals only", dir > 0 ? "long" : "short")); } return; }
   if(!CanTrade())
   {
      if(TimeCurrent() - g_lastWarn >= 600)
      {
         g_lastWarn = TimeCurrent();
         Notify(StringFormat("AlgovibesNQ: CANNOT CLOSE the %s position - Algo Trading is OFF in MetaTrader. Turn it on or close the position by hand. The broker stop-loss is still in place.", dir > 0 ? "long" : "short"));
      }
      return;
   }
   trade.SetExpertMagicNumber(Magic);
   if(trade.PositionClose(tk) || trade.ResultRetcode() == TRADE_RETCODE_POSITION_CLOSED)
      Notify(StringFormat("AlgovibesNQ: flat at 15:55 NY (%s closed)", dir > 0 ? "long" : "short"));
   else if(TimeCurrent() - g_lastWarn >= 60)
   {
      g_lastWarn = TimeCurrent();
      Notify(StringFormat("AlgovibesNQ: close at 15:55 failed, retcode %u %s - retrying", trade.ResultRetcode(), trade.ResultRetcodeDescription()));
   }
}

//--- New York time ---------------------------------------------------
datetime NthSunday(int y, int m, int n)
{
   MqlDateTime t; ZeroMemory(t); t.year = y; t.mon = m; t.day = 1;
   datetime d = StructToTime(t); TimeToStruct(d, t);
   t.day = 1 + (7 - t.day_of_week) % 7 + 7 * (n - 1); t.hour = 0; t.min = 0; t.sec = 0;
   return StructToTime(t);
}
bool IsUsDst(datetime gmt)
{
   MqlDateTime t; TimeToStruct(gmt, t);
   return gmt >= NthSunday(t.year, 3, 2) + 7 * 3600 && gmt < NthSunday(t.year, 11, 1) + 6 * 3600;
}
datetime GmtToNy(datetime g)     { return g + (IsUsDst(g) ? -4 : -5) * 3600; }
// server - GMT offset, rounded to the nearest 15 minutes: the raw estimate can be a few seconds off,
// which would turn the 09:30 candle into 09:29:59 and stop the robot from recognising any session
long     SrvOffset()             { long raw = (long)(TimeTradeServer() - TimeGMT()); return (long)MathRound(raw / 900.0) * 900; }
datetime SrvToNy(datetime s)     { return GmtToNy((datetime)(s - SrvOffset())); }
int      NyMin(datetime ny)      { MqlDateTime t; TimeToStruct(ny, t); return t.hour * 60 + t.min; }
int      NyDay(datetime ny)      { MqlDateTime t; TimeToStruct(ny, t); return t.year * 10000 + t.mon * 100 + t.day; }

void Notify(string s) { Print(s); if(PhoneAlerts) SendNotification(s); }

//--- position helpers ------------------------------------------------
bool GetPos(ulong &ticket, long &type, double &sl, datetime &openTime)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if((ulong)PositionGetInteger(POSITION_MAGIC) != Magic || PositionGetString(POSITION_SYMBOL) != Sym) continue;
      ticket = tk; type = PositionGetInteger(POSITION_TYPE); sl = PositionGetDouble(POSITION_SL);
      openTime = (datetime)PositionGetInteger(POSITION_TIME);
      return true;
   }
   return false;
}

double NormLots(double lots)
{
   double step = SymbolInfoDouble(Sym, SYMBOL_VOLUME_STEP), mn = SymbolInfoDouble(Sym, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(Sym, SYMBOL_VOLUME_MAX);
   if(step <= 0) step = 0.01;
   lots = MathFloor(lots / step + 1e-9) * step;
   if(lots < mn) return 0;
   return MathMin(mx, lots);
}

//--- trailing stop: the broker refuses a stop at or past the current price ("invalid stops", 10016) or closer than its
//    minimum distance. If the price is already through the new stop, close now (the backtest exits at the next open);
//    if it is only too close, put the stop as close as the broker allows.
void MoveTrail(ulong tk, int dir, double sl, double nsl, int dg)
{
   double bid = SymbolInfoDouble(Sym, SYMBOL_BID), ask = SymbolInfoDouble(Sym, SYMBOL_ASK), pt = SymbolInfoDouble(Sym, SYMBOL_POINT);
   double minDist = (double)MathMax(SymbolInfoInteger(Sym, SYMBOL_TRADE_STOPS_LEVEL), SymbolInfoInteger(Sym, SYMBOL_TRADE_FREEZE_LEVEL)) * pt;
   double px = dir > 0 ? bid : ask;                       // the side the stop is checked against
   trade.SetExpertMagicNumber(Magic);
   if((dir > 0 && px <= nsl) || (dir < 0 && px >= nsl))
   {
      if(trade.PositionClose(tk) || trade.ResultRetcode() == TRADE_RETCODE_POSITION_CLOSED)
         Notify(StringFormat("AlgovibesNQ: trailing stop %.2f already passed (price %.2f) - position closed", nsl, px));
      else
         Print(StringFormat("AlgovibesNQ: trailing stop passed but close failed, retcode %u %s", trade.ResultRetcode(), trade.ResultRetcodeDescription()));
      return;
   }
   if(minDist > 0 && MathAbs(px - nsl) < minDist + pt)
   {
      double lim = NormalizeDouble(px - dir * (minDist + pt), dg);
      if((dir > 0 && lim <= sl + pt) || (dir < 0 && lim >= sl - pt)) return;   // no improvement possible yet
      nsl = lim;
   }
   if(!trade.PositionModify(tk, nsl, 0))
      Print(StringFormat("AlgovibesNQ: trailing stop -> %.2f refused, retcode %u %s (price %.2f, broker minimum distance %.2f)",
            nsl, trade.ResultRetcode(), trade.ResultRetcodeDescription(), px, minDist));
}

//--- main evaluation on each new 5-minute bar --------------------------
void Evaluate()
{
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(Sym, PERIOD_M5, 0, 8000, r);
   if(n < 2000) { Print("Not enough 5-minute history for ", Sym, " (", n, " bars). Open a 5-minute chart of it once to load history."); return; }
   int c = n - 2;                                    // last CLOSED bar

   // ATR (Wilder) and helpers over all loaded bars
   double atr[]; ArrayResize(atr, n);
   atr[0] = r[0].high - r[0].low;
   for(int i = 1; i < n; i++)
   {
      double tr = MathMax(r[i].high - r[i].low, MathMax(MathAbs(r[i].high - r[i - 1].close), MathAbs(r[i].low - r[i - 1].close)));
      atr[i] = atr[i - 1] + (tr - atr[i - 1]) / AtrN;
   }
   double sma = 0, smaPrev = 0;
   for(int k = 0; k < SmaN; k++) { sma += r[c - k].close; smaPrev += r[c - 1 - k].close; }
   sma /= SmaN; smaPrev /= SmaN;
   double hh = -DBL_MAX, ll = DBL_MAX;
   for(int k = 1; k <= BreakN; k++) { hh = MathMax(hh, r[c - k].high); ll = MathMin(ll, r[c - k].low); }
   double path = 0;
   for(int k = c - ErN + 1; k <= c; k++) path += MathAbs(r[k].close - r[k - 1].close);
   double er = path > 0 ? MathAbs(r[c].close - r[c - ErN].close) / path : 0;

   // sessions (New York): 09:30 open, 15:55 bar close, |close/open-1| per 5-min slot
   int    dayKey[]; double dOpen[], dClose[], mv[]; bool has[];
   int    nd = 0, slots = 78;                        // 09:30 .. 15:55
   int    cur = -1;
   for(int i = 0; i <= c; i++)
   {
      datetime ny = SrvToNy(r[i].time);
      int m = NyMin(ny);
      if(m < 570 || m > 955) continue;
      int key = NyDay(ny);
      if(cur < 0 || dayKey[cur] != key)
      {
         if(m != 570) continue;                      // a session needs its 09:30 bar
         nd++; ArrayResize(dayKey, nd); ArrayResize(dOpen, nd); ArrayResize(dClose, nd);
         ArrayResize(mv, nd * slots); ArrayResize(has, nd * slots);
         cur = nd - 1; dayKey[cur] = key; dOpen[cur] = r[i].open; dClose[cur] = 0;
         for(int s = 0; s < slots; s++) has[cur * slots + s] = false;
      }
      int s = (m - 570) / 5;
      mv[cur * slots + s] = MathAbs(r[i].close / dOpen[cur] - 1);
      has[cur * slots + s] = true;
      if(m == 955) dClose[cur] = r[i].close;
   }

   datetime nyC = SrvToNy(r[c].time);
   int mC = NyMin(nyC), keyC = NyDay(nyC);
   datetime nyNow = SrvToNy(r[n - 1].time);         // start of the bar now forming
   int mNow = NyMin(nyNow), keyNow = NyDay(nyNow);

   //--- manage an open position
   ulong tk; long type; double sl; datetime ot;
   if(GetPos(tk, type, sl, ot))
   {
      int dir = (type == POSITION_TYPE_BUY) ? 1 : -1;
      if(mNow >= 955 || keyNow != NyDay(SrvToNy(ot)))
      {
         CloseAtEnd(tk, dir);
         return;
      }
      if(UseTrailing)
      {
         double ext = dir > 0 ? -DBL_MAX : DBL_MAX;
         for(int i = c; i >= 0 && r[i].time + PeriodSeconds(PERIOD_M5) > ot; i--)
            ext = dir > 0 ? MathMax(ext, r[i].high) : MathMin(ext, r[i].low);
         int dg = (int)SymbolInfoInteger(Sym, SYMBOL_DIGITS);
         double nsl = NormalizeDouble(ext - dir * TrailAtr * atr[c], dg);
         if((dir > 0 && nsl > sl + _Point) || (dir < 0 && (sl == 0 || nsl < sl - _Point)))
         {
            if(TradeEnabled && !CanTrade()) { if(TimeCurrent() - g_lastWarn >= 600) { g_lastWarn = TimeCurrent(); Notify("AlgovibesNQ: trailing stop NOT moved - Algo Trading is OFF in MetaTrader"); } }
            else if(TradeEnabled) MoveTrail(tk, dir, sl, nsl, dg);
            else Print(StringFormat("AlgovibesNQ: trailing stop -> %.2f", nsl));
         }
      }
      return;
   }

   //--- entry on the closed bar (candle close 09:40-15:00 -> bar start 09:35-14:55)
   if(mC < 575 || mC > 895 || keyNow != keyC)
   {
      Comment(StringFormat("AlgovibesNQ (%s): outside the entry window (09:40-15:00 NY). Now %02d:%02d NY. Sessions found: %d",
              TradeEnabled ? "LIVE" : "signals only", mNow / 60, mNow % 60, nd));
      return;
   }
   if(nd < NoiseN + 1 || dayKey[nd - 1] != keyC)
   {
      Comment(StringFormat("AlgovibesNQ: waiting - found %d sessions with a 09:30 NY candle (needs %d). If this stays low, open an M5 %s chart to load more history.", nd, NoiseN + 1, Sym));
      return;
   }
   int today = nd - 1, s = (mC - 570) / 5;
   double sum = 0; int cnt = 0;
   for(int d = today - 1; d >= 0 && cnt < NoiseN; d--)
      if(has[d * slots + s]) { sum += mv[d * slots + s]; cnt++; }
   if(cnt < NoiseN || dClose[today - 1] <= 0) return;
   double sigma = sum / cnt;
   double prevClose = dClose[today - 1], dayOpen = dOpen[today];
   double ub = MathMax(dayOpen, prevClose) * (1 + sigma), lb = MathMin(dayOpen, prevClose) * (1 - sigma);
   double cl = r[c].close;

   Comment(StringFormat("AlgovibesNQ (%s) - candle %02d:%02d NY\n"
           "LONG:  trend %s | breakout %s | ER %.2f %s | above band %s\n"
           "SHORT: trend %s | breakout %s | ER %.2f %s | below band %s\n"
           "close %.1f  band %.1f / %.1f  (noise %.2f%%)  ATR %.1f  sessions %d",
           TradeEnabled ? "LIVE" : "signals only", mC / 60, mC % 60,
           (cl > sma && sma > smaPrev) ? "yes" : "no", cl > hh ? "yes" : "no", er, er > ErMin ? "yes" : "no", cl > ub ? "yes" : "no",
           (cl < sma && sma < smaPrev) ? "yes" : "no", cl < ll ? "yes" : "no", er, er > ErMin ? "yes" : "no", cl < lb ? "yes" : "no",
           cl, lb, ub, sigma * 100, atr[c], nd));
   int dir = 0;
   if(cl > sma && sma > smaPrev && cl > hh && er > ErMin && cl > ub) dir = 1;
   else if(AllowShorts && cl < sma && sma < smaPrev && cl < ll && er > ErMin && cl < lb) dir = -1;
   if(dir == 0) return;

   double ask = SymbolInfoDouble(Sym, SYMBOL_ASK), bid = SymbolInfoDouble(Sym, SYMBOL_BID);
   if(MaxSpreadPts > 0 && ask - bid > MaxSpreadPts) { Print("AlgovibesNQ: spread too wide, signal skipped"); return; }
   double px = dir > 0 ? ask : bid;
   double risk = StopAtr * atr[c];
   if(MaxCostShare > 0 && risk > 0 && 2.0 * CostPerFillPts > MaxCostShare * risk)
   {
      Print(StringFormat("AlgovibesNQ: %s signal skipped - cost %.2f pts is %.0f%% of the %.1f-pt stop (limit %.0f%%)",
            dir > 0 ? "BUY" : "SELL", 2.0 * CostPerFillPts, 100.0 * 2.0 * CostPerFillPts / risk, risk, 100.0 * MaxCostShare));
      return;
   }
   int dg = (int)SymbolInfoInteger(Sym, SYMBOL_DIGITS);
   double stop = NormalizeDouble(px - dir * risk, dg);
   double tv = SymbolInfoDouble(Sym, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(Sym, SYMBOL_TRADE_TICK_SIZE);
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(tv <= 0 || ts <= 0 || risk <= 0) return;
   double perPoint = tv / ts;                        // account money per 1.0 price move per lot
   double lots = (eq * RiskPct / 100.0) / (risk * perPoint);
   double capLots = MaxLeverage * eq / (px * perPoint);
   lots = NormLots(MathMin(lots, capLots));
   string msg = StringFormat("AlgovibesNQ: %s %.2f %s at %.2f, stop %.2f (risk %.1f pts, ATR %.1f, ER %.2f, band %.2f/%.2f)",
                             dir > 0 ? "BUY" : "SELL", lots, Sym, px, stop, risk, atr[c], er, ub, lb);
   if(lots <= 0) { Print(msg, " - size below the broker minimum, skipped"); return; }
   if(!TradeEnabled) { Notify(msg + " (signal only)"); return; }
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED)) { Print(msg, " - algo trading is switched off"); return; }
   trade.SetExpertMagicNumber(Magic);
   bool ok = dir > 0 ? trade.Buy(lots, Sym, 0, stop, 0, "AlgovibesNQ") : trade.Sell(lots, Sym, 0, stop, 0, "AlgovibesNQ");
   if(ok) Notify(msg); else Print(msg, " - order failed: ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
}

int OnInit()
{
   if(!SymbolSelect(Sym, true)) { Print("Symbol not found: ", Sym); return INIT_PARAMETERS_INCORRECT; }
   trade.SetDeviationInPoints(100);
   EventSetTimer(5);
   PrintFormat("AlgovibesNQ started on %s. Trading %s. Risk %.2f%% per trade, max leverage %.1fx, cost filter %.0f%% of stop (%.2f pts per fill), trailing %s, shorts %s.",
               Sym, TradeEnabled ? "ON" : "OFF (signals only)", RiskPct, MaxLeverage, 100.0 * MaxCostShare, CostPerFillPts,
               UseTrailing ? "on" : "off", AllowShorts ? "on" : "off");
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { EventKillTimer(); Comment(""); }

void OnTimer()
{
   datetime t[];
   if(CopyTime(Sym, PERIOD_M5, 0, 1, t) != 1) return;
   // run once per new 5-minute bar; also re-check the 15:55 exit every 5 s
   if(t[0] != g_lastBar) { g_lastBar = t[0]; Evaluate(); return; }
   ulong tk; long type; double sl; datetime ot;
   if(GetPos(tk, type, sl, ot) && NyMin(SrvToNy(TimeTradeServer())) >= 955)
      CloseAtEnd(tk, type == POSITION_TYPE_BUY ? 1 : -1);
}
//+------------------------------------------------------------------+
