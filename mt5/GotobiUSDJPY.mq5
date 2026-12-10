//+------------------------------------------------------------------+
//| GotobiUSDJPY.mq5                                                 |
//| Test 18 (gex-tracker): sell USDJPY at the Tokyo fix on gotobi    |
//| days, 12-pip stop, close at 10:30 Tokyo.                         |
//|                                                                  |
//| Rules (unchanged from the backtest):                             |
//|  - Gotobi day: calendar day 5,10,15,20,25,30 + last day of Feb;  |
//|    if not a Japanese business day (weekend, JP holiday,          |
//|    31 Dec - 3 Jan) move back to the previous business day.       |
//|  - Sell at 00:55 UTC (09:55 Tokyo), stop 12 pips above entry.    |
//|  - Close at 01:30 UTC (10:30 Tokyo).                             |
//|  - Size: RiskPercent of equity lost if the stop is hit.          |
//|    Default 1.75% (main case of the 9 Dec 2026 combined deck:      |
//|    gotobi 1.75% + momentum 0.5% on one account).                 |
//|  - Set CommissionPerLotRT to your broker's round-trip commission |
//|    so a stopped trade costs RiskPercent INCLUDING commission     |
//|    (the backtest sized on 12 + 0.2 slippage + 0.7 commission).   |
//|                                                                  |
//| Attach to a USDJPY chart (any timeframe). Allow Algo Trading.    |
//| Live: UTC comes from your PC clock (keep it synced).             |
//| Strategy Tester: set ServerUTCOffset/BrokerUsesUSDST to match    |
//| your broker's server time (most are UTC+2, +3 in US summer).     |
//+------------------------------------------------------------------+
#property copyright "gex-tracker Test 18"
#property version   "1.11"
#property strict

#include <Trade\Trade.mqh>

//--- inputs
input double RiskPercent         = 1.75;  // % of equity lost if the stop is hit (main case 1.75%)
input double FixedLots           = 0.0;   // >0: use this lot size instead of RiskPercent
input double StopPips            = 12.0;  // stop distance above entry (pips)
input int    EntryHourUTC        = 0;     // entry 00:55 UTC = 09:55 Tokyo
input int    EntryMinuteUTC      = 55;
input int    EntryWindowMinutes  = 4;     // only enter between 00:55 and 00:59 UTC
input int    ExitHourUTC         = 1;     // exit 01:30 UTC = 10:30 Tokyo
input int    ExitMinuteUTC       = 30;
input double MaxSpreadPips       = 0.0;   // >0: skip the trade if spread is wider (0 = off, as in the backtest)
input double CommissionPerLotRT  = 0.0;   // your round-trip commission per 1.0 lot, account currency (used in sizing)
input int    MaxSlippagePoints   = 10;    // 10 points = 1 pip on a 3-digit quote
input long   MagicNumber         = 180018;
input bool   AutoUTCWhenLive     = true;  // live: UTC from TimeGMT()
input int    ServerUTCOffset     = 2;     // tester (or live if Auto off): broker server = UTC + this in winter
input bool   BrokerUsesUSDST     = true;  // ...and +1 hour during US daylight saving (typical "New York close" brokers)
input bool   VerboseLog          = true;

CTrade trade;
string GV_LAST;   // global variable: last entry date (UTC midnight), survives restarts
ulong  g_closeTicket = 0;      // position we last asked to close (OnTick and OnTimer can both fire in the same instant)
uint   g_closeTick   = 0;      // GetTickCount() of that request
ulong  g_reportPos   = 0;      // position whose result still has to be written to the log

//--- Japanese national holidays 2004-2035 (Python 'holidays' package, JP), yyyymmdd, sorted
int JP_HOL[] = {
   20040101,20040112,20040211,20040320,20040429,20040503,20040504,20040505,20040719,20040920,
   20040923,20041011,20041103,20041123,20041223,20050101,20050110,20050211,20050320,20050321,
   20050429,20050503,20050504,20050505,20050718,20050919,20050923,20051010,20051103,20051123,
   20051223,20060101,20060102,20060109,20060211,20060321,20060429,20060503,20060504,20060505,
   20060717,20060918,20060923,20061009,20061103,20061123,20061223,20070101,20070108,20070211,
   20070212,20070321,20070429,20070430,20070503,20070504,20070505,20070716,20070917,20070923,
   20070924,20071008,20071103,20071123,20071223,20071224,20080101,20080114,20080211,20080320,
   20080429,20080503,20080504,20080505,20080506,20080721,20080915,20080923,20081013,20081103,
   20081123,20081124,20081223,20090101,20090112,20090211,20090320,20090429,20090503,20090504,
   20090505,20090506,20090720,20090921,20090922,20090923,20091012,20091103,20091123,20091223,
   20100101,20100111,20100211,20100321,20100322,20100429,20100503,20100504,20100505,20100719,
   20100920,20100923,20101011,20101103,20101123,20101223,20110101,20110110,20110211,20110321,
   20110429,20110503,20110504,20110505,20110718,20110919,20110923,20111010,20111103,20111123,
   20111223,20120101,20120102,20120109,20120211,20120320,20120429,20120430,20120503,20120504,
   20120505,20120716,20120917,20120922,20121008,20121103,20121123,20121223,20121224,20130101,
   20130114,20130211,20130320,20130429,20130503,20130504,20130505,20130506,20130715,20130916,
   20130923,20131014,20131103,20131104,20131123,20131223,20140101,20140113,20140211,20140321,
   20140429,20140503,20140504,20140505,20140506,20140721,20140915,20140923,20141013,20141103,
   20141123,20141124,20141223,20150101,20150112,20150211,20150321,20150429,20150503,20150504,
   20150505,20150506,20150720,20150921,20150922,20150923,20151012,20151103,20151123,20151223,
   20160101,20160111,20160211,20160320,20160321,20160429,20160503,20160504,20160505,20160718,
   20160811,20160919,20160922,20161010,20161103,20161123,20161223,20170101,20170102,20170109,
   20170211,20170320,20170429,20170503,20170504,20170505,20170717,20170811,20170918,20170923,
   20171009,20171103,20171123,20171223,20180101,20180108,20180211,20180212,20180321,20180429,
   20180430,20180503,20180504,20180505,20180716,20180811,20180917,20180923,20180924,20181008,
   20181103,20181123,20181223,20181224,20190101,20190114,20190211,20190321,20190429,20190430,
   20190501,20190502,20190503,20190504,20190505,20190506,20190715,20190811,20190812,20190916,
   20190923,20191014,20191022,20191103,20191104,20191123,20200101,20200113,20200211,20200223,
   20200224,20200320,20200429,20200503,20200504,20200505,20200506,20200723,20200724,20200810,
   20200921,20200922,20201103,20201123,20210101,20210111,20210211,20210223,20210320,20210429,
   20210503,20210504,20210505,20210722,20210723,20210808,20210809,20210920,20210923,20211103,
   20211123,20220101,20220110,20220211,20220223,20220321,20220429,20220503,20220504,20220505,
   20220718,20220811,20220919,20220923,20221010,20221103,20221123,20230101,20230102,20230109,
   20230211,20230223,20230321,20230429,20230503,20230504,20230505,20230717,20230811,20230918,
   20230923,20231009,20231103,20231123,20240101,20240108,20240211,20240212,20240223,20240320,
   20240429,20240503,20240504,20240505,20240506,20240715,20240811,20240812,20240916,20240922,
   20240923,20241014,20241103,20241104,20241123,20250101,20250113,20250211,20250223,20250224,
   20250320,20250429,20250503,20250504,20250505,20250506,20250721,20250811,20250915,20250923,
   20251013,20251103,20251123,20251124,20260101,20260112,20260211,20260223,20260320,20260429,
   20260503,20260504,20260505,20260506,20260720,20260811,20260921,20260922,20260923,20261012,
   20261103,20261123,20270101,20270111,20270211,20270223,20270321,20270322,20270429,20270503,
   20270504,20270505,20270719,20270811,20270920,20270923,20271011,20271103,20271123,20280101,
   20280110,20280211,20280223,20280320,20280429,20280503,20280504,20280505,20280717,20280811,
   20280918,20280922,20281009,20281103,20281123,20290101,20290108,20290211,20290212,20290223,
   20290320,20290429,20290430,20290503,20290504,20290505,20290716,20290811,20290917,20290923,
   20290924,20291008,20291103,20291123,20300101,20300114,20300211,20300223,20300320,20300429,
   20300503,20300504,20300505,20300506,20300715,20300811,20300812,20300916,20300923,20301014,
   20301103,20301104,20301123,20310101,20310113,20310211,20310223,20310224,20310321,20310429,
   20310503,20310504,20310505,20310506,20310721,20310811,20310915,20310923,20311013,20311103,
   20311123,20311124,20320101,20320112,20320211,20320223,20320320,20320429,20320503,20320504,
   20320505,20320719,20320811,20320920,20320921,20320922,20321011,20321103,20321123,20330101,
   20330110,20330211,20330223,20330320,20330321,20330429,20330503,20330504,20330505,20330718,
   20330811,20330919,20330923,20331010,20331103,20331123,20340101,20340102,20340109,20340211,
   20340223,20340320,20340429,20340503,20340504,20340505,20340717,20340811,20340918,20340923,
   20341009,20341103,20341123,20350101,20350108,20350211,20350212,20350223,20350321,20350429,
   20350430,20350503,20350504,20350505,20350716,20350811,20350917,20350923,20350924,20351008,
   20351103,20351123
};

//+------------------------------------------------------------------+
//| Helpers                                                          |
//+------------------------------------------------------------------+
double PipSize()
  {
   int d = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   double pt = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   return (d == 3 || d == 5) ? pt * 10.0 : pt;
  }

int YMD(datetime t)
  {
   MqlDateTime s; TimeToStruct(t, s);
   return s.year * 10000 + s.mon * 100 + s.day;
  }

datetime MakeDate(int y, int m, int d)
  {
   MqlDateTime s; ZeroMemory(s);
   s.year = y; s.mon = m; s.day = d;
   return StructToTime(s);
  }

int DaysInMonth(int y, int m)
  {
   int ny = (m == 12) ? y + 1 : y, nm = (m == 12) ? 1 : m + 1;
   return (int)((MakeDate(ny, nm, 1) - MakeDate(y, m, 1)) / 86400);
  }

// n-th Sunday (n>=1) of a month, as a date
datetime NthSunday(int y, int m, int n)
  {
   datetime t = MakeDate(y, m, 1);
   MqlDateTime s; TimeToStruct(t, s);
   int first = (7 - s.day_of_week) % 7;           // days to first Sunday
   return t + (datetime)((first + 7 * (n - 1)) * 86400);
  }

// US daylight saving in effect at this server-ish time (2nd Sun Mar -> 1st Sun Nov)
bool InUSDST(datetime t)
  {
   MqlDateTime s; TimeToStruct(t, s);
   datetime a = NthSunday(s.year, 3, 2), b = NthSunday(s.year, 11, 1);
   return (t >= a && t < b);
  }

datetime UtcNow()
  {
   bool tester = (bool)MQLInfoInteger(MQL_TESTER);
   if(AutoUTCWhenLive && !tester)
      return TimeGMT();
   datetime srv = TimeCurrent();
   int off = ServerUTCOffset + ((BrokerUsesUSDST && InUSDST(srv)) ? 1 : 0);
   return srv - (datetime)(off * 3600);
  }

bool IsJPHoliday(datetime d)
  {
   int k = YMD(d);
   int n = ArraySize(JP_HOL);
   int lo = 0, hi = n - 1;
   while(lo <= hi)
     {
      int mid = (lo + hi) / 2;
      if(JP_HOL[mid] == k) return true;
      if(JP_HOL[mid] < k) lo = mid + 1; else hi = mid - 1;
     }
   return false;
  }

bool IsJPBusinessDay(datetime d)
  {
   MqlDateTime s; TimeToStruct(d, s);
   if(s.day_of_week == 0 || s.day_of_week == 6) return false;
   if((s.mon == 12 && s.day == 31) || (s.mon == 1 && s.day <= 3)) return false;   // bank holidays
   return !IsJPHoliday(d);
  }

datetime MoveBack(datetime d)
  {
   for(int i = 0; i < 15 && !IsJPBusinessDay(d); i++)
      d -= 86400;
   return d;
  }

// Is this UTC date (midnight) a gotobi day? Checks targets in this month and next month
bool IsGotobi(datetime day)
  {
   MqlDateTime s; TimeToStruct(day, s);
   for(int k = 0; k < 2; k++)
     {
      int y = s.year, m = s.mon + k;
      if(m > 12) { m -= 12; y++; }
      int last = DaysInMonth(y, m);
      int targets[7] = {5, 10, 15, 20, 25, 30, 0};
      targets[6] = (m == 2) ? last : 0;
      for(int i = 0; i < 7; i++)
        {
         int dd = targets[i];
         if(dd <= 0 || dd > last) continue;
         if(MoveBack(MakeDate(y, m, dd)) == day) return true;
        }
     }
   return false;
  }

bool FindPosition(ulong &ticket)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == MagicNumber)
        { ticket = tk; return true; }
     }
   return false;
  }

double LotsForRisk(double bid, double sl)
  {
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double lots;
   if(FixedLots > 0)
      lots = FixedLots;
   else
     {
      double pl = 0.0;
      if(!OrderCalcProfit(ORDER_TYPE_SELL, _Symbol, 1.0, bid, sl, pl) || pl >= 0)
        { Print("Gotobi: OrderCalcProfit failed, error ", GetLastError()); return 0.0; }
      double lossPerLot = -pl + CommissionPerLotRT;
      double risk = AccountInfoDouble(ACCOUNT_EQUITY) * RiskPercent / 100.0;
      lots = risk / lossPerLot;
     }
   lots = MathFloor(lots / step) * step;
   if(lots < vmin)
     {
      Print("Gotobi: size ", DoubleToString(lots, 2), " below broker minimum ", DoubleToString(vmin, 2), " - trade skipped");
      return 0.0;
     }
   return MathMin(lots, vmax);
  }

// Fill price, commission and result of a closed position, from the account history. Returns false if not there yet.
bool ReportPosition(ulong posId)
  {
   if(!HistorySelectByPosition(posId)) return false;
   double inPx = 0, outPx = 0, profit = 0, comm = 0, swap = 0, vol = 0;
   bool hasIn = false, hasOut = false;
   for(int i = 0; i < HistoryDealsTotal(); i++)
     {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
      if(entry == DEAL_ENTRY_IN)  { inPx = HistoryDealGetDouble(d, DEAL_PRICE); vol = HistoryDealGetDouble(d, DEAL_VOLUME); hasIn = true; }
      if(entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY) { outPx = HistoryDealGetDouble(d, DEAL_PRICE); hasOut = true; }
      profit += HistoryDealGetDouble(d, DEAL_PROFIT);
      comm   += HistoryDealGetDouble(d, DEAL_COMMISSION) + HistoryDealGetDouble(d, DEAL_FEE);
      swap   += HistoryDealGetDouble(d, DEAL_SWAP);
     }
   if(!hasIn || !hasOut) return false;
   double pip = PipSize();
   double commPips = 0;
   double pipValuePerLot = 0;
   if(vol > 0 && OrderCalcProfit(ORDER_TYPE_SELL, _Symbol, 1.0, inPx, inPx - pip, pipValuePerLot) && pipValuePerLot > 0)
      commPips = -comm / (vol * pipValuePerLot);
   PrintFormat("Gotobi: result #%I64u  sold %.3f, bought %.3f = %+.1f pips before commission | commission %.2f (= %.2f pips) | profit %.2f, swap %.2f, net %.2f %s",
               posId, inPx, outPx, (inPx - outPx) / pip, comm, commPips, profit, swap, profit + comm + swap, AccountInfoString(ACCOUNT_CURRENCY));
   return true;
  }

//+------------------------------------------------------------------+
//| Core logic, called every tick and every second                   |
//+------------------------------------------------------------------+
void Run()
  {
   datetime now = UtcNow();
   datetime day = now - (now % 86400);
   int sec = (int)(now % 86400);
   int entrySec = EntryHourUTC * 3600 + EntryMinuteUTC * 60;
   int exitSec  = ExitHourUTC * 3600 + ExitMinuteUTC * 60;

   //--- result of the last closed trade, once the broker's history has it
   if(g_reportPos != 0 && ReportPosition(g_reportPos)) g_reportPos = 0;

   ulong tk = 0;
   bool have = FindPosition(tk);

   //--- exit: at/after 01:30 UTC, or a leftover position from an earlier day
   if(have)
     {
      datetime opened = (datetime)PositionGetInteger(POSITION_TIME);
      bool stale = (TimeCurrent() - opened) > 3 * 3600;
      if(sec >= exitSec || sec < entrySec || stale)
        {
         // already asked to close this one in the last 10 s: the terminal just hasn't removed it from the list yet
         if(tk == g_closeTicket && GetTickCount() - g_closeTick < 10000) return;
         g_closeTicket = tk; g_closeTick = GetTickCount();
         ulong posId = (ulong)PositionGetInteger(POSITION_IDENTIFIER);
         bool ok = trade.PositionClose(tk);
         uint rc = trade.ResultRetcode();
         if(ok || rc == TRADE_RETCODE_POSITION_CLOSED)   // 10036 = already closed: that is a success too
           {
            if(VerboseLog) PrintFormat("Gotobi: closed #%I64u at %s UTC", tk, TimeToString(now, TIME_DATE | TIME_SECONDS));
            g_reportPos = posId;
            if(ReportPosition(posId)) g_reportPos = 0;
           }
         else
           {
            PrintFormat("Gotobi: close failed #%I64u, retcode %u %s - will retry", tk, rc, trade.ResultRetcodeDescription());
            g_closeTicket = 0;   // allow an immediate retry
           }
        }
      return;
     }

   //--- entry window
   if(sec < entrySec || sec >= entrySec + EntryWindowMinutes * 60) return;
   if(GlobalVariableCheck(GV_LAST) && (datetime)GlobalVariableGet(GV_LAST) == day) return;   // already traded today
   if(!IsGotobi(day)) return;
   GlobalVariableSet(GV_LAST, (double)day);   // one attempt per day, even if skipped below

   MqlTick t;
   if(!SymbolInfoTick(_Symbol, t)) return;
   double pip = PipSize();
   double spreadPips = (t.ask - t.bid) / pip;
   if(MaxSpreadPips > 0 && spreadPips > MaxSpreadPips)
     {
      PrintFormat("Gotobi: %s spread %.1f pips > %.1f - trade skipped", TimeToString(day, TIME_DATE), spreadPips, MaxSpreadPips);
      return;
     }
   double sl = NormalizeDouble(t.bid + StopPips * pip, _Digits);
   double lots = LotsForRisk(t.bid, sl);
   if(lots <= 0) return;
   if(trade.Sell(lots, _Symbol, 0.0, sl, 0.0, "gotobi"))
     {
      // some brokers return price 0 in the order result: take the fill from the deal, or from the position
      double fill = trade.ResultPrice(), comm = 0;
      ulong deal = trade.ResultDeal();
      if(deal > 0 && HistoryDealSelect(deal))
        {
         if(fill <= 0) fill = HistoryDealGetDouble(deal, DEAL_PRICE);
         comm = HistoryDealGetDouble(deal, DEAL_COMMISSION) + HistoryDealGetDouble(deal, DEAL_FEE);
        }
      ulong ptk = 0;
      if(fill <= 0 && FindPosition(ptk)) fill = PositionGetDouble(POSITION_PRICE_OPEN);
      if(VerboseLog)
         PrintFormat("Gotobi: SELL %.2f %s at %.3f (bid was %.3f, %.1f pips slippage), SL %.3f, spread %.1f pips, entry commission %.2f (%s UTC)",
                     lots, _Symbol, fill, t.bid, fill > 0 ? (t.bid - fill) / pip : 0.0, sl, spreadPips, comm,
                     TimeToString(now, TIME_DATE | TIME_SECONDS));
     }
   else
      PrintFormat("Gotobi: sell failed, retcode %u %s", trade.ResultRetcode(), trade.ResultRetcodeDescription());
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   if(StringFind(_Symbol, "USDJPY") < 0)
      Print("Gotobi: WARNING - attached to ", _Symbol, ", the rules were tested on USDJPY only");
   trade.SetExpertMagicNumber(MagicNumber);
   trade.SetDeviationInPoints(MaxSlippagePoints);
   trade.SetTypeFillingBySymbol(_Symbol);
   GV_LAST = "gotobi_last_" + IntegerToString(MagicNumber);

   datetime now = UtcNow();
   MqlDateTime s; TimeToStruct(now, s);
   if(s.year > 2035) Print("Gotobi: WARNING - holiday table ends in 2035, update JP_HOL");

   //--- list this month's and next month's trade days so you can check them
   string list = "";
   datetime d0 = MakeDate(s.year, s.mon, 1);
   for(int i = 0; i < 62; i++)
     {
      datetime d = d0 + (datetime)(i * 86400);
      if(IsGotobi(d)) list += TimeToString(d, TIME_DATE) + " ";
     }
   PrintFormat("Gotobi: UTC now %s. Trade days (this + next month): %s", TimeToString(now, TIME_DATE | TIME_MINUTES), list);
   PrintFormat("Gotobi: risk %.2f%% of equity per trade, stop %.1f pips, commission %.2f per lot round trip%s",
               RiskPercent, StopPips, CommissionPerLotRT, CommissionPerLotRT <= 0 ? " (SET THIS to match the backtest)" : "");
   if(!(bool)MQLInfoInteger(MQL_TESTER) && !AutoUTCWhenLive)
      Print("Gotobi: using manual UTC offset live - check it matches your broker");

   EventSetTimer(1);
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason) { EventKillTimer(); }
void OnTick()  { Run(); }
void OnTimer() { Run(); }
//+------------------------------------------------------------------+
