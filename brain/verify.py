"""Organ 6 - VERIFY.

The layer the first version skipped: the brain grading its own foundation, not
just its surface. The learn loop (organ 5) tunes bucket weights and the prompt
variant on top of the judge. It never asks the harder question underneath. Is
the judge's score actually predicting wins, and is the ICP catching the accounts
that convert? A wrong ICP or a miscalibrated judge propagates through every
account unchecked, and the loop happily optimizes on top of it.

VERIFY closes that gap. It does three things:

  1. eval_judge      run the judge against a labelled golden set
                     (evals/fixtures.yaml) and check its plays and score bands
                     match what a careful human expects. This is the eval gate:
                     offline, deterministic, runnable in CI before you send.
  2. judge_calibration  join real outcomes back to the score the judge gave at
                     decision time. A calibrated judge wins more in its hot band
                     than its cold band. If it does not, the score is noise.
  3. icp_drift       measure how much of your real revenue came from accounts the
                     judge scored cool or cold. A high share means the ICP net has
                     a hole: harvest those accounts back into config/icp.yaml.

Step 1 runs from day one with no data. Steps 2 and 3 need outcomes in memory, the
same ground truth the learn loop already collects. Nothing here calls a vendor;
the only model calls are the judge itself during eval_judge (skipped offline).
"""

import os
from collections import Counter

import yaml

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_BANDS = [[80, 100, "hot"], [50, 79, "warm"], [20, 49, "cool"], [0, 19, "cold"]]


# --- loading ----------------------------------------------------------------

def load_evals_cfg() -> dict:
    path = os.path.join(_ROOT, "config", "evals.yaml")
    try:
        with open(path) as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def load_fixtures() -> list:
    path = os.path.join(_ROOT, "evals", "fixtures.yaml")
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    return data.get("cases", [])


# --- 1. judge eval against the golden set -----------------------------------

def eval_judge(cases: list, icp: dict, signal_cfg: dict, evals_cfg: dict,
               offline: bool = False) -> list:
    """Run the judge over the golden set. Returns one result dict per case."""
    from .memory import Memory
    from .judge import judge as run_judge
    from .models import Signal
    import time

    results = []
    for case in cases:
        name = case.get("name", case.get("account", "?"))
        if case.get("online_only") and offline:
            results.append({"name": name, "skipped": "online_only"})
            continue

        mem = Memory(":memory:")
        rtd = case.get("recent_touch_days")
        if rtd is not None:
            # seed a past touch so last_touch_age_days fires the cool-off rule
            mem.db.execute(
                "INSERT INTO touches(account,contact,play,subject,body,"
                "prompt_variant,sent_at,send_id,score,bucket) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (case["account"], "", "first_touch", "", "", "v1",
                 time.time() - rtd * 86400, "seed", 0, ""))
            mem.db.commit()

        sigs = [Signal(account=case["account"], bucket=s["bucket"],
                       summary=s["summary"], contact=s.get("contact", "")).validate()
                for s in case["signals"]]
        verdict = run_judge(case["account"], sigs, icp, mem, offline=offline)
        mem.close()

        expect = case.get("expect_play", [])
        expect = expect if isinstance(expect, list) else [expect]
        play_ok = verdict.play in expect

        band_ok = True
        smin, smax = case.get("score_min"), case.get("score_max")
        if smin is not None and verdict.score < smin:
            band_ok = False
        if smax is not None and verdict.score > smax:
            band_ok = False

        results.append({
            "name": name, "ok": play_ok and band_ok,
            "play_ok": play_ok, "band_ok": band_ok,
            "got_score": verdict.score, "got_play": verdict.play,
            "expect_play": expect, "score_min": smin, "score_max": smax,
        })
    return results


# --- 2. is the judge's score worth anything? --------------------------------

def judge_calibration(memory, evals_cfg: dict) -> dict:
    """Join outcomes back to the score the judge gave. A calibrated judge wins
    more in its hot band than its cold band."""
    bands = evals_cfg.get("score_bands", DEFAULT_BANDS)
    warm_floor = evals_cfg.get("warm_floor", 50)
    min_sample = evals_cfg.get("min_calibration_sample", 12)
    min_lift = evals_cfg.get("min_calibration_lift", 0.10)

    rows = memory.score_outcomes()
    if len(rows) < min_sample:
        return {"status": "insufficient_data", "samples": len(rows), "need": min_sample}

    per_band = []
    for lo, hi, label in bands:
        sub = [r for r in rows if lo <= r["score"] <= hi]
        wins = sum(1 for r in sub if r["won"])
        per_band.append({"band": label, "lo": lo, "hi": hi, "total": len(sub),
                         "wins": wins, "win_rate": (wins / len(sub)) if sub else None})

    top = [r for r in rows if r["score"] >= warm_floor]
    bottom = [r for r in rows if r["score"] < warm_floor]
    top_wr = (sum(r["won"] for r in top) / len(top)) if top else 0.0
    bot_wr = (sum(r["won"] for r in bottom) / len(bottom)) if bottom else 0.0
    lift = round(top_wr - bot_wr, 3)

    return {"status": "ok", "samples": len(rows), "bands": per_band,
            "top_win_rate": round(top_wr, 3), "bottom_win_rate": round(bot_wr, 3),
            "lift": lift, "min_lift": min_lift, "calibrated": lift >= min_lift}


# --- 3. is the ICP catching the accounts that actually convert? -------------

def icp_drift(memory, signal_cfg: dict, evals_cfg: dict) -> dict:
    """Share of real wins that came from accounts the judge scored below
    warm_floor. High share means the ICP (or the judge) is missing real buyers."""
    warm_floor = evals_cfg.get("warm_floor", 50)
    min_sample = evals_cfg.get("min_drift_sample", 8)
    max_share = evals_cfg.get("max_cold_win_share", 0.30)

    wins = [r for r in memory.score_outcomes() if r["won"]]
    if len(wins) < min_sample:
        return {"status": "insufficient_data", "wins": len(wins), "need": min_sample}

    cold_wins = [r for r in wins if r["score"] < warm_floor]
    share = round(len(cold_wins) / len(wins), 3)
    buckets = dict(Counter(r["bucket"] or "?" for r in cold_wins))

    return {"status": "ok", "wins": len(wins), "cold_wins": len(cold_wins),
            "cold_win_share": share, "max_cold_win_share": max_share,
            "drift": share > max_share, "cold_win_buckets": buckets}


# --- the gate ---------------------------------------------------------------

def gate(icp: dict, signal_cfg: dict, evals_cfg: dict, memory=None,
         offline: bool = False, run_fixtures: bool = True) -> dict:
    """One verdict for the whole foundation. The judge must reproduce the golden
    set, and if there is enough live data it must also be calibrated. Returns a
    dict; `ok` is what blocks a live send in run.py."""
    fixture_acc = None
    fixture_ok = True
    ev = []
    if run_fixtures:
        ev = eval_judge(load_fixtures(), icp, signal_cfg, evals_cfg, offline=offline)
        scored = [r for r in ev if not r.get("skipped")]
        fixture_acc = (sum(1 for r in scored if r["ok"]) / len(scored)) if scored else 0.0
        fixture_ok = fixture_acc >= evals_cfg.get("min_fixture_accuracy", 0.8)

    calibration = drift = None
    if memory is not None:
        calibration = judge_calibration(memory, evals_cfg)
        drift = icp_drift(memory, signal_cfg, evals_cfg)

    # a judge proven miscalibrated against real data blocks the gate. "not enough
    # data yet" never blocks: you cannot fail a test you have no ground truth for.
    cal_blocks = bool(calibration and calibration.get("status") == "ok"
                      and not calibration.get("calibrated"))

    return {"ok": fixture_ok and not cal_blocks,
            "fixture_accuracy": fixture_acc,
            "min_fixture_accuracy": evals_cfg.get("min_fixture_accuracy", 0.8),
            "fixture_ok": fixture_ok, "ran_fixtures": run_fixtures, "eval": ev,
            "calibration": calibration, "drift": drift, "calibration_blocks": cal_blocks}


def report(g: dict) -> str:
    """One-glance read of whether the foundation holds. Counterpart to loop.report,
    which grades the surface."""
    lines = ["verification (the brain grading its own foundation):"]

    if not g.get("ran_fixtures"):
        lines.append("  judge eval     skipped (run with --offline or --live to grade the golden set)")
    else:
        acc = g["fixture_accuracy"] or 0.0
        verdict = "PASS" if g["fixture_ok"] else "FAIL"
        lines.append(f"  judge eval     {round(acc * 100)}% of golden cases pass "
                     f"(gate needs {round(g['min_fixture_accuracy'] * 100)}%)  -> {verdict}")
        for r in g["eval"]:
            if r.get("skipped"):
                lines.append(f"    --   {r['name']:<24} skipped ({r['skipped']})")
                continue
            mark = "ok  " if r["ok"] else "MISS"
            lines.append(f"    {mark} {r['name']:<24} score={r['got_score']:>3} "
                         f"play={r['got_play']:<11} expect={'/'.join(r['expect_play'])}")

    cal = g.get("calibration")
    if cal is not None:
        if cal["status"] != "ok":
            lines.append(f"  calibration    insufficient data "
                         f"({cal['samples']}/{cal['need']} outcomes logged)")
        else:
            verdict = "CALIBRATED" if cal["calibrated"] else "MISCALIBRATED"
            lines.append(f"  calibration    hot/warm win {round(cal['top_win_rate'] * 100)}% "
                         f"vs cool/cold {round(cal['bottom_win_rate'] * 100)}% "
                         f"(lift {cal['lift']:+}, needs +{cal['min_lift']})  -> {verdict}")
            for b in cal["bands"]:
                if b["total"]:
                    lines.append(f"    {b['band']:<5} {b['lo']:>3}-{b['hi']:<3}  "
                                 f"{b['wins']}/{b['total']} win ({round(b['win_rate'] * 100)}%)")

    drift = g.get("drift")
    if drift is not None:
        if drift["status"] != "ok":
            lines.append(f"  icp drift      insufficient wins "
                         f"({drift['wins']}/{drift['need']} logged)")
        else:
            verdict = "DRIFT" if drift["drift"] else "ok"
            lines.append(f"  icp drift      {round(drift['cold_win_share'] * 100)}% of wins came "
                         f"from accounts judged cool/cold "
                         f"(limit {round(drift['max_cold_win_share'] * 100)}%)  -> {verdict}")
            if drift["drift"]:
                lines.append(f"    the ICP net has a hole. winning cool/cold buckets: "
                             f"{drift['cold_win_buckets']}.")
                lines.append("    harvest these accounts into config/icp.yaml, then re-run the judge eval.")

    lines.append(f"  gate           {'PASS' if g['ok'] else 'FAIL'}")
    return "\n".join(lines)
