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

# Co-Scientist on Google Cloud: agent skills and CLI

**Agent skills and the `coscientist` CLI for running [Google Co-Scientist Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/co-scientist) from a coding agent such as Antigravity or the Antigravity CLI.**

Co-Scientist works on a research question with you: it builds a knowledge base
from the literature, generates research ideas, reviews and ranks them, improves
the ones you choose, and writes a report. With these skills your agent drafts
the research plan with you, starts the run only when you say so, stops after
every step so you decide what happens next, and presents the results with their
sources.

> **Private preview, allowlisted projects only.** Co-Scientist Enterprise is in
> private preview. Only Google Cloud projects that Google has allowlisted can
> use its API. If your project is not allowlisted, contact your Google Cloud
> account team. The API, the CLI, and the skills may change without notice.

Co-Scientist is a research tool. AI can be inaccurate; double check it. Consult
a professional for medical advice or diagnosis.

This skill file permits you to access CoScientist, a Google Cloud offering. Your
usage of CoScientist via this skill file is subject to the Google Cloud terms
applicable to CoScientist. See
[CoScientist documentation](https://docs.cloud.google.com/gemini/enterprise/docs/co-scientist).

Co-Scientist is a Generative AI Preview offering, subject to the "Pre-GA
Offerings Terms" of the Google Cloud
[Service Specific Terms](https://cloud.google.com/terms/service-terms), and the
[Additional Terms for Generative AI Preview Products](https://cloud.google.com/terms/genai-preview-products).

## What is in this repository

| Path | What it is |
| --- | --- |
| [`skills/`](skills/) | Eight agent skills (see below) |
| [`skills/coscientist_cli/`](skills/coscientist_cli/) | The `coscientist` CLI: Python 3.10 or newer, standard library only |
| [`skills/pyproject.toml`](skills/pyproject.toml) | Packaging for installing `coscientist` with `uv`, `pipx`, or `pip` |

| Skill | What it does |
| --- | --- |
| [`coscientist`](skills/coscientist/) | Entry point: finds where you are and chains the other skills |
| [`coscientist-setup`](skills/coscientist-setup/) | Checks credentials and chooses the project, location, and Gemini Enterprise app |
| [`coscientist-research-plan`](skills/coscientist-research-plan/) | Works your question into a research plan and starts the run on your explicit yes |
| [`coscientist-runner`](skills/coscientist-runner/) | Queues steps: knowledge base, ideas, ranking, improvement, report |
| [`coscientist-monitor`](skills/coscientist-monitor/) | Reports how a run is doing, once, when you ask |
| [`coscientist-review`](skills/coscientist-review/) | Presents the knowledge base, ideas, rankings, and report with citations |
| [`coscientist-report`](skills/coscientist-report/) | Writes the run as one HTML page |
| [`coscientist-consultant`](skills/coscientist-consultant/) | Answers questions about what Co-Scientist can and cannot do |

## Prerequisites

1.  `git` and [uv](https://docs.astral.sh/uv/getting-started/installation/)
    (installs the CLI and Python 3.10+ if needed; building from source needs
    network access for `hatchling`, while the CLI has no runtime dependencies).
2.  The [Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk),
    signed in with Application Default Credentials:

    ```shell
    gcloud auth application-default login
    ```

3.  A Google Cloud project **allowlisted for Co-Scientist Enterprise**, with a
    Gemini Enterprise app that has Co-Scientist enabled, and a Gemini Enterprise
    license for your account. Your Google Cloud account team sets up the
    allowlist.

## Install

### 1. The `coscientist` CLI

```shell
uv tool install "git+https://github.com/Google-Cloud-AI/coscientist-on-googlecloud.git#subdirectory=skills"
coscientist version
```

Puts `coscientist` on `PATH` (run `uv tool update-shell` once if needed). Update
with `uv tool upgrade coscientist-cli`. `pipx install` and `pip install` (inside
a virtual environment) accept the same URL.

### 2. The skills

Copy `skills/coscientist` and the seven `skills/coscientist-*` folders into your
agent's skills folder, then start a new agent session. In the commands below,
set `SKILLS_DIR` to that folder; the value shown is Antigravity's (macOS /
Linux; on Windows use `Copy-Item -Recurse`):

```shell
SKILLS_DIR=~/.gemini/config/skills
git clone https://github.com/Google-Cloud-AI/coscientist-on-googlecloud.git ~/coscientist-on-googlecloud
mkdir -p "$SKILLS_DIR"
cp -R ~/coscientist-on-googlecloud/skills/coscientist ~/coscientist-on-googlecloud/skills/coscientist-* "$SKILLS_DIR"/
```

The skills run `coscientist`, so allow your agent to run it.

## Get started

Ask your agent, for example:

-   "Set up Co-Scientist and check which research tiers I can start." The agent
    asks for your project, location, and Gemini Enterprise app, and runs
    `coscientist check`, which only reads.
-   "Help me plan a Co-Scientist run on drugs that could be repurposed for
    idiopathic pulmonary fibrosis." The agent writes a research plan and shows
    it to you before anything starts.
-   "Show me the top ideas and the report of my last Co-Scientist run." Reading
    results never starts new research.

Each step takes from minutes to hours, depending on the tier. Runs use the
Co-Scientist quota of the project that holds the app; the agent confirms the
tier with you before it starts a run.

## How the CLI works

Every `coscientist` command prints one JSON object and returns without waiting
for a step to finish, except `coscientist wait`, which waits for a step to end
or the run to change state (default 540 s, max 3600 s). Runs live on Google
Cloud and mirror into `coscientist/run-<N>/` with `research-plan.md`,
`knowledge.md`, `ideas.csv`, idea reports, `summary.md`, and
`research-report.html`. `coscientist report` writes `report.html`. Run
`coscientist --help` and `coscientist <command> --help` for the commands.

Settings come from flags, then `COSCIENTIST_*` environment variables, then the
config file written by `coscientist config set`
(`~/.config/coscientist/config.json`); see
[`skills/coscientist-setup/references/local_cli.md`](skills/coscientist-setup/references/local_cli.md).

## Data and privacy

The CLI sends your research plan, steps, reviews, and seeded ideas to the
Discovery Engine API in your Google Cloud project, authenticated with your own
`gcloud` credentials, and writes the results to the run folder on your machine.
It sends nothing anywhere else.

## Security

To report a security issue, see [SECURITY.md](SECURITY.md).

Eligibility for the [Google Open Source Software Vulnerability Rewards
Program](https://bughunters.google.com/open-source-security) is determined by the [Google Open Source Software Vulnerability Reward Program Rules](https://bughunters.google.com/about/rules/open-source/google-open-source-software-vulnerability-reward-program-rules).

## Getting help

Product docs: [Co-Scientist agent overview](https://docs.cloud.google.com/gemini/enterprise/docs/co-scientist).
For questions, access, and feedback, contact your Google Cloud account team.

## Contributing

This project is not accepting external contributions. [CONTRIBUTING.md](CONTRIBUTING.md)
holds the contributor license agreement terms that apply should this change.

## License

You may use, copy, modify, and distribute this code under the terms of the
Apache License 2.0; see [LICENSE](LICENSE). Your use of the Co-Scientist
Enterprise service itself is governed by the Google Cloud terms above.
