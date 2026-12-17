"""Queueing math for staffing a support queue (Erlang C).

All rates are per hour, handle times in minutes. Pure standard library.
"""
import math


def erlang_c(agents: int, load: float) -> float:
    """Probability a contact waits, for `agents` servers and offered load `load` (Erlangs)."""
    if load <= 0:
        return 0.0
    if agents <= load:
        return 1.0
    # numerically stable recursion on the Erlang B formula
    b = 1.0
    for k in range(1, agents + 1):
        b = load * b / (k + load * b)
    return agents * b / (agents - load * (1 - b))


def interval_metrics(arrivals_per_hour: float, aht_min: float, agents: int, target_min: float) -> dict:
    """Service level (share answered within target), average wait and occupancy for one hour."""
    load = arrivals_per_hour * aht_min / 60.0
    if arrivals_per_hour <= 0:
        return {"sl": 1.0, "asa_min": 0.0, "occ": 0.0, "pw": 0.0}
    if agents <= load:
        return {"sl": 0.0, "asa_min": float("inf"), "occ": 1.0, "pw": 1.0}
    pw = erlang_c(agents, load)
    sl = 1 - pw * math.exp(-(agents - load) * target_min / aht_min)
    asa = pw * aht_min / (agents - load)
    return {"sl": sl, "asa_min": asa, "occ": load / agents, "pw": pw}


RAND_CAP = 30.0  # minutes; an hour is too short for a queue near capacity to reach its long-run wait


def random_wait(arrivals_per_hour: float, aht_min: float, agents: float) -> float:
    """Random-arrival wait for a fractional number of agents, capped at RAND_CAP.

    At or over capacity the fluid backlog carries the wait, so this returns 0 there."""
    load = arrivals_per_hour * aht_min / 60.0
    if arrivals_per_hour <= 0 or agents <= load:
        return 0.0
    n = max(math.ceil(agents), math.floor(load) + 1)
    return min(erlang_c(n, load) * aht_min / (agents - load), RAND_CAP)


def agents_needed(arrivals_per_hour: float, aht_min: float, target_min: float, sl_goal: float, max_occ: float = 0.9) -> int:
    """Fewest agents that meet the service-level goal and keep occupancy at or below max_occ."""
    if arrivals_per_hour <= 0:
        return 0
    load = arrivals_per_hour * aht_min / 60.0
    n = max(1, math.ceil(load / max_occ))
    while interval_metrics(arrivals_per_hour, aht_min, n, target_min)["sl"] < sl_goal:
        n += 1
    return n


def days_to_detect(effect: float, sd: float, alpha_z: float = 1.96, power_z: float = 0.8416) -> int:
    """Days per arm for a two-sample comparison of daily means to detect `effect` with ~80% power."""
    if effect <= 0:
        return 10**6
    return math.ceil(2 * ((alpha_z + power_z) * sd / effect) ** 2)
