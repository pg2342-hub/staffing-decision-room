import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from erlang import erlang_c, interval_metrics, agents_needed, days_to_detect


def test_known_value():
    # Compare the stable recursion with the closed form for several cases
    for n, a in [(7, 5.0), (12, 9.5), (40, 33.0)]:
        s = sum(a**k / math.factorial(k) for k in range(n))
        t = a**n / math.factorial(n) * n / (n - a)
        assert abs(erlang_c(n, a) - t / (s + t)) < 1e-9


def test_overloaded():
    assert interval_metrics(100, 6, 10, 1)["sl"] == 0.0


def test_agents_needed_monotone():
    a = agents_needed(60, 6, 15, 0.8)
    b = agents_needed(120, 6, 15, 0.8)
    assert b > a > 0
    assert interval_metrics(60, 6, a, 15)["sl"] >= 0.8
    assert interval_metrics(60, 6, a - 1, 15)["sl"] < 0.8 or (60 * 6 / 60) / (a - 1) > 0.9


def test_days_to_detect():
    assert days_to_detect(1.0, 1.0) == 16
    assert days_to_detect(0, 1) > 1000
