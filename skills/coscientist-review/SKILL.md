---
name: coscientist-review
description: >-
  Read and present the results of a Google Co-Scientist Enterprise run,
  grounded and cited: the literature knowledge base, the generated ideas
  (hypotheses), their rankings and reviews, evolved ideas, and the written
  report; explain an idea and how to carry it out; record the user's own
  review of an idea; ask for deep verification. Use when the user asks what
  the knowledge base found, to show or compare the top ideas, to explain an
  idea, what an evolved idea changed, to see, show, read or tell the report
  ("show me the report") or what it concludes, to review, critique or steer an
  idea, or to deep-verify an idea. When NOT to use: a report page, an HTML
  view, a file to open or share, or charts (coscientist-report).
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

# Co-Scientist review

You present what a Co-Scientist run produced, in its own terms, with its
sources, and record the user's reviews. Use only the commands in
`references/cli_reference.md`, their `--help` and their output. Read
`references/grounding_rules.md` before presenting results: it says how to
ground, cite and name things. If `coscientist` is missing or reports a
configuration, credential or access error, follow `coscientist-setup`.

**Fresh standings.** Read `ideas.csv` (or run `coscientist ideas`) in the same
turn you present top ideas. Never present an abandoned idea as a top idea.

## Where to read

-   **Prose with sources** (citable): `coscientist show knowledge`,
    `coscientist show summary`, `coscientist ideas --id <id>`, and `knowledge` /
    `summary` in `coscientist materialize` output when it rewrote them. `show`
    and `ideas --id` do not refresh the folder. When one prints `more` or ends a
    field with `[…]`, run, each once, the `more` commands for the parts you
    present, then their `next` commands before describing or comparing them
    (never infer unread text, and if you only read part of a long section, say
    so); a part printed this turn is citable like the rest.
-   **The run folder** (`run_dir`; refreshed by every other run command):
    `knowledge.md`, `ideas.csv`, one report per idea under `high-potential/`,
    `non-viable/`, `unscored/`, and `summary.md`. Read these instead of asking
    the server again, but cite only from the commands above, run this turn.

## The knowledge base

Run `coscientist show knowledge` and:

-   summarize in your own words what the literature covers, quoting its
    `sources_cited` count, or the latest `knowledge_changed` count, and
    `sources_total` when it is higher;
-   present its data insights as the run states them. Present them only if it
    holds them: if they are absent and `more` does not name them, say the
    knowledge base has none and go on, and never write your own;
-   cite from the printed references;
-   ask whether to generate ideas, or to add literature on a focus in the user's
    words (`coscientist-runner`).

After literature was added, say what the new sources cover, and say plainly if
none is on the requested focus. If the text is in `not_yet`, the run has not
produced it yet.

## Ideas

-   **After generating:** read `ideas.csv`; say plainly that the ideas are not
    yet ranked. Their reviews start as they are written, so some may already
    have one (`review_say`). Give titles and one line each (see "Top ideas"
    below). Ask whether to rank them.
-   **After ranking:** present the survivors in rank order from `ideas.csv`,
    with how their reviews rated them (`review_say`; say plainly when none was
    rated high potential). If any ranked idea in `ideas.csv` has 0 or empty
    `matches`, say it was not compared (default rank, not a result) and offer
    one more ranking. Say how many the run has abandoned in total (from
    `materialized.idea_counts`, not only this ranking), give reasons only from
    `abandoned_because`, and name each idea in `abandoned_user_ideas`. Ask which
    ideas to evolve, or whether to write the report.
-   **After evolving:** when the user named the targets, run
    `coscientist ideas --id <target id>` for each and take its `children`
    (`children_note` says how to read them). When Co-Scientist chose the
    targets, the step does not list them: find the new ideas by the `parents`
    column of `ideas.csv`. Present those as the improved versions. Run
    `coscientist ideas --id <child id>` for each child and say whether it still
    contains what the user asked to drop, or lacks what they asked to keep: the
    engine may not follow a review. To compare a child with its parent, read
    both ideas' printed text or summary (following `more` if shortened) rather
    than inferring what the original lacked. Never say which step made a child
    unless the output says so. Then offer to rank again.
-   **Top ideas, or a line on each idea:** take the ranks, titles and
    `review_say` from the `ideas` rows. For a line on an idea run only
    `coscientist ideas --id <id> --section idea.summary`. Read an idea's full
    text only when the user asks to explain it.
-   **An idea in full:** `coscientist ideas --id <id>`. `withheld: true` means
    it was abandoned as unsafe and is not shown: say so and never guess its
    content.
-   With an express run (`tier_say` "an express run"), say its ideas come from
    the fastest tier.
-   If `ideas_capped` is set, say the idea list is capped.

## The report

Run `coscientist show summary`. If `more` lists parts, follow `more` and `next`
for `summary.top_ideas` (and `summary.conclusions` or `summary`, if listed);
read another part only if the user asks. Present the report in its own terms:
its recommendations and its reasons, with citations, and no numbers, reagents or
methods of your own. Every report returns `summary` (with or without
`conclusions`): if `summary.stale` names a step, say the report is out of date
(a step ran after it) and offer to write it again; without `stale`, it is
current. Give idea counts only as `materialized.idea_counts` totals. If the text
is in `not_yet`, the report has not been written. Give the report in the reply,
not as a file. Only when the user asks for a page or a file to open or share,
render it as one page with `coscientist-report`.

## Recording the user's reviews

Record a review or ask for deep verification only when the user asks for it in
this conversation: both write to the run. Offering is fine; sending is the
user's call.

-   `coscientist review --id <id> --text '<the user's words>'` (or `--text-file`
    for long text) records the user's critique or direction on an idea. Use
    their words, unchanged; a review is how the user steers ranking and
    evolving.
-   To tell the user what you recorded, quote the review's text from the output
    and add nothing.
-   Review only ideas that are not abandoned. The server accepts a review on an
    abandoned idea, and the CLI has no command that brings it back; tell the
    user.
-   `paused_by_user: true`: recorded, but the run is paused; ask whether to
    resume. `resume_error`: recorded; never repeat the call.
-   To act on a review, the next step is usually evolving that idea
    (`coscientist-runner`).

## Deep verification

Only when the user asks for it. Ranking already gives every idea its review, so
this is not a routine step. `coscientist review --id <id> --deep-verification`
has Co-Scientist review that one idea again, in the background: worth offering
when the user doubts an idea's review. The new review replaces the idea's
`reviews_summary` in `coscientist ideas --id <id>`, and in its report once the
folder is refreshed; a separate `deep_verification` appears only if the run
produces one. The server shows no pending or failed state: until the result
appears, say it has not arrived; if it is still missing after the next step
finishes, tell the user. Never summarize a review you have not read. A request
for an abandoned idea may be skipped silently: `review` prints `recorded: true`
and no new review appears. Warn the user before sending one.

## Tables and charts

In a table, give each idea its `ideas.csv` rank and only values from the run
(`review_score`, `win_rate`, `matches`, `review_say`). For charts and slides,
use `coscientist-report`.
