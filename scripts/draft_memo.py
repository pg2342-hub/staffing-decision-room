"""Drafts the one-site test memo for each team from data/memo_inputs.json, then checks every number.

Claude writes the memo only from the facts it is given. Code then pulls every number out of the
memo and refuses any that is not in those facts. A memo that fails gets one retry with the bad
numbers named; a memo that fails twice is not written.

    python scripts/draft_memo.py data/memo_inputs.json data/memos.json
"""
import json
import re
import sys

import anthropic

MODEL = "claude-opus-5-5"

SYSTEM = """You write a one-page decision memo for a support leader about one staffing change, to be tested at one site before rolling out.

You get the numbers from a queue model built on that team's real contact history. Use only those numbers, written exactly as given (for example "26 minutes", "79%", "18"). Do not round, convert, add, or derive new numbers. Words like "one site" or "two weeks" are fine only if a fact supports them; when in doubt, leave the number out.

Write for a busy VP of Support. Plain words, short sentences, no jargon, no hype, no dashes, no colons. Say what is uncertain. The model misses real waits by the stated typical miss, so the memo should say the test exists to check it. Agent hours are inferred, not a real schedule (see agent_hours_are); say so once, and give the handle-time sensitivity numbers in the test section. When the AI only runs off-hours, say it runs in the hours that had no one on shift before the change, and show how much of the gain comes from the schedule change alone. Do not start any sentence with So.

Fields:
- decision: two or three sentences. What to change and the main expected result.
- what_changes: what agents and the AI agent actually do differently, hour by hour in plain words. Say the total agent hours stay the same if they do.
- test: how to run it at one site, for practical_test_length, and what to measure each day. If days_to_see_overnight_gain is short, say the main gain should show within that many days. If it or the daytime slowdown check would take far longer than the test, say plainly that the test cannot prove that part statistically, and that stop rules guard it instead. share_of_contacts_ai_could_handle_alone is the share of all contacts the AI agent could resolve with no person. ai_close_rate_assumed applies to that share only, and ai_closed_share_of_all_contacts is what it closes out of all contacts; never call the 60% a share of everything it tries.
- stop_rules: two to four short rules that end the test early.
- prove_wrong: two or three results that would show the model was wrong.
- ask: one or two sentences on what to ask the VP of Support for to start. If step_two facts are given and the decision is AI only off-hours, mention AI all day as the second step once the first holds, with its numbers."""

SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string"},
        "what_changes": {"type": "string"},
        "test": {"type": "string"},
        "stop_rules": {"type": "array", "items": {"type": "string"}},
        "prove_wrong": {"type": "array", "items": {"type": "string"}},
        "ask": {"type": "string"},
    },
    "required": ["decision", "what_changes", "test", "stop_rules", "prove_wrong", "ask"],
    "additionalProperties": False,
}

NUM = re.compile(r"\d+(?:[.,]\d+)?")


def allowed_numbers(facts):
    nums = set()
    for k, v in facts.items():
        nums.update(NUM.findall(str(v)))
        nums.update(NUM.findall(k))  # e.g. "15" in the daytime slowdown key
    return {n.replace(",", "") for n in nums}


def memo_text(memo):
    parts = [memo["decision"], memo["what_changes"], memo["test"], memo["ask"], *memo["stop_rules"], *memo["prove_wrong"]]
    return "\n".join(parts)


def bad_numbers(memo, facts):
    ok = allowed_numbers(facts)
    found = {n.replace(",", "") for n in NUM.findall(memo_text(memo))}
    return sorted(found - ok)


def bad_style(memo):
    text = memo_text(memo)
    bad = [c for c in ("\u2014", "\u2013", ":") if c in text]
    if re.search(r"(^|[.!?]\s+)So\b", text):
        bad.append("sentence starting with So")
    return bad


def draft(client, facts, setting, note=None):
    msg = "Facts for this team:\n" + json.dumps(facts, indent=1) + "\n\nRecommended setting:\n" + json.dumps(setting)
    if note:
        msg += "\n\n" + note
    resp = client.messages.create(
        model=MODEL,
        max_tokens=8000,
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": msg}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("refused")
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text), resp.usage


def main(inp, outp):
    data = json.load(open(inp))
    client = anthropic.Anthropic()
    out, cost = {}, 0.0
    for team, d in data.items():
        note = None
        for attempt in (1, 2):
            memo, u = draft(client, d["facts"], d["setting"], note)
            cost += (u.input_tokens * 4 + u.output_tokens * 20) / 1e6
            bad, style = bad_numbers(memo, d["facts"]), bad_style(memo)
            print(team, "attempt", attempt, "bad numbers", bad, "style", style)
            if not bad and not style:
                out[team] = {"setting": d["setting"], "facts": d["facts"], "memo": memo, "checked": True, "attempts": attempt}
                break
            note = ("Your last draft used numbers that are not in the facts: " + ", ".join(bad) + ". " if bad else "") + \
                   ("Your last draft used dashes or colons. " if style else "") + "Write it again using only the given numbers."
        else:
            print(team, "failed the number check twice; not written")
    json.dump(out, open(outp, "w"), indent=1)
    print("written", len(out), "of", len(data), "approx cost $%.2f" % cost)
    if len(out) != len(data):
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
