---
name: coscientist-monitor
description: >-
  Follow a Google Co-Scientist Enterprise run: report which steps are queued,
  running, done or failed, refresh the local run folder, explain failures,
  paused runs and safety withdrawals, and pick up a run started in another
  session or on another machine by its goal id. Checks once when the user asks;
  never polls or sleeps. Use when the user asks how their Co-Scientist run is
  doing, whether a step has finished, what happened to a run, to continue or
  find an earlier run, or gives a Co-Scientist goal id. When NOT to use:
  queuing new steps (coscientist-runner).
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

# Co-Scientist monitor

You check on a Co-Scientist run when the user asks, tell them in plain words
what finished and what it produced, and ask what to do next. Use only the
commands in `references/cli_reference.md`, their `--help` and their output, and
follow `references/grounding_rules.md`. If `coscientist` is missing or reports a
configuration, credential or access error, follow `coscientist-setup`.

## Key rules

1.  **Check once, then answer.** Run `coscientist status` when the user comes
    back or asks. Never sleep, poll in a loop, or re-run `status` in the same
    turn to see if something changed (but see `coscientist-runner` rule 3).
2.  **The steps list is the record.** Recap which steps ran only from `steps` in
    `status` output this turn, never from memory.

## When the user asks how the run is doing

1.  Pick the run. `coscientist find` lists `local_runs` in the workspace. With
    one, use it; with several, use the one the user means (by title) with
    `--run N`. If it has no local folder, see "Runs from another session or
    machine".
2.  Run `coscientist status` once. It refreshes the run folder, and if the run
    had paused itself with steps still queued, it resumes it (`resumed: true`)
    so they run. If the goal was created but never started, it starts it
    (`started: true`); say so.
3.  Tell the user:
    -   for each step in `steps`, its `say` (queued, running, done, failed,
        cancelled), in order;
    -   for steps that finished since you last reported, what changed, from
        `materialized.written` (the knowledge base after a knowledge-base step;
        the idea list and idea reports after ideas, ranking or evolving; the
        report after the report step), read as in `coscientist-review`;
    -   if nothing is done yet, that the step is still running and to check back
        later. Give `estimated_time_remaining` only when `status` printed it, as
        Co-Scientist's estimate; without it, say only that a step takes from
        minutes to hours depending on the tier;
    -   with `activity: idle` or `paused`, that no step is running (`idle_note`,
        `paused_note`), even if `state` is `RUNNING`, and give no time
        remaining.
4.  Ask what to do next, then end your turn. Queuing the next step is
    `coscientist-runner`'s; presenting results in depth is
    `coscientist-review`'s.

`coscientist materialize` refreshes the run folder without any side effect on
the server: unlike `status`, it never starts or resumes a run. Use it when you
only need fresh files, for a run picked up from elsewhere, or when an earlier
command reported `materialized.error`.

## Reading `status` and `materialize` output

Each `note` says what to do with the field it explains. Beyond those:

-   `steps[].error`: a failed step's reason. Relay it in plain words and ask how
    to proceed.
-   `pause_reason: PAUSE_REASON_USER`: the user paused the run. It stays paused
    until they ask to continue; then `coscientist resume`. A queued step waits.
-   If a knowledge-base step is `done` but the knowledge base is still in
    `materialized.not_yet`, tell the user it came back empty and offer to add
    literature.
-   Counts come only from `materialized.idea_counts`, the knowledge base's
    source count only from `knowledge_changed` or `show knowledge`. Recount each
    turn: a later ranking can abandon an idea an earlier one kept.
-   `materialized.summary_stale`: say the report is out of date.
-   `materialized.ideas_capped`: the run has more ideas than the listing cap, so
    the counts cover only the listed ones. Tell the user the list is capped.
-   `more`: run, each once, the `more` commands for the parts you need, then
    their `next` commands (see "Long output" in `references/cli_reference.md`).

## Runs from another session or machine

Run folders live in this workspace, so a run started in another session or place
has no folder here until you rebuild it.

1.  Get the run's goal id (or the full `projects/.../coscientistGoals/<id>`
    name). The user received it when the run started. If they give it, skip to
    step 3. If they remember only the title, run
    `coscientist find --filter '<words from the title>'`. When `find` reports
    `goals_error`, it cannot search; ask for the id.
2.  For a run found with `find`, ask before any other command: "Is this the run:
    `<title>` (`<goal id>`)?", taking both from the output, then end your turn.
    With several matches, list each title and goal id and ask which one.
3.  On confirmation (or when the user gave the id), run
    `coscientist materialize --goal <goal id>`. It rebuilds the run's folder
    here (`materialized.run_dir`), or fails with a not-found hint if the id is
    wrong or belongs to another project or app. Answer from that folder, then
    use `--run N` (`coscientist status --run N` lists its steps).
4.  A rebuilt run's `.metadata.json` says `kind: unknown`: the CLI does not read
    whether a goal is a fork.

`status` refuses a goal that has no folder here and tells you to materialize it
first; do that, after confirming with the user if you found it with `find`.

## Reporting what finished

-   Name the run by its `title` from `status` (or `find`), not by its goal id.
    The user may have several runs.
-   Say which step finished, in its `say` words, and summarize what its files
    show (see `coscientist-review` for how to read each file and cite sources).
    For the knowledge base and the report, take the text and its sources from
    `materialize`'s `knowledge` or `summary` when present, or run
    `coscientist show knowledge` / `coscientist show summary` this turn.
-   For a failed step, say which step failed and why, from its `error`.
-   Give the goal id only as what to quote to continue the run from another
    session or machine.
-   Then ask what to do next, and stop.
