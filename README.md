<div align="center">

# gtm-brain

### Signal-based outbound that watches the market, decides who is worth a message, and writes the opener for you. It drafts. It never sends on its own.

![License: MIT](https://img.shields.io/badge/license-MIT-black.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![Powered by GLM-5.2](https://img.shields.io/badge/powered%20by-GLM%E2%80%915.2-orange.svg)
![Runs free too](https://img.shields.io/badge/also%20runs-free-brightgreen.svg)
![Safe by default](https://img.shields.io/badge/safe-drafts%20only-success.svg)

**Runs on [GLM-5.2](https://z.ai). This is the free, run-it-yourself version.**
**The powerful, fully managed one is [max](https://yourmax.ai).**

</div>

---

Most "AI SDR" tools are stateless. They send. A brain is different. It is defined by what it **remembers**, what it **learns**, and whether it can **prove** its own judgment is any good, not by how fast it can email.

This is the free version of the outbound brain we run at Sortlist. Clone it, point it at your own tools, and run the whole loop on GLM-5.2 (or a free model) in an afternoon. When you want the version with buyer-side demand data built in, run at scale for you, that is [max](https://yourmax.ai).

```
For humans: UX. For agencies: API. For agents: CLI.
The brain is the agent layer. You don't click it. You run it.
```

## Contents

1. [How it thinks](#how-it-thinks)
2. [Prerequisites](#prerequisites)
3. [Install and run, step by step](#install-and-run-step-by-step)
4. [Command reference](#command-reference)
5. [Choose your brain (GLM-5.2 first)](#choose-your-brain-glm-52-first)
6. [Running GLM-5.2 for free](#running-glm-52-for-free)
7. [Free vs max](#free-vs-max)
8. [Configuration](#configuration)
9. [Wiring the real adapters](#wiring-the-real-adapters)
10. [Verifying the brain](#verifying-the-brain)
11. [Troubleshooting](#troubleshooting)
12. [Who built this](#who-built-this)

---

## How it thinks

```mermaid
flowchart TD
    IN["signals in<br/>demand · funding · job · company · social"] --> SENSE
    SENSE["1 · SENSE<br/>start from movement,<br/>not a bought list"] --> REMEMBER["2 · REMEMBER<br/>one record per account,<br/>full history"]
    REMEMBER --> JUDGE["3 · JUDGE (GLM-5.2)<br/>score · why-now · play"]
    JUDGE -->|"says no to most"| SILENCE["silence<br/>(most of the market)"]
    JUDGE -->|"acts on the few"| ACT["4 · ACT (GLM-5.2)<br/>draft that quotes the trigger,<br/>never 'Hi {{firstName}}'"]
    ACT --> DELIVER["delivery (Overloop AI)<br/>email + LinkedIn · dry-run first"]
    DELIVER --> LEARN["5 · LEARN<br/>log outcomes,<br/>re-weight what converts"]
    LEARN --> VERIFY["6 · VERIFY<br/>grade the judge,<br/>block a send it can't justify"]
    VERIFY -.->|"gates"| JUDGE
```

| Organ | Module | What it does |
|---|---|---|
| **1 · Sense** | `brain/sense.py` | Pulls signals from an adapter into the five buckets. Movement, not a static list. |
| **2 · Remember** | `brain/memory.py` | Local SQLite. One row per account, full history of signals, touches, outcomes. |
| **3 · Judge** | `brain/judge.py` | Asks GLM-5.2 to score the account and pick the play, using the signal **and** the memory. Saying no is most of the job. |
| **4 · Act** | `brain/act.py` | Drafts an opener that quotes the trigger back, then hands it to a delivery adapter. |
| **5 · Learn** | `brain/loop.py` | Logs outcomes, keeps the prompt and bucket weights that convert. |
| **6 · Verify** | `brain/verify.py` | Grades the judge against a golden set and real wins. Blocks a live send it cannot justify. |

---

## Prerequisites

You need three things. About ten minutes.

| | What | Check / get it |
|---|---|---|
| 1 | **Python 3.10 or newer** | `python3 --version` |
| 2 | **git** (or just the zip you were sent) | `git --version` |
| 3 | **A brain (an API key)** | A [GLM-5.2 key from Z.ai](https://z.ai/manage-apikey/apikey-list) is the recommended path. You can also run free, see [step 5](#step-5--add-your-brain-glm-52). The offline demo in steps 1-4 needs no key at all. |

---

## Install and run, step by step

### Step 1 - Get the code

**With git:**
```bash
git clone https://github.com/nifinet/gtm-brain-v2.git
cd gtm-brain-v2
```

**Or from the zip:** unzip the folder you were sent, then `cd gtm-brain`.

### Step 2 - Create a virtual environment

This keeps the dependencies out of your system Python.

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

> You should now see `(.venv)` at the start of your shell prompt.

### Step 3 - Install dependencies

```bash
pip install -r requirements.txt
```

> Three small packages: `anthropic`, `pyyaml`, `python-dotenv`. No build step, nothing heavy.

### Step 4 - First run, no key needed

Prove the whole loop works before you spend a cent or wire anything.

```bash
python eval.py --offline     # grade the judge against the golden set
python run.py --offline      # run the full loop on sample signals
```

> **What you should see:** the eval gate prints `PASS`, then `run.py` ranks a handful of sample accounts, drafts an opener for the hot ones, and prints `DRAFT (dry run, nothing queued)`. It sends nothing. This is the entire system running on a built-in fallback brain, for free, with zero risk.

### Step 5 - Add your brain (GLM-5.2)

Now give it a real brain so the judging and the drafts are good.

```bash
cp .env.example .env
```

Open `.env`. The GLM-5.2 block is already the default. Get a key at [z.ai/manage-apikey](https://z.ai/manage-apikey/apikey-list) and paste it:

```bash
ANTHROPIC_BASE_URL=https://api.z.ai/api/anthropic
ANTHROPIC_AUTH_TOKEN=your_key_here      # <- paste your Z.ai key
GTM_BRAIN_MODEL=glm-5.2                  # or glm-5.2[1m] for the 1M-token window
```

> Use `ANTHROPIC_AUTH_TOKEN`, not `ANTHROPIC_API_KEY`. Z.ai authenticates with a bearer token. This is the single most common setup mistake.

Want it free instead? See [Running GLM-5.2 for free](#running-glm-52-for-free).

### Step 6 - Run it for real

```bash
python run.py
```

> **What you should see:** the same loop as step 4, but now GLM-5.2 is writing the why-now lines and the openers, and they read like a human wrote them off the actual trigger. Still dry-run. Still sends nothing.

### Step 7 - Make it yours

Tell the brain who you sell to and what to watch. These are plain files.

- `config/icp.yaml` - who a good-fit account looks like.
- `config/signals.yaml` - which signal buckets you watch and their starting weights.
- `prompts/judge.md` and `prompts/draft.md` - the reasoning and the voice.

Re-run `python run.py` after any edit and watch the rankings change.

### Step 8 - Go live (when you mean it)

By default the delivery adapter only prints. To actually send, you pass `--live`, and even then a send is blocked if the eval gate fails.

```bash
python eval.py              # must pass before a live send is allowed
python run.py --live        # sends via your delivery adapter (see step 9 wiring)
```

> Read ten drafts back to back first. `--live` is a deliberate choice, never the default.

### Step 9 - Put it on a schedule

The whole loop is one command, so one cron line runs it before you wake up.

```bash
# every morning at 8, sense + judge + draft, send nothing
0 8 * * *  cd ~/gtm-brain && . .venv/bin/activate && python run.py >> run.log 2>&1
```

---

## Command reference

```bash
python run.py [flags]
```

| Flag | What it does |
|---|---|
| *(none)* | Sense, judge, draft, remember. Sends nothing (dry run). |
| `--offline` | No API calls at all. Heuristic judge + template drafts. No key needed. |
| `--live` | Actually send via the delivery adapter. Blocked if the eval gate fails. |
| `--limit N` | Only act on the N hottest accounts this run. |
| `--no-gate` | Send live even if the eval gate fails. Override the safety check. Use with care. |

```bash
python eval.py [--offline]
```

Runs the eval gate on its own. Exits nonzero on failure, so CI or a pre-send hook can block a bad deploy. `--offline` forces the heuristic judge, no key needed.

---

## Choose your brain (GLM-5.2 first)

The brain talks to the model through the Anthropic Messages API, so it runs on GLM-5.2, Claude, or any Anthropic-compatible endpoint with **no code change, only env**. All wiring lives in one file, `brain/llm.py`.

| Goal | Set in `.env` |
|---|---|
| **GLM-5.2 (recommended)** | `ANTHROPIC_BASE_URL=https://api.z.ai/api/anthropic` + `ANTHROPIC_AUTH_TOKEN=<key>` + `GTM_BRAIN_MODEL=glm-5.2` |
| **Free, same endpoint** | as above, but `GTM_BRAIN_MODEL=glm-4.7-flash` |
| **Free + private (local)** | local Ollama behind a LiteLLM proxy, `ANTHROPIC_BASE_URL=http://localhost:4000` |
| **Claude** | `ANTHROPIC_API_KEY=<key>` + `GTM_BRAIN_MODEL=claude-sonnet-4-6` (no base URL) |

GLM-5.2 is the hero for a reason: strong judgment and drafting, a 1M-token context option (`glm-5.2[1m]`), and at this repo's scale it runs a few dollars a month. Judgment runs deterministic (`temperature=0`); drafting gets a little room (`0.3`).

---

## Running GLM-5.2 for free

The internet mostly talks about the paid GLM-5.2 API because there is no permanent free hosted tier for it. There are still real free paths, with honest trade-offs:

| Path | Cost | Reality |
|---|---|---|
| **Self-host the open weights** (vLLM, SGLang, llama.cpp) | $0 per token | GLM-5.2 is 753B params. The 2-bit quant is ~239 GB and needs 256 GB+ RAM (a 256GB Mac Studio or a 4x RTX 3090 rig). Real, but not a laptop. The weights are MIT-licensed. |
| **Time-limited / bundled free** | $0 for a while | A limited Hugging Face Inference window (closes), Devin Pro bundles it, Z.ai's ZCODE CLI free token quota, OpenRouter signup credits. |
| **GLM-4.7-Flash** (free hosted) | $0 | Not GLM-5.2, but a free, hosted, Anthropic-compatible model from the same family. One-line model swap, same code. The practical $0-on-a-laptop path. |
| **Local Ollama, small model** | $0 | Fully private, runs on a normal machine. Lower quality than GLM-5.2 but the loop runs. |

**Bottom line:** to run GLM-5.2 itself for free you need serious hardware or a temporary window. To run *this brain* for free on any machine, use GLM-4.7-Flash or a local model. The code does not change, only the model name.

---

## Free vs max

The repo gives you the method. [max](https://yourmax.ai) gives you the one input you cannot scrape, and runs the whole thing for you.

| | **This repo** (free, you run it) | **[max](https://yourmax.ai)** (powerful, fully managed) |
|---|---|---|
| **Brain** | GLM-5.2 with your key, free GLM-4.7-Flash, or local Ollama | top models, tuned, hosted |
| **Signals** | public job boards, HN hiring, funding news | the above **plus Sortlist buyer-side demand**: the company searching for what you do, this week, before they tell anyone |
| **Delivery** | your inbox or your own sequencer | [Overloop AI](https://overloop.com) multichannel (email + LinkedIn) at scale |
| **Memory + learning** | local SQLite | managed, across your team |
| **Setup** | clone it, an afternoon | talk to an agent, it runs |
| **Cost** | $0 to a few dollars a month | paid |

Buyer-side demand is the one input free can never give you, because it is not on the public web. It is what Sortlist has watched for ten years. If the free version is enough for you, use the free version.

---

## Configuration

Four config files and two prompts. Plain text, edit without touching Python.

- `config/icp.yaml` - who matters. Vague ICP in, vague scoring out.
- `config/signals.yaml` - which buckets you watch and their starting weights (the learn loop adjusts these).
- `config/sequences.yaml` - the intent per play (first touch, follow-up, nurture).
- `config/evals.yaml` - the gating thresholds for the eval gate.
- `prompts/judge.md` - what the judgment layer thinks with. The moat.
- `prompts/draft.md` - what the drafting layer writes with. The voice.

---

## Wiring the real adapters

The repo ships with stubs that run on day one. To go live, replace two files.

- `adapters/signals_stub.py` → your signal source. The contract is `fetch() -> list[Signal]`. There is a real, no-auth `GreenhouseSignals` adapter in there already that reads public Greenhouse job boards, so "free signals" is a working example, not a claim. Point the `demand` bucket at Sortlist for buyer-side intent.
- `adapters/delivery_stub.py` → your outbound engine. The contract is `send(draft, dry_run) -> send_id`. Overloop AI, email, a sequencer, your call.

Nothing else changes. The brain does not care where signals come from or how a message goes out. That separation is the point.

---

## Verifying the brain

A brain that cannot test its own judgment is a confident guesser. `eval.py` runs the judge over a labelled golden set (`evals/fixtures.yaml`) and fails if it cannot reproduce it. Once you log real outcomes, it also checks **calibration** (does a high score actually win more?) and **ICP drift** (is real revenue coming from accounts the judge scored cold?). A judge that fails the thresholds in `config/evals.yaml` does not get to send.

**Run the test suite** (no extra dependency, pure stdlib):

```bash
python -m tests.test_brain      # 7 tests: bucket contract, memory join, learn loop, the verify gate
```

**Close the loop so it actually learns.** Calibration and ICP drift stay "insufficient data" until you feed outcomes back. When a reply, meeting, or bounce comes in (by hand or from a delivery webhook), record it:

```python
from brain.memory import Memory
from brain import loop

memory = Memory("gtm_brain.db")
loop.record_result(memory, account="apexnorth.agency", touch_id=42, result="replied")
# results: replied | meeting | bounced | no_reply  ->  bucket weights and the
# winning prompt variant re-weight on the next run, and the eval gate sharpens
# against real wins instead of just the golden set.
```

Without this step the brain still senses, judges, and drafts every run — it just won't get smarter. One webhook into `record_result` is what turns it from a script into a brain.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `No model credential found - running offline` | You have no key set. Paste one into `.env` (GLM-5.2 block), or run `--offline` on purpose. |
| Drafts read oddly / robotic | You are on the offline heuristic. Add a key so GLM-5.2 writes them. |
| `401` / auth error | Use `ANTHROPIC_AUTH_TOKEN` (not `ANTHROPIC_API_KEY`) for Z.ai, and check the key is pasted with no extra spaces. |
| Model not found | Check `GTM_BRAIN_MODEL` spelling: `glm-5.2`, `glm-5.2[1m]`, or `glm-4.7-flash`. |
| Changes to `.env` did nothing | The file is read at startup. Restart the run (and your shell if you exported vars). |
| `pip install` fails | Confirm Python 3.10+ and that the `.venv` is activated. |

---

## Who built this

[Nicolas Finet](https://be.linkedin.com/in/nifinet), co-founder and CEO of [Sortlist](https://www.sortlist.com). Four of us started Sortlist in Brussels in 2014; it now runs 4,000+ paying agencies and is on its way to $10M ARR. Sortlist owns [Overloop AI](https://overloop.com), the outbound engine, and builds [max](https://yourmax.ai), our AI growth agent. I have run signal-based outbound on the marketplace for ten years.

I like to build. This is the free version of what we actually run, put together so you can clone it and see the whole motion for yourself, on free tools, in an afternoon. The full version is [max](https://yourmax.ai).

## Contributing

Found a bug, a weak prompt, or a signal source worth adding? Open an issue or send a PR. I read them and merge the good ones. This gets sharper when the people running it push back on it.

## License

MIT. Clone it, fork it, make it yours.
