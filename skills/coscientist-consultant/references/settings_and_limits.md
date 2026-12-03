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

# Settings and limits

## Tiers

Chosen when the run starts; fixed afterwards.

Tier           | Plain name      | Character
-------------- | --------------- | ---------
`EXPRESS_RUN`  | an express run  | The fastest; good for trying the flow or a first pass
`STANDARD_RUN` | a standard run  | The standard run
`EXTENDED_RUN` | an extended run | A longer run over more ideas

Without `--tier`, `start` uses `EXPRESS_RUN`.

-   The tier sets how many ideas a step writes by default: an express run writes
    the fewest, a standard run more, an extended run the most, and a longer run
    takes longer. No figure is documented here; do not state one. The user can
    ask for a number of ideas per step and for more evolving rounds. Report the
    idea counts `coscientist status` shows after each step.

-   A step takes from minutes to hours depending on the tier. No exact durations
    are documented here; do not state any.
-   Runs consume the project's Co-Scientist quota and billing. Prices are not
    documented here; the Google Cloud account team has them.
-   Which tiers can start now in the user's project: `coscientist check` lists
    them (`tiers[].startable`).

## Literature corpora

-   By default a run grounds on **web search**, **PubMed**, **arXiv** and
    **bioRxiv**. A run can be narrowed to a subset, to web search alone, or
    without web search (keeping a corpus or a data store). Then the knowledge
    base draws only on those corpora and any data stores it names, but other
    steps can still use the web. Where a project cannot turn web search off yet,
    such a run is not started.
-   For questions outside biology and medicine (computer science, physics,
    mathematics), narrowing to arXiv usually helps.
-   A fork keeps the sources of the run it came from.

## Steering levers

Lever                                                               | When                                         | Effect
------------------------------------------------------------------- | -------------------------------------------- | ------
Research plan (challenge, focus areas, preferences and constraints) | Before the run starts                        | The run's whole brief. **Fixed once the run starts**; a different question needs a new run
Search focus                                                        | Once the knowledge base step has not failed  | Adds literature on that focus. Fails if nothing new is found
Review of an idea                                                   | Any time an idea exists and is not abandoned | The user's critique or direction; guides ranking and evolving. The engine may not follow it fully
Seeded idea                                                         | After the run starts                         | Adds the user's own idea, to be reviewed and ranked with the rest; never pruned by ranking (children evolved from it can still be pruned, and safety checks still apply)
Ideas to evolve                                                     | Evolving step                                | The user names ideas, or lets Co-Scientist choose
Keep weak ideas                                                     | Ranking step                                 | Ranking without dropping weak ideas; a failed safety check still withdraws the run
Idea count                                                          | Generating step                              | About this many ideas; the step can write fewer or a few more, so a number is **not guaranteed**
Idea count                                                          | Evolving step, no ideas named                | About this many ideas; the round can write fewer or a few more. Ignored when the user names ideas

The `coscientist` CLI gives steps **no other free-text steering**: it cannot
pass a step arbitrary instructions. The CLI lets the user name ideas for the
report to feature (`step create_summary --idea`), alongside Co-Scientist's own
selection; the Co-Scientist API can also steer a report with user constraints,
which the CLI does not expose.

## Other limits

-   **The CLI cannot bring back an abandoned idea.** Ranking abandons weak ideas
    unless told not to drop them; ideas the user added themselves are never
    pruned by ranking.
-   **Evolving creates new ideas**; the original stays unchanged.
-   **Forks** copy the knowledge base and chosen ideas into a new run; the
    carried ideas get new ids, keep their review scores and need ranking before
    evolving; the CLI shows which original each was copied from.
-   A run started in the Co-Scientist web app (not step by step) can be read but
    takes no steps, reviews or seeded ideas from the CLI.
-   Ideas or runs that fail a safety check are withdrawn and not shown.
-   The idea list shown is capped (200 ideas) for very large runs.
-   Asking for deep verification of an idea has Co-Scientist review that idea
    again, in the background. It shows no pending or failed state; the new
    review replaces the idea's review summary when ready. Ranking already
    reviews every idea.
-   The API is a preview and may change.
