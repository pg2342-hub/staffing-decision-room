"""The page's JavaScript model must give the same numbers as the Python model."""
import json, os, subprocess, sys, random
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from model import week_waits


def test_js_matches_python():
    rng = random.Random(3)
    wc = [[rng.uniform(0, 60) for _ in range(24)] for _ in range(7)]
    sched = [[0 if 1 <= h <= 6 else rng.uniform(2, 12) for h in range(24)] for _ in range(7)]
    py = week_waits(wc, sched, 6.0)
    js = subprocess.run(["node", "-e", f"const m=require('{os.path.join(HERE, '..', 'docs', 'model.js')}');"
                         f"console.log(JSON.stringify(m.weekWaits({json.dumps(wc)},{json.dumps(sched)},6)))"],
                        capture_output=True, text=True, check=True).stdout
    js = json.loads(js)
    for d in range(7):
        for h in range(24):
            assert abs(py[d][h] - js[d][h]) < 1e-6, (d, h, py[d][h], js[d][h])
