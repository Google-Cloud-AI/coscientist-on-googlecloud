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

# Access and preview

## Private preview

Co-Scientist Enterprise is in **private preview**. Only Google Cloud projects
that Google has allowlisted can call it. A project that is not allowlisted gets
a permission or not-found error from the API, even with the `coscientist` CLI
installed.

To get access, the user asks their **Google Cloud account team**. The account
team is also the contact for pricing, quotas, which tiers are available, and
feedback.

The API is a preview and may change.

## What a user needs

An allowlisted Google Cloud project with billing, a Gemini Enterprise app with
Co-Scientist enabled and shared with the user, a license, IAM roles and the API
enabled. The full list, who provides each, and how to check access with
`coscientist check` are in `coscientist-setup`.

## Costs

-   Runs consume the project's Co-Scientist quota and billing. Longer tiers do
    more work.
-   No prices are documented in these skills. Do not estimate them; refer the
    user to the account team.
-   Read-only commands (`coscientist find`, reading ideas or the knowledge base,
    rendering the report page, and `coscientist check`) do not start any
    research.
-   `coscientist status` can: it starts a goal that was created but never
    started, and resumes a run that paused itself with steps still queued.

## Data

-   `coscientist` sends the research plan, reviews and seeded ideas the user
    approves to Co-Scientist in the user's Google Cloud project, on the user's
    behalf.
-   Results are written to a run folder in the workspace
    (`coscientist/run-<N>/`).
-   The user's local files are not uploaded unless they are part of what the
    user asks to send (for example a review read from a file).
-   **A run calls only tools declared read-only.** It calls only connected tools
    that are enabled, need no user approval, and that the connected server
    declares read-only (Gemini Enterprise records the same declaration); a tool
    not declared read-only is never called.
