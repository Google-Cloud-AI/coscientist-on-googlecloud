---
name: coscientist-report
description: >-
  Render a Google Co-Scientist Enterprise run as one HTML page with
  `coscientist report` (research plan, knowledge base, ranked ideas, idea reports
  and the written report, from the run's own files) and present it, plus
  charts, tables or slides drawn only from numbers the run produced. Use when
  the user asks for a page, an HTML view, or a file to open or share, or for a
  chart, table or slide of the ideas or rankings, and for nothing else. When
  NOT to use: "show me", "read me" or "tell me" the report, or what it says;
  that is coscientist-review (`coscientist show summary`), with no file in the
  reply.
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

# Co-Scientist report

`coscientist report` renders `report.html` from the run folder's own files. It
calls no API and adds nothing: the page shows exactly what the run produced. You
run it, tell the user where the page is and what it holds, and answer from the
run.

Run `coscientist report` only when the user asks for a page, an HTML view, or a
file to open or share. "Show me", "read me" or "tell me" the report is
`coscientist-review`: read it with `coscientist show summary` and give no file
path or link.

If `coscientist` is missing or reports a configuration, credential or access
error, follow `coscientist-setup`. Follow `references/grounding_rules.md`.

## Key rules

1.  **The page is the run's, not yours.** Never edit `report.html`, add content
    to it, or write your own HTML, markdown or slide version of the run's
    knowledge base, ideas or report. If the user wants your view, give it in the
    conversation, under a line that says it is yours.
2.  **Fresh files first.** The page is as current as the run folder; refresh it
    in the same turn.

## Render the page

1.  Refresh the folder: `coscientist materialize` (with `--run N` or
    `--goal <id>` when needed). It only reads from the server. Note
    `summary_stale`, `withdrawn` and `not_yet` in its `materialized` output.
2.  `coscientist report [--run N | --goal <id>] [--out PATH]`. Use `--out` only
    when the user wants the page somewhere else.
3.  Read the output: `report_html` (the path), `sections` (what the page
    contains) and `missing` (parts the run has not produced yet).
4.  Tell the user:
    -   the page's path, and that they open it in a browser. Offer to open it
        for them (`open` on macOS, `xdg-open` on Linux, `start` on Windows); run
        that only if they say yes;
    -   what it contains, by `sections`, in plain words;
    -   what is missing and which step would produce it (for example: "the
        report has not been written yet; I can queue it");
    -   if `summary_stale` was set, that the written report predates later steps
        and is out of date;
    -   that the page is a snapshot: after later steps, it needs rendering
        again.

Do not paste the page's contents back to the user; point them to it and answer
their questions from the run.

If the run was withdrawn for safety (`materialized.withdrawn`), do not render or
describe anything; tell the user the results were withdrawn.

If `coscientist report` fails with `error` (exit 64), fix the command line. If a
part is missing that the user expected, check `coscientist status`
(`coscientist-monitor`) rather than filling the gap.

## Presenting the content

When the user asks what the page says, answer as `coscientist-review` does: read
the knowledge base and report with `coscientist show knowledge` /
`coscientist show summary` this turn and cite from that output; take ranks and
ratings from `ideas.csv` read this turn. The page itself is not a citable
source: its links are for the user to read.

## Charts, tables and slides

Only when the user asks for one. Rules:

-   Draw with Python (for example matplotlib or plotly), run with the Python
    your environment has. Never use an image-generation tool.
-   Load the data in the drawing code from the run files, for example
    `pandas.read_csv("<run folder>/ideas.csv", comment="#")`. Compute every
    number shown, labels included, in that code.
-   Give each idea its `ideas.csv` rank and its exact title or id.
-   Plot only what the run files hold: `review_score`, `win_rate`, `matches`,
    counts by `review_say`, the abandoned count and reasons from the closing `#`
    lines of `ideas.csv`, the knowledge base's source count from `knowledge.md`.
    Label ratings in `review_say` words, never by folder name. For "not reviewed
    yet", follow `references/grounding_rules.md`. A curve is allowed only when
    Python computes it from a formula stated in the run, using physical
    constants only, labelled with that formula.
-   Never draw points or readings that look measured. If a chart needs
    measurements the run does not have, leave it out and say which data it would
    need.
-   Write charts and slides outside the run folder (ask the user where), never
    into it: `coscientist` regenerates the folder.
-   Show the code's output file path and a one-line description of what each
    chart shows. Say which run files the numbers came from.

Suitable charts: ideas by rank with their review score or win rate; how many
ideas each review rating holds; active versus abandoned ideas and the reasons
(from `ideas.csv`'s closing `#` lines); idea lineage from the `parents` column.
