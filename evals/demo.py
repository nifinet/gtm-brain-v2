"""See organ 6 working before you have live data.

Seeds a throwaway in-memory brain with touches the judge scored and the outcomes
that came back, then prints the verification report. Run it to watch calibration
and ICP-drift detection light up on a known dataset:

    python -m evals.demo

The seeded data is rigged to tell a realistic story: the judge is directionally
calibrated (hot beats cold), but a third of the wins are leaking out of the
cool/cold bands, so the drift check flags a hole in the ICP. That is the exact
failure the loop alone would never catch.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from brain.memory import Memory
from brain import verify


def _seed_band(mem, score, bucket, n, wins):
    """Insert n touches the judge scored `score`, of which `wins` converted."""
    for i in range(n):
        cur = mem.db.execute(
            "INSERT INTO touches(account,contact,play,subject,body,"
            "prompt_variant,sent_at,send_id,score,bucket) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (f"{bucket}-{score}-{i}.com", "", "first_touch", "", "", "v1",
             time.time(), f"seed-{score}-{i}", score, bucket))
        result = "meeting" if i < wins else "no_reply"
        mem.db.execute(
            "INSERT INTO outcomes(account,touch_id,result,bucket,prompt_variant,at) "
            "VALUES (?,?,?,?,?,?)",
            (f"{bucket}-{score}-{i}.com", cur.lastrowid, result, bucket, "v1", time.time()))
    mem.db.commit()


def seed_demo(mem):
    """24 touches across the four score bands. Hot and warm convert well; cool and
    cold should not, but a third of the wins are leaking out of them."""
    _seed_band(mem, 88, "funding", 6, 4)   # hot:  4/6
    _seed_band(mem, 62, "company", 6, 2)   # warm: 2/6
    _seed_band(mem, 38, "job",     6, 2)   # cool: 2/6  <- judge under-scored these
    _seed_band(mem, 12, "job",     6, 1)   # cold: 1/6  <- and these
    return mem


def main():
    mem = Memory(":memory:")
    seed_demo(mem)
    evals_cfg = verify.load_evals_cfg()
    g = verify.gate(icp={"description": "demo"},
                    signal_cfg={"weights": {"funding": 0.35, "job": 0.25,
                                            "company": 0.20, "social": 0.15}},
                    evals_cfg=evals_cfg, memory=mem,
                    offline=True, run_fixtures=False)
    print(verify.report(g))
    mem.close()


if __name__ == "__main__":
    main()
