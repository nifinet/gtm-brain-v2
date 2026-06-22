#!/usr/bin/env python3
"""Run the eval gate on its own.

Judges the golden set (evals/fixtures.yaml), then, if memory holds outcomes,
grades calibration and ICP drift. Exits nonzero when the gate fails, so CI or a
pre-send hook can block a deploy on a judge that cannot pass its own fixtures or
that real data has proven miscalibrated.

    python eval.py            # uses the configured model if a key is set, else heuristic
    python eval.py --offline  # force the heuristic judge, no key needed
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
from brain import verify
from brain.llm import have_key


def load_config(name: str) -> dict:
    path = os.path.join(os.path.dirname(__file__), "config", name)
    with open(path) as f:
        return yaml.safe_load(f) or {}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the GTM brain eval gate.")
    ap.add_argument("--offline", action="store_true",
                    help="force the heuristic judge, no API key needed")
    args = ap.parse_args()

    offline = args.offline or not have_key()
    if offline and not args.offline:
        print("No model credential found (ANTHROPIC_API_KEY for Claude, or "
              "ANTHROPIC_AUTH_TOKEN for GLM-5.2).\nRunning the eval with the "
              "offline heuristic judge (online-only fixtures are skipped).\n")

    icp = load_config("icp.yaml")
    signal_cfg = load_config("signals.yaml")
    evals_cfg = load_config("evals.yaml")

    memory = Memory(os.environ.get("GTM_BRAIN_DB", "gtm_brain.db"))
    g = verify.gate(icp, signal_cfg, evals_cfg, memory=memory,
                    offline=offline, run_fixtures=True)
    print(verify.report(g))
    memory.close()
    return 0 if g["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
