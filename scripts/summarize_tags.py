"""Combine the two independent tagging passes into each team's request mix.

Usage: python3 scripts/summarize_tags.py tagging/samples.jsonl data/tags_a.jsonl data/tags_b.jsonl
Writes data/request_mix.json. A message counts as "agent alone" only when both passes said so.
"""
import json, sys
from collections import Counter, defaultdict

samples = {str(json.loads(l)["tweet_id"]): json.loads(l)["brand"] for l in open(sys.argv[1])}
A = {r["id"]: r for r in map(json.loads, open(sys.argv[2]))}
B = {r["id"]: r for r in map(json.loads, open(sys.argv[3]))}
teams = defaultdict(list)
for tid, brand in samples.items():
    if tid in A and tid in B:
        teams[brand].append((A[tid], B[tid]))
out = {}
for brand, pairs in teams.items():
    n = len(pairs)
    agree = sum(a["ai_scope"] == b["ai_scope"] and a["request_type"] == b["request_type"] for a, b in pairs) / n
    scope = Counter(a["ai_scope"] if a["ai_scope"] == b["ai_scope"] else "disagree" for a, b in pairs)
    types = Counter(a["request_type"] for a, _ in pairs)
    full_by_type = Counter(a["request_type"] for a, b in pairs if a["ai_scope"] == b["ai_scope"] == "full")
    out[brand] = {
        "n": n, "agreement": round(agree, 3),
        "scope_agreement": round(sum(a["ai_scope"] == b["ai_scope"] for a, b in pairs) / n, 3),
        "type_agreement": round(sum(a["request_type"] == b["request_type"] for a, b in pairs) / n, 3),
        "scope": {k: round(scope[k] / n, 3) for k in ["full", "assist", "human", "disagree"]},
        "types": {k: round(v / n, 3) for k, v in types.most_common()},
        "full_by_type": {k: round(v / n, 3) for k, v in full_by_type.most_common()},
    }
    print(brand, n, out[brand]["scope"], "agree", out[brand]["agreement"])
json.dump(out, open("data/request_mix.json", "w"), indent=1)
