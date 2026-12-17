// Turns a team's real profile plus the levers into predicted outcomes. Used by the page and by scripts/memo_numbers.js.
(function (root) {
  const M = (typeof module !== 'undefined') ? require('./model.js') : root.SDR;
  const NIGHT = [23, 0, 1, 2, 3, 4, 5, 6];
  const DAY_FROM = 10, DAY_TO = 18; // hours agent-time can be moved out of

  function schedule(team, aht, moveK) {
    // team.cap: 7x24 contacts per hour the team actually cleared (replies per contact, calibrated utilization)
    const base = team.cap.map(r => r.map(c => c * aht / 60));
    if (!moveK) return base;
    return base.map(row => {
      const out = row.slice();
      const pool = row.slice(DAY_FROM, DAY_TO).reduce((a, b) => a + b, 0);
      const take = Math.min(moveK, pool * 0.5);
      for (let h = DAY_FROM; h < DAY_TO; h++) out[h] -= take * row[h] / pool;
      NIGHT.forEach(h => { out[h] += take / NIGHT.length; });
      return out;
    });
  }

  function run(team, opts) {
    const aht = opts.aht, ai = opts.aiShare || 0, mode = opts.aiMode || 'always';
    const sched = schedule(team, aht, opts.moveK || 0);
    const lam = team.week.map((row, d) => row.map((c, h) => {
      const on = mode === 'always' || team.cap[d][h] < 0.5;
      return c * (1 - (on ? ai : 0));
    }));
    const w = M.weekWaits(lam, sched, aht);
    // contact-weighted outcomes; AI-closed contacts get an answer in about a minute
    const cohorts = [];
    let tot = 0, within = 0, sum = 0, nightN = 0, nightS = 0, dayN = 0, dayS = 0;
    const byHour = Array(24).fill(0), byHourN = Array(24).fill(0);
    for (let d = 0; d < 7; d++) for (let h = 0; h < 24; h++) {
      const all = team.week[d][h], hum = lam[d][h], bot = all - hum;
      cohorts.push([w[d][h], hum], [1, bot]);
      tot += all; sum += w[d][h] * hum + bot;
      within += (w[d][h] <= 60 ? hum : 0) + bot;
      const avg = all ? (w[d][h] * hum + bot) / all : 0;
      byHour[h] += avg * all; byHourN[h] += all;
      if (NIGHT.includes(h)) { nightN += all; nightS += avg * all; }
      if (h >= 9 && h < 17) { dayN += all; dayS += avg * all; }
    }
    cohorts.sort((a, b) => a[0] - b[0]);
    let acc = 0, median = 0;
    for (const [v, n] of cohorts) { acc += n; if (acc >= tot / 2) { median = v; break; } }
    const agentHours = sched.reduce((a, r) => a + r.reduce((x, y) => x + y, 0), 0) / 7;
    return {
      mean: sum / tot, median, within60: within / tot,
      night: nightS / nightN, day: dayS / dayN,
      byHour: byHour.map((s, h) => s / byHourN[h]),
      agentsByHour: Array.from({ length: 24 }, (_, h) => sched.reduce((a, r) => a + r[h], 0) / 7),
      agentHours, aiClosedPerDay: (tot - lam.flat().reduce((a, b) => a + b, 0)) / 7
    };
  }

  function daysToDetect(effect, sd) {
    if (effect <= 0) return Infinity;
    return Math.ceil(2 * Math.pow((1.96 + 0.8416) * sd / effect, 2));
  }

  const api = { schedule, run, daysToDetect, NIGHT };
  if (typeof module !== 'undefined') module.exports = api; else root.SCN = api;
})(this);
