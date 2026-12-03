"""Self-check of harness.drive (no model, no Pi): python3 selfcheck.py"""

import asyncio
import types

import harness

harness.RESUME_WAIT_SEC = 0


def play(script, left=10_000.0, audit=True, resume=True):
  """Runs drive() against scripted Pi outcomes; returns the launch calls."""
  harness.AUDIT_ON, harness.RESUME_ON = audit, resume
  logs, calls, steps = [], [], iter(script)

  async def log(text):
    logs.append(text)

  session = types.SimpleNamespace(
      instruction="TASK", time_left=lambda: left, log=log
  )
  run = harness.Run(session, "m")

  async def launch(prompt, resume):
    calls.append(("audit" if prompt.startswith(harness.AUDIT) else
                  "resume" if prompt == harness.RESUME else "task", resume))
    ok, failed, stopped = next(steps)
    run.replies += ok + failed
    run.ok += ok
    run.failed = bool(failed)
    return types.SimpleNamespace(stopped=stopped, code=0, stderr="")

  asyncio.run(harness.drive(session, run, launch))
  return calls


# (ok replies, ended on an error, stopped by the time budget) per Pi process
assert play([(5, 0, 0), (3, 0, 0)]) == [("task", False), ("audit", False)]
# outage mid-task: continue the session, then audit
assert play([(5, 1, 0), (2, 0, 0), (1, 0, 0)]) == [
    ("task", False), ("resume", True), ("audit", False)]
# outage before any reply: send the task again, not "continue"
assert play([(0, 1, 0), (4, 0, 0), (1, 0, 0)])[:2] == [
    ("task", False), ("task", False)]
# model stays down: 6 restarts without progress, then no audit (nothing answered)
assert len(play([(0, 1, 0)] * 20)) == 6
# stopped by the time budget: no resume, no audit
assert play([(5, 1, 1)]) == [("task", False)]
# too little time left for an audit
assert play([(5, 0, 0)], left=600) == [("task", False)]
# switches off: one plain run, like the kit sample
assert play([(5, 1, 0)], audit=False, resume=False) == [("task", False)]
# outage inside the audit continues the audit session
assert play([(5, 0, 0), (2, 1, 0), (1, 0, 0)]) == [
    ("task", False), ("audit", False), ("resume", True)]
print("selfcheck ok")
