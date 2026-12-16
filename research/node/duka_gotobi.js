// Test 22: Dukascopy USDJPY 1-minute bid and ask, only 00:30-02:00 UTC of the days listed in a file (one date per line).
// usage: node duka_gotobi.js <dates.txt> <outdir>   -> <outdir>/bid.csv, ask.csv (timestamp ms UTC = minute start, OHLC)
const fs = require('fs');
const { getHistoricalRates } = require('dukascopy-node');
const days = fs.readFileSync(process.argv[2], 'utf8').split('\n').filter(Boolean), out = process.argv[3];
fs.mkdirSync(out, { recursive: true });
(async () => {
  for (const side of ['bid', 'ask']) {
    const f = `${out}/${side}.csv`;
    const done = new Set(fs.existsSync(f) ? fs.readFileSync(f, 'utf8').split('\n').slice(1).filter(Boolean)
      .map(l => new Date(+l.split(',')[0]).toISOString().slice(0, 10)) : []);
    if (!fs.existsSync(f)) fs.writeFileSync(f, 'timestamp,open,high,low,close\n');
    const todo = days.filter(d => !done.has(d));
    for (let i = 0; i < todo.length; i += 8) {
      const chunk = todo.slice(i, i + 8);
      const res = await Promise.all(chunk.map(async d => {
        for (let k = 0; k < 4; k++) {
          try {
            return await getHistoricalRates({ instrument: 'usdjpy', dates: { from: new Date(`${d}T00:30:00Z`), to: new Date(`${d}T02:00:00Z`) },
              timeframe: 'm1', priceType: side, format: 'json', retryCount: 3 });
          } catch (e) { await new Promise(r => setTimeout(r, 2000)); }
        }
        console.log('fail', side, d); return [];
      }));
      fs.appendFileSync(f, res.flat().map(r => [r.timestamp, r.open, r.high, r.low, r.close].join(',')).join('\n') + '\n');
      if (i % 200 === 0) console.log(side, i, '/', todo.length);
    }
  }
})();
