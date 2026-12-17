# Staffing decision room

Try a staffing change on a real support team's week before anyone rolls it out, then get a one-site test plan for it.

**Live page:** https://pranavgudise.dev/staffing-decision-room/

## What it does

Pick one of three real support teams, move agent-hours between shifts, choose which request types an AI agent may close alone, and see what happens to first-response time hour by hour. Each team also has a memo for its recommended change: what to do, how to test it at one site, when to stop, and what would prove the model wrong.

## The data

The public Customer Support on Twitter corpus (about 2.8 million tweets between customers and brand support teams, mostly 2017). Three teams are used, each shown by its industry: consumer electronics (42 days), online retail (84 days) and cable and internet (42 days). Only first contacts the team answered are counted, so real demand was higher.

## How it works

1. **Queue model.** Each team's average week is replayed in five-minute steps. Agents clear contacts at the rate the team really cleared work that hour, and work left over carries into the next hour. A contact's wait is the time to clear the queue ahead of it, plus the usual random wait when there is spare capacity (Erlang C), plus its handle time. The model is checked against the real median first response for each hour: it misses by 5% for consumer electronics and about 27% for the other two.
2. **Request mix.** Claude (claude-opus-5-5, Batches API) read 500 random first contacts per team twice, independently, and tagged the request type and whether an AI agent could finish it alone, prepare it for a person, or should leave it to a person. Only contacts both passes agreed were "alone" count toward the AI lever. The two passes agreed on 76% to 83% of contacts.
3. **Recommendation.** Code searches the levers for each team. Step one stays headcount-neutral and keeps the AI agent to hours with no one on shift; it only turns the AI on all day where step one does nothing. It never accepts a worse daytime wait.
4. **Memo.** Claude drafts the memo from those numbers only. Code then pulls every number out of the memo and rejects any that is not in the results, with one retry. Test lengths come from how much the real daily waits swing.

Result for consumer electronics: moving 18 of 139 daily agent-hours into the night, with the AI agent covering only the empty hours, takes the median first response from 81 to 26 minutes and the overnight wait from 5.9 hours to 60 minutes, with no added hours.

## Run it yourself

Needs Python 3.11+ and Node. The model, scenario engine and tests need no API key.

```
python3 -m pytest tests
node scripts/memo_numbers.js
python3 scripts/build_demo.py
```

`scripts/prepare.py` rebuilds `data/profiles.json` from the corpus CSV. `scripts/tag_requests.py` and `scripts/draft_memo.py` call the Claude API and need `ANTHROPIC_API_KEY`. The per-message tags are not published because their notes quote customer messages; `data/request_mix.json` has the totals.
