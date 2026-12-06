# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Pi coding agent harness (`@earendil-works/pi-coding-agent`).

Runs one headless Pi session per task. Pi runs in the serve container while the
task's files live in the task container. `task-tools.ts` replaces Pi's built-in
`read`, `write`, `edit`, and `bash` tools with versions that operate on the task
container through `taskbridge.Relay`, and the task's MCP servers are proxied
through the same relay. Pi's agent loop handles model calls, tool execution,
retries, and conversation compaction, returning its last response as the final
message.

The model is configured from the environment variables set by the evaluator in
`models.json` for each task. Claude and Gemini models use their native APIs
under Pi's built-in provider names (`anthropic` and `google`) so Pi's catalog
supplies their limits, thinking support, and image input capabilities. Any other
model uses the OpenAI-compatible `MODEL_BASE_URL` and `MODEL_API_KEY` under a
custom `model` provider with `UNKNOWN_MODEL` limits.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time
from typing import Any

import taskbridge

HERE = pathlib.Path(__file__).resolve().parent
# npm ci, from package-lock.json
PI = shutil.which("pi") or str(HERE / "node_modules" / ".bin" / "pi")
# pi's --thinking level: off, minimal, low, medium, high, xhigh or max
THINKING = "max"
# stop pi this long before the deadline (less on short tasks) so its answer
# arrives
STOP_BEFORE_SEC = 90
CATALOG_TIMEOUT_SEC = 30
# Pi settings: retry failed requests up to 8 times with exponential backoff
# from 2 s to 60 s (~4 minutes total, versus Pi's 14 s default), set a 1-hour
# HTTP idle timeout so long max-effort thinking is not cut off at 5 minutes,
# and keep `streaming` cache warming so Pi refreshes Claude's prompt cache
# during long commands.
SETTINGS = {
    "defaultProjectTrust": "never",
    "quietStartup": True,
    "cacheWarming": "streaming",
    "retry": {"maxRetries": 8, "baseDelayMs": 2000, "maxAgentDelayMs": 60000},
    "httpIdleTimeoutMs": 3_600_000,
}
# Request features the Google Cloud route for Claude refuses. pi leaves them
# out, and the Anthropic API works without them too.
COMPAT = {
    "supportsStrictTools": False,
    "supportsMidConvoEffort": False,
    "supportsMidConvoSystemMessages": False,
    "supportsMidConvoToolChanges": False,
}
# Working-context cap in tokens (0 = Pi's default, the model's whole window).
# On a 1M-window model the context of run o-roof-deck-design reached 534k
# tokens by request 106, so every later request re-read half a million cached
# tokens; compacting earlier bounds the cost of each request.
CONTEXT_CAP = int(os.environ.get("PI_CONTEXT_CAP", "300000"))
# Time budget for the whole task in seconds (0 = the task's own limit). The
# score-against-compute curve is measured by varying this; run
# o2-roof-deck-design showed a strong model will otherwise polish for hours.
TIME_CAP = int(os.environ.get("PI_TIME_CAP_SEC", "0"))
# A model pi's catalog does not know gets these limits; tune them for yours.
UNKNOWN_MODEL = {"input": ["text"], "contextWindow": 128000, "maxTokens": 16384}
NOTE = (
    "You are working on an engineering task. Your tools act on the task's Linux"
    " container, whose working directory is {workdir}; it has no internet"
    " access. Read the whole instruction and the files it points to, put every"
    " deliverable exactly where and in the format the instruction asks, and"
    " check what you wrote. Take every name, number and layout from the"
    " instruction and its files, not from assumption; if you cannot read one"
    " of them with your tools, say so in your summary. Do not add things to a"
    " deliverable that the instruction did not ask for; each one is something"
    " more that can fail a check. Where the instruction names a tool, library"
    " or standard, check your work with it as well as with your own tests, and"
    " leave clear margin on every limit: a value exactly at its limit, or"
    " parts that only just touch, can fail under a grader's tolerance. Where"
    " the instruction says how the work is graded, plan by it: if credit"
    " depends on every hard requirement holding, check each one in every case"
    " the instruction lists before improving anything else. A list or register"
    " of the requirements, sources or assumptions you applied is graded too,"
    " where one is asked for: go through each governing document in turn and"
    " record every requirement your work depends on, with its clause and value"
    " exactly as written, because one you met but did not record may earn no"
    " credit. When you are done, reply with a short summary of what you"
    " delivered and where."
)
# The instruction is repeated in the system prompt, which Pi's conversation
# compaction never drops. (In run p12 the agent lost the task text after each
# compaction and searched the filesystem for it.) Skipped for an instruction
# too long for one argv string (128 KiB on Linux).
PINNED = (
    "\n\nThe task instruction is repeated below so that it stays available when"
    " earlier conversation is summarized away.\n\n--- TASK INSTRUCTION ---\n"
)
PIN_MAX_BYTES = 60000
# Second pass: a fresh Pi session (no memory of the first) re-derives the
# acceptance checks from the instruction and repairs the deliverables. Skipped
# when the first pass ran out of time or fewer than AUDIT_MIN_SEC remain.
AUDIT_MIN_SEC = 900
# Ablation switches, set under `env:` in submission.yaml ("0" turns one off).
AUDIT_ON = os.environ.get("PI_AUDIT", "1") != "0"
RESUME_ON = os.environ.get("PI_RESUME", "1") != "0"
RECEIPT_ON = os.environ.get("PI_RECEIPT", "1") != "0"
# Delivery check: one more turn in the same Pi session after the task pass.
# (In run g-roof-deck-design the agent reported a finished archive it had never
# written, and the task scored 0.) The same turn closes gaps in a requested
# register of requirements. (In run o-roof-deck-design the design met all 21
# hard requirement families, but four had no register row, so they earned
# nothing and the task scored 0.33 instead of about 0.83.) Skipped with under
# RECEIPT_MIN_SEC left.
RECEIPT_MIN_SEC = 900
RECEIPT = (
    "Before this is handed in, two checks.\n"
    "1. Deliverables. List every deliverable the instruction requires, each"
    " with the exact path it must be at. Show each one with `ls -l`, and list"
    " the contents of any archive. If one is missing, empty, in another place,"
    " or not in the required format, fix it.\n"
    "2. Register. Skip this step unless the instruction asks for a register or"
    " list of the requirements, sources or assumptions you applied. Such a"
    " list is credited requirement by requirement, and a requirement you met"
    " but did not list can forfeit the credit for meeting it, so a gap costs"
    " far more than one more correct row. Take each check or constraint the"
    " instruction says the work is judged on, name the clause that governs it,"
    " and confirm that clause has a row. Then read each governing document"
    " again from start to end and add a row for every requirement that binds"
    " your work and has none yet, within the row limit and the row rules the"
    " instruction sets; cite only documents that are in force. A row is"
    " matched to its clause by what it quotes, so give each row every number"
    " its cited clause states for the item, as written there, rather than"
    " only the number that ended up governing your design, and no number from"
    " a clause it does not cite. If the row limit would make you leave a"
    " binding requirement out, combine clauses of one document in a row, up"
    " to the per-row limits the instruction sets, instead of dropping it; the"
    " requirements behind the checks the work is judged on come first."
    " Rebuild the deliverable and repeat step 1.\n"
    "Reply with the final listing and a short summary of what you delivered"
    " and where."
)
# Resume after a model outage: wait, then continue the same Pi session. Give up
# after this many restarts in a row without a model reply (about 30 minutes,
# with Pi's own 4 minutes of retries each) or when little time is left.
RESUME_WAIT_SEC = 60
RESUME_MAX_STALLED = 6
RESUME_MIN_SEC = 300
RESUME = (
    "The connection to the model was interrupted and has been restored."
    " Continue the task from where you stopped; the instruction and your work"
    " so far are above. When you are done, reply with a short summary of what"
    " you delivered and where."
)
AUDIT = (
    "Another engineer has already worked on the task below and left"
    " deliverables in the working directory. You are the independent reviewer"
    " who signs them off. Do not trust their summary, notes, or check scripts:"
    " their checks may share the mistakes of their design.\n"
    "1. Read the instruction and the files it points to. Write down, in a"
    " notes file outside the deliverables, every requirement the deliverables"
    " are graded on: gates, formats, file locations, numeric limits,"
    " tolerances and allowances, exactly as written.\n"
    "2. Write new checks from that list alone and run them on the delivered"
    " files. Use the strictest reading of each rule, and where the instruction"
    " names a tool, library or standard, use its own checker too. Do not open"
    " or run the earlier check scripts until yours have run.\n"
    "3. Look for what was added without being asked for, and for values that"
    " sit exactly on a limit or parts that only just touch: remove the first,"
    " give the second clear margin.\n"
    "4. Fix every failure in the deliverables and re-run your checks until"
    " they pass. Keep what already passes; do not start over unless a"
    " deliverable is missing or unusable.\n"
    "Reply with a short summary of what is delivered and where, and which"
    " check backs each claim."
)
MARK = "\n\n--- TASK INSTRUCTION ---\n"
TIME_NOTE = (
    " You have about {minutes} minutes in all; leave time to finish the"
    " deliverables."
)


def note(session: taskbridge.Session, brief: str = "") -> str:
  """Returns the text appended to Pi's system prompt for a task.

  Pi is stopped `STOP_BEFORE_SEC` before the deadline, so the prompt note
  reports the remaining time available before that cutoff.

  Args:
    session: Active task session.
    brief: Role text of the pass (the audit brief), kept with the instruction.

  Returns:
    `NOTE` for the task's workdir, plus `TIME_NOTE` when the task has a limit,
    plus the brief and the instruction when they fit in `PIN_MAX_BYTES`.
  """
  left = session.time_left()
  text = NOTE.format(workdir=session.workdir)
  if left is not None:
    text += TIME_NOTE.format(minutes=int(left // 60))
  pinned = (brief and "\n\n" + brief) + PINNED + session.instruction
  return text + pinned if len(pinned.encode()) <= PIN_MAX_BYTES else text


def provider() -> tuple[str, dict[str, Any]]:
  """Returns the Pi provider name and its `models.json` entry.

  Returns:
    A tuple of `(provider_name, provider_config)`.
  """
  if os.environ.get("ANTHROPIC_BASE_URL"):
    return "anthropic", {
        "baseUrl": os.environ["ANTHROPIC_BASE_URL"],
        "api": "anthropic-messages",
        "apiKey": "$ANTHROPIC_API_KEY",
        "compat": COMPAT,
    }
  if os.environ.get("GOOGLE_GEMINI_BASE_URL"):
    return "google", {
        "baseUrl": os.environ["GOOGLE_GEMINI_BASE_URL"] + "/v1beta",
        "api": "google-generative-ai",
        "apiKey": "$GEMINI_API_KEY",
    }
  return "model", {
      "baseUrl": os.environ["MODEL_BASE_URL"],
      "api": "openai-completions",
      "apiKey": "$MODEL_API_KEY",
  }


def tokens(text: str) -> int:
  """Parses a `pi --list-models` size such as `1M`, `1.0M`, `200K`, `131.1K`."""
  scale = {"K": 1_000, "M": 1_000_000}.get(text[-1:].upper())
  try:
    return int(float(text[:-1]) * scale) if scale else int(text)
  except ValueError:
    return 0


def catalog_window(name: str, model: str, env: dict[str, str]) -> int:
  """Returns the context window Pi's built-in catalog lists for `model`.

  If the probe hangs beyond `CATALOG_TIMEOUT_SEC` or fails, returns 0 so the
  model is configured explicitly with `UNKNOWN_MODEL` limits.

  Args:
    name: Provider name (`anthropic`, `google`, or `model`).
    model: Model identifier string.
    env: Subprocess environment variables for the Pi CLI probe.

  Returns:
    The window in tokens if `(name, model)` appears in `pi --list-models`
    (at least 1, so a known model is never mistaken for unknown), else 0.
  """
  try:
    out = subprocess.run(
        [PI, "--offline", "--list-models", model],
        env=env,
        capture_output=True,
        text=True,
        timeout=CATALOG_TIMEOUT_SEC,
        check=False,
    ).stdout
  except (subprocess.TimeoutExpired, OSError):
    return 0
  for line in out.splitlines():
    cells = line.split()
    if cells[:2] == [name, model]:
      return max(tokens(cells[2]) if len(cells) > 2 else 0, 1)
  return 0


def settings(name: str, model: str, window: int) -> dict[str, Any]:
  """Returns Pi's settings, with compaction capped at `CONTEXT_CAP` tokens.

  Pi compacts when the context exceeds `window - reserveTokens`, so the cap is
  expressed as a per-model reserve (Pi docs, "per-model compaction overrides").
  """
  out = dict(SETTINGS)
  if CONTEXT_CAP and window - CONTEXT_CAP > 16384:
    out["compaction"] = {
        "modelOverrides": {
            f"{name}/{model}": {"reserveTokens": window - CONTEXT_CAP}
        }
    }
  return out


def configure(
    agent_dir: pathlib.Path,
    relay: taskbridge.Relay,
    session: taskbridge.Session,
    env: dict[str, str],
) -> tuple[str, str]:
  """Writes Pi's model, settings, and MCP configuration files for a task.

  Args:
    agent_dir: Directory where Pi reads its configuration files.
    relay: Local HTTP relay for the task container and its MCP servers.
    session: Active task session.
    env: Environment dictionary passed to Pi subprocesses.

  Returns:
    A tuple of `(provider_name, model_name)`.
  """
  model = os.environ["MODEL_NAME"]
  name, config = provider()
  models = agent_dir / "models.json"
  # `pi --list-models` reads the provider here
  models.write_text(json.dumps({"providers": {name: config}}))
  window = catalog_window(name, model, env)
  if not window:
    window = UNKNOWN_MODEL["contextWindow"]
    config["models"] = [{"id": model, "name": model, **UNKNOWN_MODEL}]
    models.write_text(json.dumps({"providers": {name: config}}))
  (agent_dir / "settings.json").write_text(
      json.dumps(settings(name, model, window))
  )
  servers = {
      s["name"]: {"url": relay.mcp_url(s["name"]), "timeout": 300}
      for s in session.mcp_servers
  }
  (agent_dir / "mcp.json").write_text(json.dumps({"mcpServers": servers}))
  return name, model


class Run:
  """Tracks JSON stream events from a single Pi subprocess run."""

  def __init__(self, session: taskbridge.Session, model: str):
    self.session, self.model, self.replies = session, model, 0
    # ok: replies that were not errors; failed: the latest reply was an error
    self.ok, self.failed = 0, False

  async def on_event(self, event: dict[str, Any]) -> None:
    """Processes a parsed JSON event from Pi, updating final message and usage.

    Args:
      event: Decoded JSON event dictionary from Pi's stdout stream.
    """
    kind, message = event.get("type"), event.get("message") or {}
    if kind == "message_end" and message.get("role") == "assistant":
      self.replies += 1
      self.failed = message.get("stopReason") == "error"
      self.ok += not self.failed
      text = "\n".join(
          b.get("text", "")
          for b in message.get("content") or []
          if b.get("type") == "text"
      )
      if text.strip():
        self.session.final_message = text.strip()
      if message.get("stopReason") == "error":
        await self.session.log(
            f"pi: model error: {message.get('errorMessage')}"
        )
      # input_tokens counts cached prompt tokens too
      u = message.get("usage") or {}
      await self.session.usage(
          self.model,
          input_tokens=u.get("input", 0)
          + u.get("cacheRead", 0)
          + u.get("cacheWrite", 0),
          output_tokens=u.get("output", 0),
          cache_read_tokens=u.get("cacheRead", 0),
      )
    elif kind == "tool_execution_start":
      await self.session.log(
          f"pi: {event.get('toolName')} {json.dumps(event.get('args'))[:300]}"
      )
    elif kind in ("auto_retry_start", "compaction_start"):
      await self.session.log(f"pi: {kind} {json.dumps(event)[:300]}")

  async def on_line(self, line: bytes) -> None:
    """Parses a raw stdout line from Pi as JSON and forwards it to `on_event`.

    Args:
      line: Raw line bytes emitted by Pi.
    """
    try:
      event = json.loads(line)
    except ValueError:
      return
    if isinstance(event, dict):
      await self.on_event(event)


async def drive(session: taskbridge.Session, run: Run, launch: Any) -> Any:
  """Runs the task prompt, then the audit prompt, resuming after model outages.

  Pi exits once its own retries run out (about 4 minutes of model errors). With
  budget left that wastes the task, so the same Pi session is continued after a
  pause, until `RESUME_MAX_STALLED` restarts in a row bring no model reply.

  Args:
    session: Active task session.
    run: Event tracker shared by every Pi process of the task.
    launch: `await launch(prompt, resume, brief, reserve)` runs one Pi process
      and returns its `taskbridge.Finished`; `resume` continues the latest Pi
      session; `brief` is the pass's role text for the system prompt;
      `reserve` is how many seconds before the deadline it must stop.

  Returns:
    The `Finished` of the last Pi process.
  """
  # (prompt, role text, continue the previous Pi session, seconds it needs)
  prompts = [(session.instruction, "", False, 0)]
  if RECEIPT_ON:
    prompts.append((RECEIPT, "", True, RECEIPT_MIN_SEC))
  if AUDIT_ON:
    prompts.append((AUDIT + MARK + session.instruction, AUDIT, False, AUDIT_MIN_SEC))
  for i, (prompt, brief, cont, _) in enumerate(prompts):
    start, stalled, text, resume = run.ok, 0, prompt, cont
    # some tasks are graded on the final message itself: a pass that continues
    # the session must add to the task's answer, not replace it
    answer = getattr(session, "final_message", "") if cont else ""
    # stop this pass early enough for the passes after it. (Run
    # o2-roof-deck-design spent hours tuning cost and would have reached the
    # time limit without ever getting to the delivery check.)
    reserve = sum(p[3] for p in prompts[i + 1:])
    while True:
      before = run.ok
      done = await launch(text, resume, brief, reserve)
      left = session.time_left()
      stalled = 0 if run.ok > before else stalled + 1
      if (
          not RESUME_ON
          or done.stopped
          or not run.failed
          or stalled >= RESUME_MAX_STALLED
          or (left is not None and left < RESUME_MIN_SEC)
      ):
        break
      await session.log(
          f"pi exited on a model error; restart {stalled} without progress,"
          f" next in {RESUME_WAIT_SEC} s"
      )
      await asyncio.sleep(RESUME_WAIT_SEC)
      # nothing answered yet: send the prompt again instead of continuing
      answered = run.ok > start
      resume = cont or answered
      text = RESUME if answered else prompt
    if answer and session.final_message != answer:
      session.final_message = answer + "\n\n" + session.final_message
    # a pass stopped by its time budget still hands over to the next one,
    # which has its reserve left; only too little time ends the run
    if (
        i + 1 == len(prompts)
        or not run.ok
        or (left is not None and left < prompts[i + 1][3])
    ):
      break
    name = "audit pass" if prompts[i + 1][1] else "delivery check"
    await session.log(f"{name} starts after {run.replies} replies")
  return done


def cap(session: taskbridge.Session) -> None:
  """Shortens the task's deadline to `TIME_CAP` seconds from now, if set."""
  left = session.time_left()
  if TIME_CAP and (left is None or left > TIME_CAP):
    session.deadline = time.monotonic() + TIME_CAP


async def solve(session: taskbridge.Session) -> str:
  """Runs Pi on a single task and returns the final response.

  Creates an isolated temporary agent home, configures tools and MCP servers to
  communicate through `taskbridge.Relay`, and feeds the task instruction on
  standard input.

  Args:
    session: Active task session.

  Returns:
    The final message produced by Pi.

  Raises:
    RuntimeError: If Pi exits before the model produces any assistant reply.
  """
  cap(session)
  with tempfile.TemporaryDirectory(
      prefix="pi-",
      dir=os.environ.get("HOME") or None,
      ignore_cleanup_errors=True,
  ) as scratch:
    agent_dir, work = (
        pathlib.Path(scratch) / "agent",
        pathlib.Path(scratch) / "work",
    )
    agent_dir.mkdir()
    work.mkdir()
    async with taskbridge.Relay(session) as relay:
      env = relay.env()
      env.update(
          PI_CODING_AGENT_DIR=str(agent_dir),
          PI_OFFLINE="1",
          PI_SKIP_VERSION_CHECK="1",
          PI_TELEMETRY="0",
          NODE_NO_WARNINGS="1",
          TASK_WORKDIR=session.workdir,
      )
      name, model = await asyncio.to_thread(
          configure, agent_dir, relay, session, env
      )
      run = Run(session, model)

      async def launch(
          prompt: str, resume: bool, brief: str, reserve: int
      ) -> taskbridge.Finished:
        argv = [
            PI,
            "--print",
            "--mode",
            "json",
            "--session-dir",
            str(pathlib.Path(scratch) / "sessions"),
            *(["--continue"] if resume else []),
            "-nc",
            "-ns",
            "-np",
            "-na",
            "-e",
            str(HERE / "task-tools.ts"),
            "--provider",
            name,
            "--model",
            model,
            "--thinking",
            THINKING,
            "--append-system-prompt",
            note(session, brief),
        ]
        return await taskbridge.run_process(
            argv,
            session,
            env=env,
            cwd=str(work),
            on_line=run.on_line,
            stdin=prompt.encode(),
            stop_before_sec=STOP_BEFORE_SEC + reserve,
            log_prefix="pi: ",
        )

      done = await drive(session, run, launch)
  if not run.replies:
    raise RuntimeError(
        f"pi exited with {done.code} before the model answered:"
        f" {done.stderr[-2000:]}"
    )
  return session.final_message or "(pi stopped without a final message)"
