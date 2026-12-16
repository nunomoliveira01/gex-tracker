// Test 23: Dukascopy daily bid candles (UTC days) for a list of instruments -> <outdir>/<instrument>.csv
// usage: node duka_daily.js <outdir> <from-year> inst1 inst2 ...
const fs = require('fs');
const { getHistoricalRates } = require('dukascopy-node');
const [out, y0, ...insts] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
(async () => {
  for (const inst of insts) {
    try {
      const rows = await getHistoricalRates({ instrument: inst, dates: { from: new Date(`${y0}-01-01`), to: new Date() },
        timeframe: 'd1', priceType: 'bid', format: 'json', retryCount: 5 });
      fs.writeFileSync(`${out}/${inst}.csv`, 'timestamp,open,high,low,close\n' + rows.map(r => [r.timestamp, r.open, r.high, r.low, r.close].join(',')).join('\n'));
      console.log(inst, rows.length, rows.length ? new Date(rows[0].timestamp).toISOString() : '');
    } catch (e) { console.log('fail', inst, e.message); }
  }
})();
