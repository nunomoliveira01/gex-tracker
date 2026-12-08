// Download Dukascopy USDJPY 1-minute bid/ask bars, keep only 00:45-01:45 UTC (the Tokyo fix window).
// Usage: node duka_usdjpy.js research/data/usdjpy 2004 2026
const fs = require('fs');
const { getHistoricalRates } = require('dukascopy-node');
const out = process.argv[2] || 'research/data/usdjpy';
const y0 = +(process.argv[3] || 2004), y1 = +(process.argv[4] || 2026);
fs.mkdirSync(out, { recursive: true });
const keep = ts => { const d = new Date(ts); const m = d.getUTCHours() * 60 + d.getUTCMinutes(); return m >= 45 && m <= 105; };
(async () => {
  for (let y = y0; y <= y1; y++) {
    for (const side of ['bid', 'ask']) {
      const f = `${out}/${side}_${y}.csv`;
      if (fs.existsSync(f) && y < 2026) { console.log('cached', f); continue; }
      const to = y === 2026 ? new Date('2026-12-05') : new Date(`${y + 1}-01-01`);
      try {
        const rows = await getHistoricalRates({ instrument: 'usdjpy', dates: { from: new Date(`${y}-01-01`), to },
          timeframe: 'm1', priceType: side, format: 'json', volumes: false, batchSize: 15, pauseBetweenBatchesMs: 300, retryCount: 5 });
        const k = rows.filter(r => keep(r.timestamp));
        fs.writeFileSync(f, 'timestamp,open,high,low,close\n' + k.map(r => [r.timestamp, r.open, r.high, r.low, r.close].join(',')).join('\n'));
        console.log(y, side, rows.length, '->', k.length);
      } catch (e) { console.log('fail', y, side, e.message); }
    }
  }
})();
