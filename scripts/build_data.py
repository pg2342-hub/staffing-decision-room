"""Build docs/data.json: per team, real volume, the capacity the team actually showed, the model fit, and test-sizing statistics.

Usage: python3 scripts/build_data.py data/profiles.json [data/request_mix.json]
"""
import json, math, statistics, sys
from model import week_waits, by_hour

TEAMS = {"AppleSupport": "Consumer electronics", "AmazonHelp": "Online retail", "comcastcares": "Cable and internet"}
NIGHT = [23, 0, 1, 2, 3, 4, 5, 6]
AHT = 6.0  # minutes; the page lets a visitor change it

prof = json.load(open(sys.argv[1]))
mix = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
out = {"aht_default": AHT, "teams": []}
for key, label in TEAMS.items():
    t = prof["teams"][key]
    wc, wr, act = t["week_contacts"], t["week_replies"], t["frt_by_hour"]
    rpc = sum(map(sum, wr)) / sum(map(sum, wc))
    best = None
    for u100 in range(50, 121):
        u = u100 / 100
        sched = [[wr[d][h] / rpc * AHT / 60 / u for h in range(24)] for d in range(7)]
        pred = by_hour(week_waits(wc, sched, AHT), wc)
        err = statistics.median(abs(pred[h] - act[h]) / act[h] for h in range(24))
        if best is None or err < best[0]:
            best = (err, u, pred)
    err, u, pred = best
    cap = [[round(wr[d][h] / rpc / u, 3) for h in range(24)] for d in range(7)]

    def cohort(day, hours):
        n = sum(day["contacts"][h] for h in hours if day["frt"][h] is not None)
        if not n:
            return None
        return sum(day["frt"][h] * day["contacts"][h] for h in hours if day["frt"][h] is not None) / n

    nights = [x for x in (cohort(d, NIGHT) for d in t["daily"]) if x is not None]
    days = [x for x in (cohort(d, range(9, 17)) for d in t["daily"]) if x is not None]
    out["teams"].append({
        "id": label.lower().replace(" and ", "-").replace(" ", "-"), "label": label, "days": t["days"], "start": t["start"], "end": t["end"],
        "contacts_per_day": round(t["answered_first_contacts"] / t["days"]),
        "replies_per_contact": round(rpc, 2), "utilization_fit": u,
        "fit_median_abs_pct_error": round(err, 3),
        "week": wc, "cap": cap, "actual_by_hour": act, "model_by_hour": [round(x, 1) for x in pred],
        "night_daily_mean": round(statistics.mean(nights), 1), "night_daily_sd": round(statistics.stdev(nights), 1),
        "day_daily_mean": round(statistics.mean(days), 1), "day_daily_sd": round(statistics.stdev(days), 1),
        "mix": mix.get(key),
    })
    print(label, "u", u, "fit err", round(err, 3), "night", round(statistics.mean(nights)), "+/-", round(statistics.stdev(nights)))
json.dump(out, open("docs/data.json", "w"), separators=(",", ":"))
