// Download Dukascopy Nasdaq 100 CFD (USATECHIDXUSD) 5-minute bid/ask bars, one file per side and year.
const fs = require('fs');
const { getHistoricalRates } = require('dukascopy-node');
const out = process.argv[2] || 'research/data/duka';
const y0 = +(process.argv[3] || 2012), y1 = +(process.argv[4] || 2026);
fs.mkdirSync(out, { recursive: true });
(async () => {
  for (let y = y0; y <= y1; y++) {
    for (const side of ['bid', 'ask']) {
      const f = `${out}/${side}_${y}.csv`;
      if (fs.existsSync(f) && y < 2026) { console.log('cached', f); continue; }
      const to = y === 2026 ? new Date('2026-11-29') : new Date(`${y + 1}-01-01`);
      try {
        const rows = await getHistoricalRates({ instrument: 'usatechidxusd', dates: { from: new Date(`${y}-01-01`), to },
          timeframe: 'm5', priceType: side, format: 'json', volumes: false, batchSize: 15, pauseBetweenBatchesMs: 500, retryCount: 5 });
        if (!rows.length) { console.log('no data', y, side); continue; }
        fs.writeFileSync(f, 'timestamp,open,high,low,close\n' + rows.map(r => [r.timestamp, r.open, r.high, r.low, r.close].join(',')).join('\n'));
        console.log(y, side, rows.length, new Date(rows[0].timestamp).toISOString());
      } catch (e) { console.log('fail', y, side, e.message); }
    }
  }
})();
