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

  play.reserves = []

  async def launch(prompt, resume, brief, reserve):
    play.reserves.append(reserve)
    # the reviewer brief goes with every audit process, resumed ones too
    if prompt.startswith(harness.AUDIT):
      audit_from[0] = min(audit_from[0], len(calls))
    assert (brief == harness.AUDIT) == (len(calls) >= audit_from[0]), calls
    calls.append(("audit" if prompt.startswith(harness.AUDIT) else
                  "resume" if prompt == harness.RESUME else
                  "receipt" if prompt == harness.RECEIPT else "task", resume))
    session.final_message = calls[-1][0].upper()
    ok, failed, stopped = next(steps)
    run.replies += ok + failed
    run.ok += ok
    run.failed = bool(failed)
    return types.SimpleNamespace(stopped=stopped, code=0, stderr="")

  asyncio.run(harness.drive(session, run, launch))
  play.final = getattr(session, "final_message", "")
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
# stopped at the deadline itself: no resume, no audit
assert play([(5, 1, 1)], left=100) == [("task", False)]
# stopped by its own budget with the reserve still left: the check still runs
assert play([(5, 0, 1), (1, 0, 0)], receipt=True, audit=False) == [
    ("task", False), ("receipt", True)]
# each pass stops early enough for the passes after it
play([(5, 0, 0), (1, 0, 0), (3, 0, 0)], receipt=True)
assert play.reserves == [
    harness.RECEIPT_MIN_SEC + harness.AUDIT_MIN_SEC, harness.AUDIT_MIN_SEC, 0]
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
# the task's own answer stays first in the final message; the listing follows it
play([(5, 0, 0), (1, 0, 0)], receipt=True, audit=False)
assert play.final == "TASK\n\nRECEIPT", play.final
# outage before the check answers: ask again, still in the same session
assert play([(5, 0, 0), (0, 1, 0), (1, 0, 0)], receipt=True, audit=False) == [
    ("task", False), ("receipt", True), ("receipt", True)]
# too little time left: no check, and nothing after it
assert play([(5, 0, 0)], left=200, receipt=True) == [("task", False)]
# context cap: a 1M-window model compacts at CONTEXT_CAP; a small window is left alone
assert [harness.tokens(x) for x in ("1M", "1.0M", "200K", "131.1K", "x")] == [
    1_000_000, 1_000_000, 200_000, 131_100, 0]
harness.CONTEXT_CAP = 300_000
assert harness.settings("anthropic", "m", 1_000_000)["compaction"] == {
    "modelOverrides": {"anthropic/m": {"reserveTokens": 700_000}}}
assert "compaction" not in harness.settings("model", "m", 128_000)
harness.CONTEXT_CAP = 0
assert "compaction" not in harness.settings("anthropic", "m", 1_000_000)
# time budget: shortens a longer or absent deadline, never lengthens a shorter one
import time
for limit, want in ((10_000.0, 7200), (None, 7200), (600.0, 600)):
  t = types.SimpleNamespace(deadline=None if limit is None else time.monotonic() + limit)
  t.time_left = lambda t=t: None if t.deadline is None else t.deadline - time.monotonic()
  harness.TIME_CAP = 7200
  harness.cap(t)
  assert abs(t.time_left() - want) < 2, (limit, t.time_left())
harness.TIME_CAP = 0
# the system prompt keeps the instruction (and the reviewer brief) through compaction
s = types.SimpleNamespace(instruction="TASK-TEXT", workdir="/w", time_left=lambda: None)
assert harness.note(s).endswith("TASK-TEXT") and harness.AUDIT not in harness.note(s)
assert harness.AUDIT in harness.note(s, harness.AUDIT)
s.instruction = "x" * (harness.PIN_MAX_BYTES + 1)
assert "xxx" not in harness.note(s)
print("selfcheck ok")
