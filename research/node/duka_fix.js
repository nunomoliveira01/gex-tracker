// Download Dukascopy 1-minute bid/ask bars for one FX pair, keep only 13:30-16:30 UTC (covers 15:00-16:05 London in summer and winter).
// Usage: node duka_fix.js research/data/fix eurusd 2004 2026
const fs = require('fs');
const { getHistoricalRates } = require('dukascopy-node');
const out = process.argv[2] || 'research/data/fix';
const inst = process.argv[3] || 'eurusd';
const y0 = +(process.argv[4] || 2004), y1 = +(process.argv[5] || 2026);
fs.mkdirSync(out, { recursive: true });
const keep = ts => { const d = new Date(ts); const m = d.getUTCHours() * 60 + d.getUTCMinutes(); return m >= 810 && m <= 990; };
(async () => {
  for (let y = y0; y <= y1; y++) {
    for (const side of ['bid', 'ask']) {
      const f = `${out}/${inst}_${side}_${y}.csv`;
      if (fs.existsSync(f) && y < 2026) { console.log('cached', f); continue; }
      const to = y === 2026 ? new Date('2026-12-12') : new Date(`${y + 1}-01-01`);
      for (let k = 0; k < 3; k++) {
        try {
          const rows = await getHistoricalRates({ instrument: inst, dates: { from: new Date(`${y}-01-01`), to },
            timeframe: 'm1', priceType: side, format: 'json', volumes: false, batchSize: 15, pauseBetweenBatchesMs: 300, retryCount: 5 });
          const r = rows.filter(x => keep(x.timestamp));
          fs.writeFileSync(f, 'timestamp,open,high,low,close\n' + r.map(x => [x.timestamp, x.open, x.high, x.low, x.close].join(',')).join('\n'));
          console.log(inst, y, side, rows.length, '->', r.length);
          break;
        } catch (e) { console.log('fail', inst, y, side, 'try', k + 1, e.message); }
      }
    }
  }
})();
