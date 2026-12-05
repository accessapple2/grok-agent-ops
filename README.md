# Grok Agent Ops

A public, privacy-safe look at how a multi-agent **trading-research**
system was built on [Grok Bot](https://grok.com): a coordinator, specialist
agents, human-in-the-loop approvals, and fail-closed defaults.

This is a showcase, not a live trading stack. The code here is small,
tested, and written to illustrate the operating rules — not to place
orders or talk to a broker.

## What was built

A coordinator bot (**XO**) delegates work to specialist agents:

- **Builder** — implementation, reviews, and runbooks
- **Risk and scorecard** — grades ideas against a stored rubric
- **Research** — gathers and structures market context
- **Active trader** — proposes paper or live actions, never executes them alone

The owner stays in the loop. No orders, restarts, or deletions happen
without an explicit OK. Each OK is logged with the owner's exact words
and a declared scope. A "default if nobody answers" deadline is never
treated as approval.

## Architecture

```mermaid
flowchart TB
  Owner[Owner] -->|explicit OK, exact words logged| XO[Coordinator XO]
  Watchers[Scripts-first watchers] -->|wake only when a snapshot changes| XO
  XO --> Builder[Builder]
  XO --> Risk[Risk and scorecard]
  XO --> Research[Research]
  XO --> Trader[Active trader]
  Research --> Shadow[Shadow / paper engine]
  Shadow -->|append-only decision log| Learn[Learning loop]
  Learn -->|grade with stored prompt, model, and rubric| Holdout[Frozen holdout]
  XO --> Local[Local Qwen on a home GPU box]
  Local -->|timeout or error| Fallback[Fallback model]
  Fallback -->|both failed: stop| Closed[Fail closed]
  Trader -->|no orders without owner OK| Owner
  XO -->|archive by copy plus hash verify| Archive[Append-only archive]
```

## Operating rules

**Human in the loop.** Privileged actions wait for the owner. The
approval log is append-only. If a wording needs to be corrected, that
is a new row — earlier rows stay as they were written.

**Never delete research or decision data.** Archive by copy, then
verify with SHA-256. An existing archive file is never overwritten.
Corrections are new rows, not in-place edits.

**Fail closed.** If a required check cannot be completed, the path
stops. That includes the local-model fallback: try Qwen on a home GPU
box, try one fallback model, and if both fail, refuse to continue
rather than invent an answer.

**Scripts-first watchers.** A cheap script fetches a snapshot and
hashes it. The bot is woken only when the digest changes. The first
fetch writes a baseline and does not wake anyone. That keeps usage
low when nothing moved.

**Shadow and paper first.** A shadow engine records what it would have
done, with the inputs it saw, into an append-only decision log. Those
records feed the learning loop.

**Learning loop.** Capture the decision, join it to later outcomes,
and grade it with a stored prompt, model, and rubric. A frozen holdout
set is kept aside so later prompt or model changes can be compared
fairly.

**Local fallback.** When the cloud path is unavailable, a local Qwen
model on a home GPU box is tried, then a fallback model, then the
client fails closed.

## Code in this repository

Illustrative Python for the four patterns above:

| Module | Role |
| --- | --- |
| `src/agent_ops/watcher.py` | Hash a fetched snapshot; wake a handler only on a digest change |
| `src/agent_ops/approvals.py` | Append-only approval log with the owner's exact words |
| `src/agent_ops/archive.py` | Copy, SHA-256 verify, refuse to overwrite |
| `src/agent_ops/local_llm.py` | Local model call with fallback, timeout, and fail-closed ending |

The HTTP layer in the local-model client is injected so tests can mock
it. Nothing in this repo ships credentials or talks to a live broker.

## Run the tests

Python 3.10+ is enough:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python examples/walkthrough.py
```

## What this is not

This showcase does not include account details, host names, private
runbooks, or any live wiring. It is the design, plus a small amount of
runnable code, so the patterns can be read and tested on their own.

## License

MIT. See [LICENSE](LICENSE).
