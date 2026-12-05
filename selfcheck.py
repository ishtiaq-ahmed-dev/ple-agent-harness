"""Self-check of harness.drive (no model, no Pi): python3 selfcheck.py"""

import asyncio
import types

import harness

harness.RESUME_WAIT_SEC = 0


def play(script, left=10_000.0, audit=True, resume=True, receipt=False):
  """Runs drive() against scripted Pi outcomes; returns the launch calls."""
  harness.AUDIT_ON, harness.RESUME_ON, harness.RECEIPT_ON = audit, resume, receipt
  logs, calls, steps, audit_from = [], [], iter(script), [10**9]

  async def log(text):
    logs.append(text)

  session = types.SimpleNamespace(
      instruction="TASK", time_left=lambda: left, log=log
  )
  run = harness.Run(session, "m")

  async def launch(prompt, resume, brief):
    # the reviewer brief goes with every audit process, resumed ones too
    if prompt.startswith(harness.AUDIT):
      audit_from[0] = min(audit_from[0], len(calls))
    assert (brief == harness.AUDIT) == (len(calls) >= audit_from[0]), calls
    calls.append(("audit" if prompt.startswith(harness.AUDIT) else
                  "resume" if prompt == harness.RESUME else
                  "receipt" if prompt == harness.RECEIPT else "task", resume))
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
# delivery check: same Pi session, between the task and the audit
assert play([(5, 0, 0), (1, 0, 0), (3, 0, 0)], receipt=True) == [
    ("task", False), ("receipt", True), ("audit", False)]
# outage before the check answers: ask again, still in the same session
assert play([(5, 0, 0), (0, 1, 0), (1, 0, 0)], receipt=True, audit=False) == [
    ("task", False), ("receipt", True), ("receipt", True)]
# too little time left: no check, and nothing after it
assert play([(5, 0, 0)], left=200, receipt=True) == [("task", False)]
# the system prompt keeps the instruction (and the reviewer brief) through compaction
s = types.SimpleNamespace(instruction="TASK-TEXT", workdir="/w", time_left=lambda: None)
assert harness.note(s).endswith("TASK-TEXT") and harness.AUDIT not in harness.note(s)
assert harness.AUDIT in harness.note(s, harness.AUDIT)
s.instruction = "x" * (harness.PIN_MAX_BYTES + 1)
assert "xxx" not in harness.note(s)
print("selfcheck ok")
