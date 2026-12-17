"""Turn the aggregated corpus files into the page's data: one profile per support team.

Usage: python3 scripts/prepare.py <agg_dir> [n_brands]
Writes data/profiles.json
"""
import csv, json, sys, statistics
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

agg = sys.argv[1]
n_brands = int(sys.argv[2]) if len(sys.argv) > 2 else 6
ET = ZoneInfo("America/New_York")

brands = json.load(open(f"{agg}/brands.json"))
rows = defaultdict(list)
for r in csv.DictReader(open(f"{agg}/hourly.csv")):
    rows[r["brand"]].append(r)

ranked = sorted(brands, key=lambda b: -brands[b]["answered_first_contacts"])[:n_brands]
out = {"timezone": "America/New_York", "teams": {}}
for b in ranked:
    by_day = defaultdict(lambda: {"c": [0] * 24, "r": [0] * 24, "f": [None] * 24})
    for r in rows[b]:
        t = datetime.strptime(r["hour_utc"], "%Y-%m-%dT%H:00Z").replace(tzinfo=timezone.utc).astimezone(ET)
        d = by_day[t.date().isoformat()]
        d["c"][t.hour] += int(r["first_contacts"])
        d["r"][t.hour] += int(float(r["brand_replies"]))
        d["f"][t.hour] = float(r["median_frt_min"])
    # keep the dense stretch: days with at least 40% of the median daily volume, trimmed to whole weeks
    totals = {d: sum(v["c"]) for d, v in by_day.items()}
    med = statistics.median(totals.values())
    days = sorted(d for d, t in totals.items() if t >= 0.4 * med)
    # longest run of consecutive days
    best, cur = [], []
    for d in days:
        if cur and (datetime.fromisoformat(d) - datetime.fromisoformat(cur[-1])).days != 1:
            best, cur = (cur if len(cur) > len(best) else best), []
        cur.append(d)
    best = cur if len(cur) > len(best) else best
    best = best[: len(best) // 7 * 7] or best
    daily = [{"date": d, "dow": datetime.fromisoformat(d).weekday(), "contacts": by_day[d]["c"],
              "replies": by_day[d]["r"], "frt": by_day[d]["f"]} for d in best]
    # typical week: mean contacts and replies per hour of week (Mon=0)
    week_c = [[0.0] * 24 for _ in range(7)]; week_r = [[0.0] * 24 for _ in range(7)]; n = [0] * 7
    for d in daily:
        n[d["dow"]] += 1
        for h in range(24):
            week_c[d["dow"]][h] += d["contacts"][h]; week_r[d["dow"]][h] += d["replies"][h]
    week_c = [[round(x / max(n[w], 1), 2) for x in week_c[w]] for w in range(7)]
    week_r = [[round(x / max(n[w], 1), 2) for x in week_r[w]] for w in range(7)]
    # median first response by hour of day, weighted by contacts
    frt_hour = []
    for h in range(24):
        vals = []
        for d in daily:
            if d["frt"][h] is not None and d["contacts"][h]:
                vals += [d["frt"][h]] * d["contacts"][h]
        frt_hour.append(round(statistics.median(vals), 1) if vals else None)
    out["teams"][b] = {"days": len(daily), "start": best[0], "end": best[-1],
                       "answered_first_contacts": sum(sum(d["contacts"]) for d in daily),
                       "week_contacts": week_c, "week_replies": week_r, "frt_by_hour": frt_hour,
                       "daily": daily}
    print(b, len(daily), "days", best[0], "to", best[-1], "contacts", out["teams"][b]["answered_first_contacts"])
json.dump(out, open("data/profiles.json", "w"), separators=(",", ":"))
