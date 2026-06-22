#!/usr/bin/env python3
"""The orchestrator. Runs one pass of the brain:

    sense  ->  group by account  ->  judge  ->  act  ->  remember  ->  (learn)

Usage:
    python run.py                    # default-safe: senses, judges, drafts, sends NOTHING
    python run.py --offline          # also skip the API: heuristic judge + template drafts
    python run.py --live             # actually send via your delivery adapter (opt in)

The brain layer is fixed. To make it yours, edit the two adapters and the configs,
not this file.
"""

import argparse
import os
import sys

import yaml

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from brain.memory import Memory
from brain.sense import sense, group_by_account
from brain.judge import judge
from brain.act import act
from brain import loop, verify
from brain.llm import have_key, model_name

# --- swap these two lines to point at your real adapters --------------------
from adapters.signals_stub import SortlistSignals as SignalSource
from adapters.delivery_stub import OverloopDelivery as DeliverySink
# ----------------------------------------------------------------------------


def load_config(name: str) -> dict:
    path = os.path.join(os.path.dirname(__file__), "config", name)
    with open(path) as f:
        return yaml.safe_load(f) or {}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run one pass of the GTM brain.")
    ap.add_argument("--live", action="store_true",
                    help="actually send via the delivery adapter. off by default: "
                         "without this flag the brain drafts but sends nothing")
    ap.add_argument("--offline", action="store_true",
                    help="no API calls: heuristic judge + template drafts")
    ap.add_argument("--limit", type=int, default=0,
                    help="only act on the N hottest accounts this run (0 = no limit)")
    ap.add_argument("--no-gate", action="store_true",
                    help="send live even if the eval gate fails (override the safety check)")
    args = ap.parse_args()
    dry_run = not args.live

    print("gtm-brain  signal-based outbound that drafts, and never sends on its own.")
    print("  tip: this runs for $0 - free on GLM-4.7-Flash, or fully local and private")
    print("  on Ollama. see \"Run it for $0\" in the README. a genuinely useful thing to")
    print("  keep on a morning cron: it reads the market while you sleep, you just decide.\n")

    if not args.offline and not have_key():
        print("No model credential found - running --offline (heuristic) instead.\n"
              "Easiest real model is FREE: a GLM-4.7-Flash key from z.ai, with\n"
              "  ANTHROPIC_BASE_URL=https://api.z.ai/api/anthropic\n"
              "  ANTHROPIC_AUTH_TOKEN=<free key>   GTM_BRAIN_MODEL=glm-4.7-flash\n"
              "Or set ANTHROPIC_API_KEY for Claude. See \"Run it for $0\" in the README.\n")
        args.offline = True

    icp = load_config("icp.yaml")
    signal_cfg = load_config("signals.yaml")
    sequences = load_config("sequences.yaml")
    evals_cfg = load_config("evals.yaml")

    memory = Memory(os.environ.get("GTM_BRAIN_DB", "gtm_brain.db"))
    signals_in = SignalSource()
    delivery = DeliverySink()
    variant = loop.best_variant(memory)

    # 0. VERIFY - grade the foundation before trusting it. The judge eval runs
    # offline (free) or before a live send (safety); calibration and drift read
    # whatever outcomes are already in memory. A judge that cannot pass its own
    # golden set, or that real data has proven miscalibrated, does not get to send.
    run_fixtures = args.offline or args.live
    gate_res = verify.gate(icp, signal_cfg, evals_cfg, memory=memory,
                           offline=args.offline, run_fixtures=run_fixtures)
    if args.live and not gate_res["ok"] and not args.no_gate:
        print("EVAL GATE FAILED - refusing to send live. The judge could not pass "
              "evals/fixtures.yaml,\nor logged outcomes show it is miscalibrated. "
              "Run `python eval.py` to see why,\nfix it, or pass --no-gate to override.\n")
        dry_run = True

    # 1. SENSE
    fresh = sense(signals_in, memory)
    by_account = group_by_account(fresh)
    print(f"sensed {len(fresh)} signals across {len(by_account)} accounts "
          f"(prompt variant in use: {variant})")

    # 2. JUDGE every account
    verdicts = []
    for account, sigs in by_account.items():
        v = judge(account, sigs, icp, memory, offline=args.offline)
        verdicts.append((v, sigs))

    # rank hottest first; optionally cap how many we act on
    verdicts.sort(key=lambda x: x[0].score, reverse=True)
    if args.limit:
        verdicts = verdicts[: args.limit]

    # 3. ACT on the ones worth acting on
    acted = 0
    for v, sigs in verdicts:
        # the trigger is the heaviest signal; the contact is the best one on the
        # account, even if it came from a different signal in the cluster
        trigger = max(sigs, key=lambda s: signal_cfg.get("weights", {}).get(s.bucket, 0))
        trigger.contact = trigger.contact or next((s.contact for s in sigs if s.contact), "")
        print(f"\n[{v.score:>3}] {v.account:<18} play={v.play:<11} why_now={v.why_now}")
        touch_id = act(v, trigger, sequences, delivery, memory,
                       dry_run=dry_run, offline=args.offline,
                       prompt_variant=variant)
        if touch_id:
            acted += 1

    print(f"\nacted on {acted} of {len(verdicts)} accounts. "
          f"everything is in memory ({os.environ.get('GTM_BRAIN_DB', 'gtm_brain.db')}).")
    print("\n" + loop.report(memory))
    print("\n" + verify.report(gate_res))
    print("\nnext: feed outcomes back with loop.record_result(...) so the brain "
          "learns which buckets and which copy actually convert, and so calibration "
          "and drift sharpen against real wins.")
    memory.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
