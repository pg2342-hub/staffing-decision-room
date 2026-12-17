// Same model as scripts/model.py and scripts/erlang.py, for the page. Kept in step by tests/test_parity.py.
(function (root) {
  const STEP = 5;
  function erlangC(agents, load) {
    if (load <= 0) return 0;
    if (agents <= load) return 1;
    let b = 1;
    for (let k = 1; k <= agents; k++) b = load * b / (k + load * b);
    return agents * b / (agents - load * (1 - b));
  }
  function intervalMetrics(lam, aht, agents, target) {
    const load = lam * aht / 60;
    if (lam <= 0) return { sl: 1, asa: 0 };
    if (agents <= load) return { sl: 0, asa: Infinity };
    const pw = erlangC(agents, load);
    return { sl: 1 - pw * Math.exp(-(agents - load) * target / aht), asa: pw * aht / (agents - load) };
  }
  // weekContacts, schedule: 7x24 arrays. Returns 7x24 predicted first-response minutes for a contact arriving mid-hour.
  function weekWaits(weekContacts, schedule, aht) {
    const n = 7 * 24 * 60 / STEP;
    const A = [0], D = [0];
    for (let p = 0; p < 2; p++) {
      for (let i = 0; i < n; i++) {
        const d = Math.floor(i * STEP / 1440), h = Math.floor((i * STEP % 1440) / 60);
        const a = A[A.length - 1] + weekContacts[d][h] * STEP / 60;
        D.push(Math.min(a, D[D.length - 1] + schedule[d][h] * STEP / aht));
        A.push(a);
      }
    }
    const out = [];
    let j = n;
    for (let d = 0; d < 7; d++) {
      const row = [];
      for (let h = 0; h < 24; h++) {
        const mid = n + (d * 1440 + h * 60) / STEP + 30 / STEP;
        const target = A[mid];
        let k = Math.max(j, mid);
        while (k < D.length - 1 && D[k] < target - 1e-9) k++;
        j = mid;
        let backlog = (k - mid) * STEP;
        if (k === D.length - 1 && D[k] < target - 1e-9) backlog += 10080;
        const m = intervalMetrics(weekContacts[d][h], aht, Math.max(Math.round(schedule[d][h]), 0), 15);
        const rand = (schedule[d][h] > 0 && isFinite(m.asa) && backlog === 0) ? m.asa : 0;
        row.push(backlog + rand + aht);
      }
      out.push(row);
    }
    return out;
  }
  const api = { erlangC, intervalMetrics, weekWaits };
  if (typeof module !== 'undefined') module.exports = api; else root.SDR = api;
})(this);
