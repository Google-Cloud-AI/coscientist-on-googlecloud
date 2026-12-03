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

# Research plan format

`coscientist start --plan <run folder>/research-plan.md` turns this file into
the Co-Scientist goal. It is parsed, so the shape matters.

## How `start` reads it

The shape is in the skill's step 2.

Part                                                       | How `start` reads it
---------------------------------------------------------- | --------------------
`---` front matter                                         | Optional defaults: `tier` (`EXPRESS_RUN`, `STANDARD_RUN`, `EXTENDED_RUN`), `corpora` (`[pubmed, arxiv, biorxiv]`, a subset, or `none`), `web_search` (`true`/`false`), `data_stores` (`[]` or ids from `data-sources`); CLI flags override
`#` heading                                                | The run's title (unless `--title` is given)
`## 1. Research Challenge`                                 | The goal: the question the run researches
`###` headings under `## 2. Focus Areas`                   | One focus area each: the heading is its title, the text below its description
`*` or `-` bullets under `## 3. Preferences & Constraints` | One preference or constraint each; a wrapped bullet's next lines join it. Other text in this section is ignored

Only `## 1. Research Challenge` is required to start; focus areas and
preferences and constraints are optional, though they sharpen the run (one focus
area is enough; three to five is typical).

## Working the question with the user

1.  **From topic to challenge.** Ask what they want to find out, decide or
    explain. A challenge can be answered by a hypothesis that could be tested.
    -   Topic: "Cold adaptation." Challenge: "Which metabolic pathways permit
        sustained torpor in small mammals?"
    -   Topic: "Antibiotic resistance in hospitals." Challenge: "What mechanisms
        let carbapenem-resistant *Klebsiella* persist on hospital surfaces
        between cleanings, and which are open to intervention?"
2.  **Focus areas** are angles on the challenge that the user cares about: a
    mechanism, a population, a method, a competing explanation. Propose some
    from what the user said, and keep only those they accept.
3.  **Preferences and constraints** say what makes a result useful or rules it
    out: feasibility (budget, time, equipment, available models or cohorts),
    scope (species, disease stage, material class), novelty versus established
    evidence, safety or ethics limits. If the user has none, ask what would make
    a result useful; if they still have none, leave the section empty — a run
    can start without constraints.
4.  **Title**: a few words the user will recognize later among several runs.
