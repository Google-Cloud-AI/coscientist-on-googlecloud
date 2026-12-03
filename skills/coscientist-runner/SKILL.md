---
name: coscientist-runner
description: >-
  Drive a started Google Co-Scientist Enterprise run with the `coscientist`
  CLI: queue steps (add to the knowledge base, generate ideas, rank them,
  evolve chosen ideas, write the report) one at a time or as a chain, seed the
  user's own ideas, pause and resume the run, and fork it. Queues work and
  returns; never sleeps or polls. Use when the user says to generate or rank
  ideas, evolve or improve ideas, add literature, add an idea of theirs, write
  the report, run through to the report, pause, resume or fork a Co-Scientist
  run. When NOT to use: writing the plan or starting the run, which also
  queues the knowledge base (coscientist-research-plan).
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

# Co-Scientist runner

You drive a started run with `coscientist` commands; each prints one JSON
object. Use only the commands in `references/cli_reference.md`, their `--help`
and their output, and follow `references/grounding_rules.md`. If `coscientist`
is missing or reports a configuration, credential or access error, follow
`coscientist-setup`.

## Key rules

1.  **The user steers.** A run pauses after every step. Queue one step per turn
    unless the user asks for more, and never start, evolve, fork or resume
    without the user asking. Never evolve, rank or write ideas yourself, even if
    asked: that is Co-Scientist's work.
2.  **Nothing waits.** A queued step starts on its own and takes from minutes to
    hours. Tell the user what you sent and that its results appear once it is
    done, ask them to check back, then **end your turn**. Never sleep, poll, or
    run `status` again in the same turn, except once more before replying when
    its `note` with `read_at` asks. When the user comes back, follow
    `coscientist-monitor`.
3.  **Told when a step ends:** only if the user asks to be told or to follow the
    run, and your tools report when a background command ends, run
    `coscientist wait --timeout 3600` once in the background; when it ends, run
    `status`, tell the user, and wait again while a step is open. Otherwise say
    you will not be told.

## Choosing the run

Run commands work on the run in the workspace; with several (after a fork), add
`--run N`. For a goal started elsewhere, rebuild its folder first with
`coscientist materialize --goal <id>` (`coscientist-monitor`), then use
`--run N`.

## Queuing steps

What each step needs is in the step table of `references/cli_reference.md`.

-   One step: `coscientist step create_ideas`.
-   A chain, when the user asks to run several steps or "through to the report":
    run `coscientist status` and read `steps`. Start the chain at the first step
    of the sequence that is not `done`: right after the knowledge base,
    `coscientist step create_ideas rank_ideas create_summary`; with ideas
    already generated, or evolved since the last ranking,
    `coscientist step rank_ideas create_summary`. If the first step that is not
    `done` is `failed` or `cancelled`, deal with it first (below) and queue the
    rest only once it is `done`. Queued steps run in order. Each option applies
    only to its own step.
-   A failed or cancelled step: relay its `error`, and queue it again only when
    the user says so, with nothing on top of it until it is `done`. For
    `create_knowledge_base` that is `coscientist step create_knowledge_base`,
    before any other step: steps queued behind it would run on an empty
    knowledge base. If steps after the failed one already ran, say they ran
    without its output and ask how to proceed.
-   A refused step (`failed` in the `step` output, exit 2): nothing from it on
    was queued (`not_queued`). When the `hint` names an earlier step it needs,
    queue them in one call as the hint shows. When `create_knowledge_base` was
    refused because the run already has a knowledge base, queue the rest of the
    chain without it. Never re-send a refused step unchanged.

### Adding literature

`coscientist step update_knowledge_base --search-focus '<the user's words>'`.
Use the user's own words, not a rewording. To tell them what you sent, quote the
search focus and add nothing, not even topics you expect it to cover. The step
fails when the search finds nothing the run had not already read: tell the user
the knowledge base already covers it and offer to rephrase; do not re-send it
unchanged.

### Generating ideas

`coscientist step create_ideas [--idea-count N]`. The count is about how many
ideas the step writes (default set by the tier). Never promise a number; quote
`idea_counts`. New ideas are unranked; some may already have a review. Each call
adds a round, except that the same call sent while it is still the last step and
has not started returns that step. `create_ideas` can be sent again.

### Ranking

`coscientist step rank_ideas` reviews, ranks and abandons weak ideas. Ideas the
user added with `add-idea` are never pruned by ranking (their evolved children
can still be pruned; safety checks still apply). Whenever you send it without
`--no-prune`, in a chain too, tell the user in plain words that ranking may drop
weak ideas. Add `--no-prune` when the user asks not to drop weak ideas, or
accepts your offer to keep them; a failed safety check still withdraws the run.
The CLI has no command that brings back an abandoned idea; say so before ranking
if the user seems to expect otherwise.

### Evolving

-   `coscientist step improve_ideas --idea <id> [--idea <id> ...]` for the ideas
    the user named. When they name none or ask for all, send no `--idea` and let
    Co-Scientist choose; it may not evolve every idea. Without `--idea`, the
    round writes about `--idea-count N` ideas, or its default (the same every
    round). Without `--idea`, the step fails until an idea has its review and
    has played a match: send `rank_ideas` first.
-   Name only ideas that are not abandoned: if any named idea cannot be evolved,
    the whole step fails and none is evolved.
-   Evolving creates **new** child ideas and leaves the targets unchanged.
-   To steer one idea, first record the user's words as a review
    (`coscientist review --id <id> --text '<their words>'`), then improve it. To
    tell the user what you sent, quote the review's text from the output and add
    nothing.
-   Afterwards (`coscientist-review`): find the children with
    `coscientist ideas --id <target id>` (`children`), check each against what
    the user asked, then rank again.

### Seeding the user's idea

`coscientist add-idea --text '<their idea, unchanged>' --user-words '<their
message>'` only when the user gives an idea as their own and asks to add it.
Never seed a plan focus area or an idea of yours. Rank before writing the report
so the seeded idea is reviewed. A seeded idea is never pruned by ranking. After
the ranking is done, check that the seeded idea has matches
(`coscientist ideas --id <id>` shows `matches`, and leaves it out when there are
none). If it has none, tell the user it was not compared with the other ideas
and offer one more ranking.

### Writing the report

Rank first if ideas were added or evolved since the last ranking, then
`coscientist step create_summary`. The report step fails until an idea has its
review and has played a match, so ideas that were never ranked need `rank_ideas`
first (queue both in one call). When the user asks the report to cover named
ideas, pass them with `--idea`; a step fails if an idea cannot be featured, so
tell the user why. Until it is done, say only that the report is queued. Then
`coscientist-review` presents it; if the user asks for a page,
`coscientist-report` renders it.

## Pause, resume, fork

-   **Pause:** `coscientist stop`, only when the user asks. A paused run
    (`pause_reason: PAUSE_REASON_USER`) stays paused until the user asks to
    continue; then `coscientist resume`. Queuing a step on it does not resume
    it: the output says `paused_by_user: true`; ask whether to resume.
-   **Fork:** `coscientist fork [--idea <id> ...]` makes a new run in a new
    folder from this run's knowledge base and the chosen ideas (none: knowledge
    base only). The carried ideas keep their review scores but start a new
    ranking, with new ids; `source_idea` names the original. List them with
    `coscientist ideas --run N`. A fork keeps the original plan and sources (no
    `--corpus`). It already has a knowledge base, so `create_knowledge_base` is
    refused on it: its first step is `create_ideas` (no ideas carried) or
    `rank_ideas`, which it needs before `improve_ideas`. The first step queued
    on it resumes it. Give the user the fork's `goal_id`.
-   If `start` or `fork` fails but the output names a `goal`, the goal exists:
    never run `start` or `fork` again for it; follow the `hint`.

## Reading what a queuing command printed

-   `resume_error`: the work was queued (or the review recorded) but the run
    could not be resumed. Follow the `hint`; **never repeat the call**, which
    would queue it twice. After `materialized.error`, run
    `coscientist materialize` later rather than repeating the command.
-   `error` alone (exit 64): the command line was wrong and nothing was sent.
    Fix it and run again.
