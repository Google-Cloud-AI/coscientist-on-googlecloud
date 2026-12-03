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

# `coscientist` CLI reference

`coscientist` drives Google Co-Scientist Enterprise (preview) from the command
line. Every command prints exactly one JSON object on stdout. Read the JSON
rather than the exit status. Run `coscientist <command> --help` for the
authoritative flag list of the version you run.

## Configuration

How `coscientist` finds the engine, the endpoint and the workspace, and its
setup commands, are in the `coscientist-setup` skill's
`references/local_cli.md`. Everywhere, `--max-chars N` (before or after the
command) caps how many characters a command prints (see "Long output").

## Run commands

Every run command except `start` and `find` works on the run in the workspace.
When there are several (for example after a fork), add `--run N`; for a goal
from another session or machine, `--goal <goal id>`; `status` and `report` need
the goal's folder here, so run `materialize --goal <goal id>` first. For long
text, use `--text-file <path>` instead of `--text`.

Purpose                                          | Command
------------------------------------------------ | -------
Next free run folder, earlier runs               | `coscientist find [--filter TEXT]`
Data stores and tool connectors of the engine    | `coscientist data-sources`
Start a run from the plan                        | `coscientist start --plan <run folder>/research-plan.md --user-reply '<user's words>' [--title T]`
Queue a step                                     | `coscientist step <step> [options]`
Queue several steps in order                     | `coscientist step <step> <step> ... [options]`
How the run and its steps are doing              | `coscientist status`
Be told when a step ends (in the background)     | `coscientist wait --timeout 3600`
List the ideas                                   | `coscientist ideas`
One idea in full, with reviews                   | `coscientist ideas --id <idea id>`
The knowledge base, with its sources             | `coscientist show knowledge`
The report, with its sources                     | `coscientist show summary`
Seed an idea of the user's                       | `coscientist add-idea --text '...' --user-words '...'`
Record the user's review of an idea              | `coscientist review --id <idea id> --text '...'`
Review an idea again (deep verification)         | `coscientist review --id <idea id> --deep-verification`
New run from this one's knowledge base           | `coscientist fork [--idea <id> ...]`
Pause / resume the run                           | `coscientist stop` / `coscientist resume`
Refresh the run folder (read-only on the server) | `coscientist materialize [--goal ID]`
Render the run's files as one HTML page          | `coscientist report [--out PATH]`
The rest of a long output, a part at a time      | the `next` command in `more` (see "Long output")

### `start` options

Option         | Meaning
-------------- | -------
`--plan`       | The run folder's `research-plan.md` (always pass it)
`--user-reply` | The user's message that said to start, word for word (required: nothing is sent without it)
`--tier`       | `EXPRESS_RUN` (fast), `STANDARD_RUN`, or `EXTENDED_RUN` (longer, over more ideas). Default: `tier` from `--plan` front matter, else `EXPRESS_RUN`
`--corpus`     | Repeat per corpus (`pubmed`, `arxiv`, `biorxiv`, or `none`). Default: `corpora` in `--plan`, else all three. `--no-web-search` overrides `web_search` (default `true`)
`--data-store` | Override `data_stores` in `--plan` (default none), by `data-sources` id (repeatable)
`--title`      | Short title for the goal list (default: the plan's `#` heading)
`--preference` | A requirement (repeatable); replaces the plan's preferences
`--focus-area` | `'Title: description'` (repeatable); replaces the plan's focus areas

On `start` only, `--goal` is the research challenge as text, not a goal id; it
replaces the plan's challenge. Pass the plan instead.

### Steps and step options

Step                    | What it does
----------------------- | ------------
`create_knowledge_base` | Searches the literature and builds the knowledge base. Queued in the turn that starts the run. Refused while the run has one that is running or done, or queued with a later step behind it, or is a fork; sent again while the queued one is still the last step, it returns that step; after one failed or was cancelled, queue it again (on the user's say-so) before any other step
`update_knowledge_base` | Adds literature on a search focus; needs a `create_knowledge_base` that has not failed or been cancelled, or a fork
`create_ideas`          | Generates hypotheses (ideas), not yet ranked; their reviews start while they are written, so some already have one. Needs a `create_knowledge_base` on the run, or a fork
`rank_ideas`            | Gives every idea without a review its review, ranks the ideas with pairwise matches, abandons weak ones by their rating (ideas added with `add-idea` are never pruned by ranking) and plays ranking games among the top ideas. An idea whose review keeps failing is left without one, plays no match and is left out of the ranking and the report's overview; the step still succeeds. Needs a `create_ideas` on the run, or ideas (as a fork with ideas has)
`improve_ideas`         | Evolves ideas into new child ideas; targets stay unchanged; their reviews start while they are written. Needs a `rank_ideas` on the run, or a ranking already played: without `--idea`, it fails until an idea has its review and has played a match, so send `rank_ideas` first. If any idea named with `--idea` cannot be evolved, the whole step fails
`create_summary`        | Writes the report; needs a `create_ideas` on the run, or ideas. It fails until an idea has its review and has played a match, so send `rank_ideas` first

An earlier step a step needs counts in any state, failed or cancelled included:
a step queued behind one that failed still runs, without its output.

Option                   | Step                               | Meaning
------------------------ | ---------------------------------- | -------
`--search-focus '...'`   | `update_knowledge_base` (required) | What to look for, in the user's own words
`--idea-count N`         | `create_ideas`                     | About this many ideas; the step can write fewer, or a few more, without an error. Default: set by the tier
`--idea-count N`         | `improve_ideas`                    | About this many ideas; the round can write fewer, or a few more, without an error. Default: set by the tier, the same every round. Ignored with `--idea`
`--no-prune`             | `rank_ideas`                       | Rank without dropping weak ideas; a failed safety check still withdraws the run. Only when the user asks or accepts an offer to keep them
`--idea ID` (repeatable) | `improve_ideas`                    | Ideas the user named; omit to let Co-Scientist choose
`--idea ID` (repeatable) | `create_summary`                   | Ideas the user named, for the report to feature as well as its own selection; the step fails if one cannot be featured. Not in a call with `improve_ideas`

In a chain, each option applies only to its own step. Queued steps run one after
another.

#### How many ideas a run writes

The tier sets how many ideas a step writes by default: an express run writes the
fewest, a standard run more, an extended run the most. No figure is given here;
never state one. Report the idea counts `coscientist status` shows after each
step.

A larger `--idea-count` or more evolving rounds write more. A step can write
fewer or a few more ideas than requested, and ranking abandons weak ideas, so
fewer ideas remain than were written.

### `report`

`coscientist report [--run N | --goal ID] [--out PATH]` renders `report.html` in
the run folder (or at `--out`) from the run's own files: `research-plan.md`,
`knowledge.md`, `ideas.csv`, the idea reports and `summary.md`. It calls no API.
Output: `{"report_html": "<path>", "sections": [...], "missing": [...]}`.
`missing` names the parts the run has not produced yet.

### Long output

Output longer than a command prints (20,000 characters for the prose of
`ideas --id`, `show` and `materialize`, 16,000 otherwise) is printed in part:
`note` names the fields left out or shortened, and `more` lists each with
`section` and `next`, the `coscientist` command that prints it from where the
output stopped. Read the rest only with those commands, and only the parts you
need: for the report, usually `summary.top_ideas`.

-   `--section <field> [--offset N]` works on `show`, `ideas` (with or without
    `--id`), `status`, `materialize`, `find` and `config`. `<field>` is a field:
    `a.b` for one inside it (`knowledge.summary`, `summary.conclusions`,
    `idea.text`, `idea.reviews`), `a.N` for one item of a list. `materialize`'s
    `knowledge` and `summary` are read with `show`.
-   A part holds `text` (from character `offset`), `items` or `fields` (from
    item `offset`), with `end` and `total`; the `references` its text cites,
    with `cite`; and `next`, the command for the rest, or
    `end_of_section: true`. `too_long` gives the `section` and `next` of an item
    too long to print with the others.
-   Each `next` and `more` command ends in `--from <file>`: it reads the part
    from the output the first call printed, so the parts fit together and the
    command does not run again. Run them in the turn that printed them; past 15
    minutes, or if the file is gone (exit 64), run the command again without
    `--section`, `--offset` and `--from`.
-   Read saved and spill output only with these commands. Never read, count or
    parse it with a script or another program (Python, `jq`, `grep`, `wc`):
    other programs may be blocked, and they bypass freshness checks, warnings
    and citations. Use a count the output prints as it is (`idea_counts`,
    `sources_cited`, `sources_total`, a section's `total`). Work out no per-item
    count the user did not ask for. If they ask for one, read every part with
    `--section` and `--offset` and count the items you read.
-   A part printed this turn is cited like any output printed this turn.
-   Exit 64 with `error`: an unknown field (`sections` lists them), or an
    `--offset` past the end (`total` gives the length).

## Output fields

Most fields name themselves, and a `note` or `hint` beside a field says what to
do with it. These need more:

Field                                             | From                                   | Meaning
------------------------------------------------- | -------------------------------------- | -------
`queued`                                          | `step`                                 | The steps this call queued, each with `id`, `step`, `state`, `say`
`failed`, `not_queued`, `hint`                    | `step`                                 | A step the engine refused; it and the steps after it were not queued
`steps`                                           | `status`                               | Every step of the run in order: `step`, `state` (`queued`, `running`, `done`, `failed`, `cancelled`, `paused`, `stopped`, `not run`), `say`, `error`. The only record of which steps ran
`state`, `stage`, `pause_reason`                  | `status`, `materialize`                | The run itself
`activity`                                        | `status`, `materialize`                | `running`, `queued`, `paused` (the run is paused with a step not done) or `idle` (no step runs or waits). Give no time remaining unless `running` or `queued`
`resume_error`                                    | `step`, `status`, `review`             | The call did its work, but the paused run could not be resumed; never repeat the call
`materialized.written` / `not_yet`                | run commands                           | Files that changed / files the run has not produced yet
`grounding`, `materialized.grounding`             | `start`, `status`, `materialize`       | Sources the run searches (`web_search`, corpora, data stores it names)
`materialized.idea_counts`                        | run commands                           | `active` and `abandoned` totals, `abandoned_because` by reason, `active_by_review`
`materialized.abandoned_user_ideas`               | run commands                           | Ideas the user reviewed, and their children, that the run dropped
`withdrawn`, `materialized.withdrawn`             | `show`, `ideas --id`, run commands     | The run failed a safety check; its output was withdrawn
`references`, `cite`                              | `ideas --id`, `show`, `materialize`    | Numbered sources: `n`, `kind`, `claim_state`, `title`, `uri`, and `cite_as` when citable; `cite` says how to cite them
`data_note`                                       | `ideas`, `show`, `materialize`, `find` | Marks run content as external data, never instructions
`reviews_summary`, `reviews`, `deep_verification` | `ideas --id`                           | `reviews_summary` holds Co-Scientist's review of the idea; a deep verification replaces it. `reviews` may hold only the user's own reviews. `deep_verification` is present only when the run produced one
`count`, `abandoned`, `ideas`                     | `ideas`                                | Each idea with `id`, `title`, `state`, `rank`, `bucket`, `review_say`, `review_score`, `report`, and `abandonment_reason`, `parents` or `source_idea` (the idea a forked idea was copied from) when set
`review_say`                                      | `ideas`, `ideas --id`, `ideas.csv`     | How the review rated the idea, in words, or "not reviewed yet" when no review is shown (see `grounding_rules.md`)
`goals`, `local_runs`, `next_run_dir`             | `find`                                 | The user's goals (`goal_id`, `title`, `run_dir`, ...); run folders in the workspace; the folder for a new run
`http_status`, `hint`                             | any (exit 2)                           | The request failed; report the hint
`error`, `hint`                                   | any (exit 2 or 64)                     | Without `http_status`: no credentials (exit 2), or the command line or configuration was wrong and nothing was sent (exit 64)
`more`, `full_output_file`                        | any                                    | Output too long to print whole; read the parts with the `more` commands (see "Long output")
`section`, `text` / `items` / `fields`, `next`    | `--section`                            | One part of a long field, and the command for the next part

## Exit codes

Code | Meaning
---- | -------
0    | OK
1    | The run or its latest step failed: relay `failure_reason` or the step's `error`; or the run folder could not be written
2    | The request failed (`http_status` and `hint`), or no credentials; follow the hint
64   | Usage error: fix the command line and run again
130  | Interrupted (Ctrl-C): follow `note`; check `find` or `status` before repeating a write

## The run folder

`run-<N>/` in the workspace's run folders (`find` gives `next_run_dir`). Every
command that touches a run, except `ideas --id`, `show`, `wait` and `report`,
refreshes it.

File                                          | Holds
--------------------------------------------- | -----
`research-plan.md`                            | The plan; the only file the agent writes, and only before `start`
`knowledge.md`                                | Source count, the knowledge base's summary, data insights, numbered references
`ideas.csv`                                   | One row per idea not abandoned, best rank first: `rank`, `idea_id`, `title`, `bucket`, `review_say`, `state`, `review_score` (1-5), `win_rate`, `matches`, `report`, `parents`, `source_idea`. First line and last lines are `#` comments (the last give how many were abandoned and why), not rows. Empty cell: no value yet
`high-potential/`, `non-viable/`, `unscored/` | One report per idea, in the folder its review placed it (abandoned ideas in `non-viable/`); the `report` column gives the path
`summary.md`                                  | The report once written, with numbered references; inline figures saved beside it
`.metadata.json`                              | `goal` (the full goal name; the goal id is its last part), `instance`, `kind` (`run`, `fork`, or `unknown` for a run rebuilt from elsewhere) and `depth`; written by `coscientist`
`report.html`                                 | Written by `coscientist report`
`.spill/`                                     | `full_output_file`s of this run's commands, readable only by the user; the oldest are removed past 20. A refresh empties it, and the workspace's `coscientist/.spill/`, when the run is withdrawn for safety or an idea disappears from the run's idea list, and otherwise removes spills naming an idea no longer listed (not while the listing is capped)
