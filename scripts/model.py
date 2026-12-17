"""Fluid queue model of a typical support week, plus Erlang C for within-hour randomness.

Contacts arrive at each hour's real average rate. Agents on shift work the queue first in, first
out; each contact takes `aht` minutes of agent time. Work not done in an hour carries over, so an
unstaffed night builds a backlog that the morning shift drains. A contact's predicted first-response
time = time until the backlog ahead of it clears + random-arrival wait (Erlang C, only when the hour
is not overloaded) + its own handle time. Two passes over the week; the second is measured.
"""
import math
from erlang import interval_metrics

STEP = 5  # minutes


def week_waits(week_contacts, schedule, aht):
    """Return 7x24 predicted median first-response minutes for contacts arriving in each hour."""
    n = 7 * 24 * 60 // STEP
    arr = [week_contacts[(i * STEP) // 1440][((i * STEP) % 1440) // 60] * STEP / 60 for i in range(n)]
    cap = [schedule[(i * STEP) // 1440][((i * STEP) % 1440) // 60] * STEP / aht for i in range(n)]
    A, D = [0.0], [0.0]
    for p in range(2):
        for i in range(n):
            a = A[-1] + arr[i]
            D.append(min(a, D[-1] + cap[i]))
            A.append(a)
    out = [[0.0] * 24 for _ in range(7)]
    j = n  # pointer into departures, second pass starts at index n
    for d in range(7):
        for h in range(24):
            i0 = n + (d * 1440 + h * 60) // STEP
            mid = i0 + 30 // STEP  # contact arriving mid-hour
            target = A[mid]
            k = max(j, mid)
            while k < len(D) - 1 and D[k] < target - 1e-9:
                k += 1
            j = mid
            backlog_wait = (k - mid) * STEP
            if k == len(D) - 1 and D[k] < target - 1e-9:
                backlog_wait += 10080  # never cleared within the horizon
            m = interval_metrics(week_contacts[d][h], aht, max(int(round(schedule[d][h])), 0), 15)
            rand_wait = m["asa_min"] if (schedule[d][h] > 0 and math.isfinite(m["asa_min"]) and backlog_wait == 0) else 0.0
            out[d][h] = backlog_wait + rand_wait + aht
    return out


def by_hour(grid, week_contacts):
    """Contact-weighted average over the week for each hour of day."""
    res = []
    for h in range(24):
        w = sum(week_contacts[d][h] for d in range(7))
        res.append(sum(grid[d][h] * week_contacts[d][h] for d in range(7)) / w if w else 0.0)
    return res
