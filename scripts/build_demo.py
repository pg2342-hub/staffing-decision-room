"""Inlines the model, scenario engine, data and checked memos into docs/index.html.

    python scripts/build_demo.py
"""
import json
import pathlib

root = pathlib.Path(__file__).resolve().parent.parent
docs = root / "docs"
html = (docs / "template.html").read_text()
memos = json.loads((root / "data" / "memos.json").read_text())
for key, value in {
    "/*MODEL*/": (docs / "model.js").read_text(),
    "/*SCENARIO*/": (docs / "scenario.js").read_text(),
    "/*DATA*/": (docs / "data.json").read_text(),
    "/*MEMOS*/": json.dumps(memos),
}.items():
    assert key in html, key
    html = html.replace(key, value)
(docs / "index.html").write_text(html)
print("docs/index.html", len(html), "bytes")
