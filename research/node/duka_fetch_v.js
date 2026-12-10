// Dukascopy 5-minute bid/ask bars WITH tick volume, one file per side and year.
// usage: node duka_fetch_v.js <instrument> <outdir> <y0> <y1>   e.g. usatechidxusd research/data/dukav/ndx 2012 2026
const fs = require('fs');
const { getHistoricalRates } = require('dukascopy-node');
const inst = process.argv[2], out = process.argv[3];
const y0 = +(process.argv[4] || 2012), y1 = +(process.argv[5] || 2026);
fs.mkdirSync(out, { recursive: true });
(async () => {
  for (let y = y0; y <= y1; y++) {
    for (const side of ['bid', 'ask']) {
      const f = `${out}/${side}_${y}.csv`;
      if (fs.existsSync(f) && y < 2026) { console.log('cached', f); continue; }
      const to = y === 2026 ? new Date(Date.now()) : new Date(`${y + 1}-01-01`);
      try {
        const rows = await getHistoricalRates({ instrument: inst, dates: { from: new Date(`${y}-01-01`), to },
          timeframe: 'm5', priceType: side, format: 'json', volumes: true, batchSize: 15, pauseBetweenBatchesMs: 500, retryCount: 5 });
        if (!rows.length) { console.log('no data', inst, y, side); continue; }
        fs.writeFileSync(f, 'timestamp,open,high,low,close,volume\n' + rows.map(r => [r.timestamp, r.open, r.high, r.low, r.close, r.volume ?? 0].join(',')).join('\n'));
        console.log(inst, y, side, rows.length, new Date(rows[0].timestamp).toISOString());
      } catch (e) { console.log('fail', inst, y, side, e.message); }
    }
  }
})();
