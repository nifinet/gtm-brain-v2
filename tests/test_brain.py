"""The regression net the first version lacked.

No framework required: `python -m tests.test_brain`. pytest will also discover the
test_* functions if you have it. These lock the bucket contract, the memory join
that calibration depends on, the learn loop, and the new verify gate.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml

from brain.models import Signal, Draft
from brain.memory import Memory
from brain import loop, verify
from evals.demo import seed_demo

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _cfg(name):
    with open(os.path.join(_ROOT, "config", name)) as f:
        return yaml.safe_load(f) or {}


def test_bucket_validation():
    Signal(account="a", bucket="job", summary="x").validate()
    try:
        Signal(account="a", bucket="nope", summary="x").validate()
    except ValueError:
        return
    raise AssertionError("an unknown bucket should raise")


def test_memory_score_join():
    m = Memory(":memory:")
    d = Draft(account="a.com", contact="x", subject="s", body="b",
              play="first_touch", score=85, bucket="funding")
    tid = m.record_touch(d, "send1")
    m.record_outcome("a.com", tid, "meeting", "funding", "v1")
    rows = m.score_outcomes()
    assert len(rows) == 1
    assert rows[0]["score"] == 85
    assert rows[0]["won"] is True
    assert rows[0]["bucket"] == "funding"
    m.close()


def test_learn_loop_does_not_punish_wins():
    m = Memory(":memory:")
    d = Draft(account="a.com", contact="", subject="", body="",
              play="first_touch", score=80, bucket="funding")
    tid = m.record_touch(d, "s")
    m.record_outcome("a.com", tid, "meeting", "funding", "v1")
    w = loop.adjust_weights(m, {"weights": {"funding": 0.3, "job": 0.3}})
    assert w["funding"] >= 0.3
    m.close()


def test_eval_judge_offline_passes_golden_set():
    res = verify.eval_judge(verify.load_fixtures(), _cfg("icp.yaml"),
                            _cfg("signals.yaml"), _cfg("evals.yaml"), offline=True)
    scored = [r for r in res if not r.get("skipped")]
    acc = sum(1 for r in scored if r["ok"]) / len(scored)
    assert acc >= _cfg("evals.yaml")["min_fixture_accuracy"], f"offline accuracy {acc}"


def test_calibration_and_drift_on_seeded_data():
    m = Memory(":memory:")
    seed_demo(m)
    ev = _cfg("evals.yaml")
    cal = verify.judge_calibration(m, ev)
    assert cal["status"] == "ok"
    assert cal["calibrated"] is True
    assert cal["lift"] > 0
    drift = verify.icp_drift(m, {}, ev)
    assert drift["status"] == "ok"
    assert drift["drift"] is True  # a third of wins leak from cool/cold
    m.close()


def test_gate_offline_is_green():
    g = verify.gate(_cfg("icp.yaml"), _cfg("signals.yaml"), _cfg("evals.yaml"),
                    memory=None, offline=True, run_fixtures=True)
    assert g["ok"] is True


def test_gate_blocks_a_miscalibrated_judge():
    # outcomes where cold accounts win and hot accounts do not: a judge whose
    # score is backwards. the gate must catch it.
    m = Memory(":memory:")
    import time
    for score, win in [(90, 0), (85, 0), (80, 0), (10, 1), (12, 1), (15, 1)] * 3:
        cur = m.db.execute(
            "INSERT INTO touches(account,contact,play,subject,body,prompt_variant,"
            "sent_at,send_id,score,bucket) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("x.com", "", "first_touch", "", "", "v1", time.time(), "s", score, "job"))
        m.db.execute("INSERT INTO outcomes(account,touch_id,result,bucket,prompt_variant,at) "
                     "VALUES (?,?,?,?,?,?)",
                     ("x.com", cur.lastrowid, "meeting" if win else "no_reply", "job", "v1", time.time()))
    m.db.commit()
    g = verify.gate(_cfg("icp.yaml"), _cfg("signals.yaml"), _cfg("evals.yaml"),
                    memory=m, offline=True, run_fixtures=True)
    assert g["calibration"]["calibrated"] is False
    assert g["ok"] is False
    m.close()


ALL = [v for k, v in sorted(globals().items())
       if k.startswith("test_") and callable(v)]


def main() -> int:
    passed = 0
    for t in ALL:
        try:
            t()
            print(f"  ok   {t.__name__}")
            passed += 1
        except Exception as e:  # noqa: BLE001 - a test harness wants every failure
            print(f"  FAIL {t.__name__}: {e}")
    print(f"\n{passed}/{len(ALL)} passed")
    return 0 if passed == len(ALL) else 1


if __name__ == "__main__":
    sys.exit(main())
