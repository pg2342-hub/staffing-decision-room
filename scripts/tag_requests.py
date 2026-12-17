"""Tag first-contact support messages by request type and by how much an AI agent could do.

Runs through the Message Batches API (50% price) with a cached system prompt.
Usage:
  python3 scripts/tag_requests.py submit <samples.jsonl> <run_name>   # writes data/batch_<run>.txt
  python3 scripts/tag_requests.py collect <run_name>                  # writes data/tags_<run>.jsonl
"""
import json, sys, time
import anthropic
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

MODEL = "claude-opus-5-5"
PER_REQUEST = 25
TYPES = ["order_or_delivery_status", "refund_return_or_cancel", "account_access", "billing_or_payment",
         "service_outage_or_bug", "how_to_or_product_question", "complaint_without_a_request", "other_or_unclear"]

SYSTEM = """You sort first-contact customer support messages for a support operations team that is deciding how much work an AI agent can take off human agents.

Each message is the first public message a customer sent to a company's support account. Customer handles are anonymized numbers; brand handles may appear.

For each message return:
- request_type: exactly one of """ + ", ".join(TYPES) + """.
- ai_scope: one of
  "full": an AI agent with ordinary support tools (look up an order or account status, explain a policy, give how-to steps, collect details and open a ticket) could resolve it end to end without a person.
  "assist": an AI agent could gather details and prepare the answer, but a person must take or approve the action (issue a refund or credit outside a fixed policy, change account ownership, fix a bug, make an exception).
  "human": needs a person from the start (angry or sensitive situations, safety or legal issues, complaints that need judgment, or the message is too unclear to act on).
- reason: at most 12 words.

Judge from the message only. Do not guess facts the message does not give. When torn between two scopes, pick the one that needs more human involvement."""

SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "request_type": {"type": "string", "enum": TYPES},
            "ai_scope": {"type": "string", "enum": ["full", "assist", "human"]},
            "reason": {"type": "string"},
        },
        "required": ["id", "request_type", "ai_scope", "reason"],
        "additionalProperties": False}}},
    "required": ["items"],
    "additionalProperties": False,
}


def submit(samples_path, run):
    rows = [json.loads(l) for l in open(samples_path)]
    client = anthropic.Anthropic()
    reqs = []
    for i in range(0, len(rows), PER_REQUEST):
        chunk = rows[i:i + PER_REQUEST]
        body = "\n".join(json.dumps({"id": str(r["tweet_id"]), "text": r["text"]}) for r in chunk)
        reqs.append(Request(
            custom_id=f"{run}-{i // PER_REQUEST:04d}",
            params=MessageCreateParamsNonStreaming(
                model=MODEL, max_tokens=16000,
                system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": f"Tag these {len(chunk)} messages. Return one item per id.\n{body}"}],
            )))
    import os, datetime
    os.makedirs("data", exist_ok=True)
    reuse = os.environ.get(f"REUSE_BATCH_{run.upper()}")
    if reuse:  # a batch for this run was already submitted; collect it instead of paying twice
        open(f"data/batch_{run}.txt", "w").write(reuse)
        print("reusing", reuse)
        return
    batch = client.messages.batches.create(requests=reqs)
    open(f"data/batch_{run}.txt", "w").write(batch.id)
    print("submitted", batch.id, len(reqs), "requests,", len(rows), "messages")


def collect(run):
    client = anthropic.Anthropic()
    bid = open(f"data/batch_{run}.txt").read().strip()
    while client.messages.batches.retrieve(bid).processing_status != "ended":
        time.sleep(30)
    out, usage, bad = [], {"in": 0, "out": 0, "cache_read": 0, "cache_write": 0}, []
    for res in client.messages.batches.results(bid):
        if res.result.type != "succeeded":
            bad.append(res.custom_id)
            continue
        msg = res.result.message
        u = msg.usage
        usage["in"] += u.input_tokens; usage["out"] += u.output_tokens
        usage["cache_read"] += u.cache_read_input_tokens or 0; usage["cache_write"] += u.cache_creation_input_tokens or 0
        if msg.stop_reason != "end_turn":
            bad.append(res.custom_id)
            continue
        text = next(b.text for b in msg.content if b.type == "text")
        out.extend(json.loads(text)["items"])
    with open(f"data/tags_{run}.jsonl", "w") as f:
        for it in out:
            f.write(json.dumps(it) + "\n")
    # batch price is half of $4 / $20 per million; cache reads $0.20 -> $0.10
    cost = (usage["in"] * 2 + usage["cache_write"] * 2.5 + usage["cache_read"] * 0.1 + usage["out"] * 10) / 1e6
    json.dump({"batch": bid, "tagged": len(out), "failed_requests": bad, "usage": usage, "cost_usd_est": round(cost, 2)},
              open(f"data/tags_{run}_meta.json", "w"), indent=1)
    print("collected", len(out), "failed", bad, "cost ~$", round(cost, 2))


def latest():
    """Print recent batches (id, created, total requests) so an orphaned run can be reused."""
    client = anthropic.Anthropic()
    for b in client.messages.batches.list(limit=5):
        c = b.request_counts
        print(b.id, b.created_at, b.processing_status, c.processing + c.succeeded + c.errored + c.canceled + c.expired)


if __name__ == "__main__":
    if sys.argv[1] == "latest":
        latest(); sys.exit()
    {"submit": lambda: submit(sys.argv[2], sys.argv[3]), "collect": lambda: collect(sys.argv[2])}[sys.argv[1]]()
