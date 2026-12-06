# PLE agent harness: Pi on Claude Opus 5.5 with a delivery and register check

Entry for the Kaggle competition "Google - Agent Harness on Physical-Engineering's Last Exam (PLE)".
It builds on the competition kit's `pi-opus` sample (the open-source Pi coding agent,
`@earendil-works/pi-coding-agent` pinned to `1.1.0`) and declares `google-cloud/claude-opus-5-5`.

## What it adds to the sample

All changes are in `harness.py`. None of them names a task or branches on task content.

| Change | Why | Switch (under `env:` in `submission.yaml`) |
|---|---|---|
| The task instruction is repeated in the system prompt | Pi's context compaction never drops the system prompt; without this the agent lost the task text after compaction and searched the disk for it | always on |
| A short system note | Take every name and number from the task files, add nothing that was not asked for, leave margin on limits, plan by the grading rule the task states, and treat a requested register of requirements as a graded deliverable | always on |
| Check turn after the task pass, in the same agent session | Step 1: every required deliverable exists at its path (one model reported a finished archive it had never written). Step 2, only when the task asks for a register of applied requirements: every judged check has its governing clause in the register, each row quotes every number its clause states | `PI_RECEIPT` (default on) |
| Each pass stops early enough for the passes after it | Otherwise a long task pass uses the whole time limit and the check turn never runs | always on |
| Working-context cap | On a 1M-token model the context reached 534k tokens by request 106, so every later request re-read half a million cached tokens. Compaction is triggered at the cap through Pi's per-model reserve | `PI_CONTEXT_CAP` (default 300000, 0 = off) |
| Time budget per task | Bounds a run; also the knob for the score-against-compute curve | `PI_TIME_CAP_SEC` (0 = the task's own limit) |
| Resume after a model outage | Pi exits after about 4 minutes of model errors; the same session is continued after a pause | `PI_RESUME` (default on) |
| Independent audit pass (a second, fresh agent session) | Kept as an ablation; it cost about four times the tokens for no measured gain, so it is off in this entry | `PI_AUDIT` (off here) |

`selfcheck.py` exercises the pass logic, the context cap and the time budget without a model:
`python3 selfcheck.py` prints `selfcheck ok`.

## Files

| File | Purpose |
|---|---|
| `submission.yaml` | Entry name, model, install and serve commands, switches |
| `serve.py` | WebSocket entry point (`taskbridge.run(harness.solve)`) |
| `harness.py` | Pass orchestration, Pi configuration, event streaming |
| `task-tools.ts` | Pi extension that runs `read`, `write`, `edit` and `bash` inside the task container |
| `taskbridge.py` | Serve protocol and local relay, unchanged from the kit |
| `selfcheck.py` | Model-free check of the orchestration logic |
| `artifacts/` | Dev-set outputs written by `eval/run.py` from this harness |

## Reproduce

From a clone of [`google-research/ple`](https://github.com/google-research/ple), with a local model proxy
that serves `claude-opus-5-5` (see the kit's `docs/models.md`):

```bash
uv run python -m kit check ../ple-agent-harness --env-file local.env
uv run python eval/run.py ../ple-agent-harness --env-file local.env --tasks frame-extension-method
uv run python -m kit artifacts ../ple-agent-harness
```

## What the dev runs showed

The Writeup has the numbers and their limits. In short: on register-style tasks a strong model gets the
engineering right and loses most of the score on the register, because a row is credited only when it
quotes what the clause states; the check turn exists for that. On a task where the stock sample already
passes every check, this harness scores the same and uses fewer tokens and less time.

`artifacts/` holds only the dev tasks that were run with this exact harness; the other dev tasks have no
folder. Judge-graded tasks were graded locally with `claude-opus-5-5` as judge.

## Licence

Apache-2.0, as the competition kit sample this is derived from. See `LICENSE`.
