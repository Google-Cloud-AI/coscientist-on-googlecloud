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

# Suitability and workflow

## What Co-Scientist is

Google Co-Scientist Enterprise is a Google Cloud service that runs multi-agent
research on a scientific question. For one research question it:

1.  builds a **knowledge base** from the literature (web search plus PubMed,
    arXiv and bioRxiv by default): what is known and the data insights, with
    numbered sources;
2.  generates **ideas**: research hypotheses that address the question;
3.  **ranks** them: reviews each idea and ranks the ideas with pairwise
    comparisons, giving review scores and win rates, and abandons weak ideas;
4.  **evolves** chosen ideas into new, improved child ideas, which are ranked
    again;
5.  writes a **report**: a full cited summary comparing the top ideas, with
    recommendations and next steps.

Claims in the knowledge base, idea reports and report are linked to sources, and
Co-Scientist marks which claims it verified.

It runs in a Gemini Enterprise app on Google Cloud. From a coding agent, the
`coscientist` CLI drives it step by step, and the run's results are written to a
local run folder.

## Good fits

-   A **specific open scientific question** where new, testable hypotheses are
    wanted: a mechanism to explain, an intervention to find, a design to
    propose, a contradiction in the literature to resolve.
-   Questions with a **published literature** to ground on, especially in
    biology, medicine and the life sciences (PubMed, bioRxiv) or physics,
    mathematics, computer science and quantitative fields (arXiv).
-   Users who want to **steer**: read the literature summary first, critique
    ideas, choose which to evolve.
-   Early-stage research planning: generating and comparing candidate directions
    before committing lab or compute resources.

## Poor fits

-   **A fact lookup** or a single database query (a gene's function, a
    compound's properties): a search or a database answers it faster.
-   **A literature review or paper summary** only, with no hypotheses wanted.
-   **Analysis of the user's own data**: the `coscientist` CLI cannot add files
    to a run. Do not promise that the user's data will be used.
-   **A topic rather than a question** ("cancer immunology"): sharpen it first
    into one challenge.
-   **Work that needs code execution or experiments** to answer: Co-Scientist
    proposes hypotheses and ways to test them; it does not run the tests.
-   **Questions needing private or proprietary literature** not in the public
    corpora: the CLI cannot add it.
-   Anything needing a guaranteed answer by a deadline: steps take from minutes
    to hours depending on the tier.

## Sharpening a question

A research challenge is one specific question a hypothesis could answer.

Topic (too broad)     | Challenge
--------------------- | ---------
Cold adaptation       | Which metabolic pathways permit sustained torpor in small mammals?
Battery degradation   | What mechanisms drive capacity fade in silicon-anode lithium-ion cells under fast charging, and which could additives suppress?
Antibiotic resistance | How do carbapenem-resistant *Klebsiella* persist on hospital surfaces between cleanings, and which mechanisms are open to intervention?

The plan also takes focus areas (angles to explore) and preferences and
constraints (what makes a result useful or rules it out).

## How a run proceeds

-   The user and the agent write a research plan; the run starts only on the
    user's explicit go-ahead.
-   The run **pauses after every step**: the user reads the knowledge base
    before any ideas exist, decides when to generate and rank ideas, picks ideas
    to evolve, and decides when to write the report.
-   Each step runs on Google Cloud and takes from minutes to hours depending on
    the tier; the agent queues it and the user checks back.
-   A run can be paused and resumed, continued from another session or machine
    by its goal id, and forked: a fork starts a new run from the knowledge base
    and chosen ideas of an existing one.
-   The run's results can be rendered as a single HTML page from its files.
