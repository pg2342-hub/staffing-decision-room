// Finds each team's recommended setting and writes the numbers the memo may use: data/memo_inputs.json
const fs = require('fs');
const S = require('../docs/scenario.js');
const D = JSON.parse(fs.readFileSync(__dirname + '/../docs/data.json'));
const AHT = D.aht_default, CONTAIN = 0.6;
// a complaint or an unclear message is not something to hand an AI agent by default
const SKIP = ['complaint_without_a_request', 'other_or_unclear'];
const fm = m => m >= 120 ? (m / 60).toFixed(1) + ' hours' : Math.round(m) + ' minutes';
function search(t, base, full, modes) {
  let best = null;
  for (const mode of modes) for (let k = 0; k <= 40; k++) {
    if (k > 0 && k < 5) continue;               // a move of an hour or two is noise, not a schedule change
    const o = { aht: AHT, moveK: k, aiShare: full * CONTAIN, aiMode: mode };
    const r = S.run(t, o);
    if (r.day > base.day + 1) continue;            // never make the daytime worse
    const score = r.mean + (mode === 'always' ? 10 : 0) + k * 0.25; // prefer fewer moves and AI only off-hours
    if (!best || score < best.score) best = { score, o, r };
  }
  return best;
}
const out = {};
for (const t of D.teams) {
  const full = t.mix ? Object.entries(t.mix.full_by_type).filter(([k]) => !SKIP.includes(k)).reduce((a, [, v]) => a + v, 0) : 0;
  const base = S.run(t, { aht: AHT });
  // step one stays headcount-neutral and keeps AI to empty hours; AI all day only where that alone does nothing
  let best = search(t, base, full, ['offhours']);
  if (base.mean - best.r.mean < 1) best = search(t, base, full, ['always']);
  const r = best.r, o = best.o;
  const r2 = S.run(t, { ...o, aiMode: 'always' }); // step two, only if step one holds
  const rs = S.run(t, { ...o, aiShare: 0 });          // the schedule change on its own
  const b4 = S.run(t, { aht: 4 }), r4 = S.run(t, { ...o, aht: 4 }), b8 = S.run(t, { aht: 8 }), r8 = S.run(t, { ...o, aht: 8 });
  const nightEffect = base.night - r.night;
  const nightDays = S.daysToDetect(nightEffect, t.night_daily_sd);
  const dayGuardDays = S.daysToDetect(15, t.day_daily_sd);
  out[t.id] = {
    setting: { moveK: o.moveK, containment: CONTAIN, aht: AHT, aiMode: o.aiMode },
    facts: {
      team: t.label, days_of_data: t.days, contacts_per_day: t.contacts_per_day,
      agent_hours_moved_per_day: o.moveK, agent_hours_per_day: Math.round(r.agentHours),
      ai_close_rate_assumed: Math.round(CONTAIN * 100) + '%', share_of_contacts_ai_could_handle_alone: Math.round(full * 100) + '%',
      ai_closed_per_day: Math.round(r.aiClosedPerDay), ai_closed_share_of_all_contacts: Math.round(r.aiClosedPerDay / t.contacts_per_day * 100) + '%',
      median_with_schedule_change_alone: fm(rs.median), within_hour_with_schedule_change_alone: Math.round(rs.within60 * 100) + '%',
      agent_hours_are: 'inferred from how fast the team cleared contacts at an assumed 6 minutes per contact, not a real schedule',
      median_today_if_handle_time_is_4_minutes: fm(b4.median), median_new_if_handle_time_is_4_minutes: fm(r4.median),
      median_today_if_handle_time_is_8_minutes: fm(b8.median), median_new_if_handle_time_is_8_minutes: fm(r8.median), ai_hours: o.aiMode === 'offhours' ? 'only in the hours with no one on shift in today\'s schedule' : 'all day',
      median_today: fm(base.median), median_new: fm(r.median),
      within_hour_today: Math.round(base.within60 * 100) + '%', within_hour_new: Math.round(r.within60 * 100) + '%',
      overnight_wait_today: fm(base.night), overnight_wait_new: fm(r.night),
      daytime_wait_today: fm(base.day), daytime_wait_new: fm(r.day),
      model_typical_miss: Math.round(t.fit_median_abs_pct_error * 100) + '%',
      real_overnight_daily_swing: fm(t.night_daily_sd), real_daytime_daily_swing: fm(t.day_daily_sd),
      days_to_see_overnight_gain: isFinite(nightDays) ? (nightDays <= 3 ? 'within the first few days' : nightDays) : 'not measurable',
      days_to_rule_out_15_minute_daytime_slowdown: dayGuardDays,
      practical_test_length: (isFinite(nightDays) && nightDays <= 14) ? '2 weeks' : '4 weeks',
      step_two_ai_all_day_median: fm(r2.median), step_two_ai_all_day_daytime_wait: fm(r2.day),
      step_two_ai_closed_per_day: Math.round(r2.aiClosedPerDay),
    },
  };
  console.log(t.label, JSON.stringify(out[t.id].setting), out[t.id].facts.median_today, '->', out[t.id].facts.median_new, 'night', out[t.id].facts.overnight_wait_today, '->', out[t.id].facts.overnight_wait_new);
}
fs.writeFileSync(__dirname + '/../data/memo_inputs.json', JSON.stringify(out, null, 1));
