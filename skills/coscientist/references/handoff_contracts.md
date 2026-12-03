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

# Handoff contracts between phases

The artifacts each Co-Scientist phase produces and the next one consumes. All
state lives in two places: the server (the goal, its run and steps) and the run
folder (`run_dir`) in the workspace. Never rely on memory of an earlier turn;
re-read with `coscientist`.

--------------------------------------------------------------------------------

## Handoff 0: Setup -> Plan

Artifact        | Where                | Contract
--------------- | -------------------- | --------
Configuration   | `coscientist config` | `coscientist` knows its project, location and engine
Access          | `coscientist check`  | `"ok": true`
Startable tiers | `coscientist check`  | Plan offers only tiers with `startable: true`

Validation: `coscientist check` prints `"ok": true`. If not, stay in Setup
(`coscientist-setup`).

--------------------------------------------------------------------------------

## Handoff 1: Plan -> Runner

Artifact      | Where                                  | Contract
------------- | -------------------------------------- | --------
Run folder    | `next_run_dir` from `coscientist find` | Empty except `research-plan.md`
Research plan | `<run folder>/research-plan.md`        | Optional `---` front matter (`tier`, `corpora`, `web_search`, `data_stores`); `#` title; `## 1. Research Challenge` (required, one question); optional `## 2. Focus Areas` (`###` entries, or empty) and `## 3. Preferences & Constraints` (bullets, or empty)
Tier          | `research-plan.md` front matter        | `EXPRESS_RUN` (the default), `STANDARD_RUN` or `EXTENDED_RUN`; startable
Sources       | `research-plan.md` front matter        | `corpora` (default all three, a subset, or `none`), `web_search` (`true`/`false`), `data_stores` (ids from `data-sources`, default `[]`)
User's yes    | The user's latest message              | Explicit ("yes", "go ahead", "start it"); passed verbatim as `--user-reply`

Validation (before `start`): the plan was shown in full as it will run, followed
by "Shall I start the run?"; the user's last message says to start. On a yes,
`coscientist start` and `coscientist step create_knowledge_base` run in the same
turn.

--------------------------------------------------------------------------------

## Handoff 2: Runner -> Monitor

Artifact     | Where                                                                                                   | Contract
------------ | ------------------------------------------------------------------------------------------------------- | --------
Goal id      | `goal_id` in `start` or `fork` output; the last part of `goal` (the full goal name) in `.metadata.json` | Given to the user to continue elsewhere
Run number   | The run folder name `run-<N>`                                                                           | Used as `--run N` when the workspace has several runs
Queued steps | `queued` in `step` output                                                                               | Each with `id`, `state`, `say`

The turn ends after queuing. Monitor starts when the user comes back.

### What `status` can show

Run or step state                                   | Action
--------------------------------------------------- | ------
Steps `queued` or `running`                         | Report in `say` words; end the turn
A step `done`                                       | Hand off to Review
A step `failed` (exit 1 when it is the latest step) | Relay its `error`; ask whether to queue it again (Runner)
`pause_reason: PAUSE_REASON_USER`                   | Paused by the user; ask whether to resume
A new fork waiting                                  | The first queued step resumes it
`materialized.withdrawn`                            | Stopped for safety; results withdrawn; describe nothing

--------------------------------------------------------------------------------

## Handoff 3: Monitor -> Review

Artifact      | Where                                           | Contract
------------- | ----------------------------------------------- | --------
Finished step | `steps[]` in `status` output, `state: done`     | Read this turn
Changed files | `materialized.written`                          | Tells which result to present
Counts        | `materialized.idea_counts`, `knowledge_changed` | The only source for counts

Step finished                    | Present
-------------------------------- | -------
Knowledge base built or extended | `coscientist show knowledge`
Ideas generated                  | `ideas.csv` (not yet ranked; some may already have a review)
Ranking                          | `ideas.csv` in rank order; abandoned totals and reasons
Evolving                         | `children` of each target via `coscientist ideas --id`
Report                           | `coscientist show summary`

--------------------------------------------------------------------------------

## Handoff 4: Review -> Runner

Artifact        | Where                                    | Contract
--------------- | ---------------------------------------- | --------
Next step       | The user's instruction                   | Only what the user asked for
Ideas to evolve | Idea ids from `ideas.csv` read this turn | Not abandoned
Reviews         | `coscientist review --text` output       | Recorded before evolving the idea they steer
Search focus    | The user's own words                     | Passed unchanged to `update_knowledge_base`
Seeded idea     | The user's own idea and message          | `add-idea --text` and `--user-words`

--------------------------------------------------------------------------------

## Handoff 5: Review -> Report

Artifact      | Where                                                   | Contract
------------- | ------------------------------------------------------- | --------
Run folder    | Refreshed by `coscientist materialize` in the same turn | Current files
Report page   | `report_html` from `coscientist report`                 | Rendered from run files only
Missing parts | `missing` from `coscientist report`                     | Told to the user with the step that produces them

--------------------------------------------------------------------------------

## Direct entry points

User brings                                         | Enter at                      | First command
--------------------------------------------------- | ----------------------------- | -------------
Nothing set up                                      | Setup                         | `coscientist check`
A new question                                      | Plan                          | `coscientist find`
A plan not yet started                              | Plan, "show the plan and ask" | Read `research-plan.md`
"How is my run?"                                    | Monitor                       | `coscientist status`
A goal id, or a run from another session or machine | Monitor, pick-up              | `coscientist materialize --goal <id>` (after confirming a run found with `find`)
"Show me the ideas / report"                        | Review                        | `coscientist ideas` / `coscientist show summary`
"Make a report page / chart"                        | Report                        | `coscientist materialize`, then `coscientist report`
