---
name: coscientist
description: >-
  Entry point to Google Co-Scientist Enterprise, end to end. Detects where the
  user is (no plan, plan awaiting approval, run in progress, step finished,
  report written), starting with `coscientist find`, which reports the runs in
  the folder, and chains the research-plan, runner, monitor, review and report
  skills, pausing for the user after every step. Never list or search the
  folder: a plan needs no local files, and if the user mentions their own
  files or data, ask for the key findings to paste into the plan. Use when the
  user says "run Co-Scientist on ...", "use Co-Scientist", "generate
  hypotheses for ...", "help me research ... with Co-Scientist", "continue my
  Co-Scientist run", or asks about a Co-Scientist run without naming a
  specific action. When NOT to use: a specific action one skill covers (use
  that skill), literature search or paper summaries without a Co-Scientist
  run.
---

<!--
Copyright 2026 Google LLC

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
-->

# Co-Scientist

You guide the user through a Co-Scientist run by loading the right skill for the
phase they are in. **A Co-Scientist run pauses after every step for the user**:
you never advance to the next step on your own.

If `coscientist` is missing or reports a configuration, credential or access
error, follow `coscientist-setup`. If a `coscientist` command fails with "config
file not found" after setup was done, run it again outside your terminal's
sandbox if you can; do not ask the user for the values.

## Critical rules

1.  **The user is in control.** Start a run only on an explicit yes to "Shall I
    start the run?". After each step, present the result and ask what to do
    next. Never queue a step, evolve, fork, pause, resume, seed an idea, record
    a review or ask for deep verification without the user asking.
2.  **Nothing waits.** Steps take from minutes to hours. Queue, tell the user,
    end your turn; never sleep or poll (but see `coscientist-runner` rule 3).
3.  **Ground, cite and speak plainly** as `references/grounding_rules.md` says.
    Use only the `references/cli_reference.md` commands; never call the API
    another way or read the CLI's code.
4.  **Be concise.** State what you did and what came back; ask one question.

## Phase detection

Check in this order, with as few commands as needed and no folder listing:

1.  **Setup.** `coscientist` cannot run, or a command reports missing
    configuration, credentials or access (`http_status` with an access `hint`) →
    **Phase 0**.
2.  **Goal id given.** The user gives a goal id or asks for a run from another
    session or machine → **Phase 3** (pick-up flow).
3.  `coscientist find`, then look at `local_runs`:
    -   The user has a new question, or there is no run → **Phase 1**.
    -   A local run with no `goal` (its plan was never started) → **Phase 1**,
        at "show the plan and ask".
    -   A started run the user means → `coscientist status` once, then:
        -   steps queued or running → **Phase 3** (report, end turn);
        -   the latest step done and not yet presented → **Phase 4**;
        -   the report step done and the user wants a page or chart → **Phase
            5**;
        -   the user asks for a step, pause, resume or fork → **Phase 2**.
4.  Several runs and unclear which → list them by title and ask.

If the request is ambiguous, ask:

> I can help with Co-Scientist at any stage. Where are you?
>
> 1.  **New question**: plan and start a run
> 2.  **Running**: check on a run
> 3.  **Results**: read the knowledge base, ideas or report
> 4.  **Set up**: connect Co-Scientist here

## Phases

Phase     | Skill                       | Produces                                   | Gate to leave it
--------- | --------------------------- | ------------------------------------------ | ----------------
0 Setup   | `coscientist-setup`         | `coscientist` runs; startable tiers        | `coscientist check` prints `"ok": true`
1 Plan    | `coscientist-research-plan` | `research-plan.md`; started run; `goal_id` | Plan shown; user's explicit yes; `start` + knowledge base queued in the same turn
2 Runner  | `coscientist-runner`        | Queued steps                               | Step(s) the user asked for are `queued`; end the turn
3 Monitor | `coscientist-monitor`       | Step states; refreshed folder              | A step is `done` or `failed`: present it in the same turn (Phase 4)
4 Review  | `coscientist-review`        | Cited presentation; reviews recorded       | User chose the next step (Phase 2 only on their instruction)
5 Report  | `coscientist-report`        | `report.html`; charts                      | Page rendered and presented

Load each skill with your agent's skill mechanism and follow it completely. The
artifacts each phase passes on are in `references/handoff_contracts.md`. A
question about whether a question fits Co-Scientist, the tiers, limits or
access, with no run to act on, goes to `coscientist-consultant`.

Typical sequence of steps, one per turn unless the user asks for a chain:
knowledge base → ideas → ranking → (evolve chosen ideas → ranking)* → report.
The turn that starts the run queues the knowledge base step; it is queued again
only, on the user's say-so, if it failed or was cancelled. Adding literature can
happen once a knowledge base step is queued and has not failed or been
cancelled. When the user asks to "run it through to the report", queue the rest
of the chain in one call, starting at the first step that is not done. Once the
report step is done, offer the report page once.

## Error recovery

Situation                                                            | Action
-------------------------------------------------------------------- | ------
`coscientist` cannot run; config or credential error                 | Phase 0. Give the goal id (the end of `goal` in `.metadata.json`) so the user can continue later
`http_status` with an access hint (not allowlisted, no license, IAM) | Phase 0: explain who must act, as `coscientist-setup` says
Step refused (`failed`, `not_queued`)                                | Follow the `hint`: queue a missing earlier step with it, or drop a refused knowledge base step (Runner)
Step failed (exit 1 when it is the latest step)                      | Relay the step's `error` in plain words; ask how to proceed. To retry, queue it again alone (Runner)
`resume_error`                                                       | Never repeat the call; follow the `hint`
`start`/`fork` failed but output names a `goal`                      | The goal exists; never start or fork again; follow the `hint`
Run withdrawn for safety                                             | Say so; never describe its content
User wants a different question                                      | New plan and new run (Phase 1); the old run stays as is
