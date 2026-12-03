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

# Access troubleshooting

How to read a failed `coscientist check`, or an exit code 2 (`http_status` with
a `hint`) from any `coscientist` command, and who can fix it. Always report the
`hint` first: it is written for the user. This table explains the usual causes.

For the "You, with the user" rows, run the `coscientist config` commands with
the user as in setup section 3. For the "You" row, run the same command again
where it can read the config file before you report its hint. The agent cannot
do any other fix in the "Who acts" column: explain, give the command or console
page, and wait.

Symptom                                                                   | Likely cause                                                                                                                              | Who acts                                  | What to tell the user
------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------- | ---------------------
Config check fails: project, location or engine missing                   | `coscientist` is not configured                                                                                                           | You, with the user                        | Run `coscientist config engines`, then `coscientist config set` (setup section 3)
Values not set and "config file not found" after a successful setup       | The command could not see the config file (for example it ran in a sandbox)                                                               | You                                       | Run the same command again outside the sandbox (setup, "Running `coscientist`"); do not ask for the values again
Credentials check fails; "no usable Application Default Credentials"; 401 | No Application Default Credentials, or they expired                                                                                       | The user                                  | Run `gcloud auth application-default login` in your terminal
"The gcloud CLI was not found"; `gcloud: command not found`               | gcloud CLI not installed                                                                                                                  | The user                                  | Install it from https://docs.cloud.google.com/sdk/docs/install-sdk
403 or 404 from Co-Scientist, hint mentions access or the account team    | The project is not allowlisted for the Co-Scientist preview, Co-Scientist is not enabled on this app, or `--engine`/`--location` is wrong | Google Cloud account team / You           | Run `coscientist check`; if the engine exists, Co-Scientist Enterprise is in private preview: ask your Google Cloud account team to enable it for project `<P>` and app `<engine>`
403 `SECURITY_POLICY_VIOLATED`, "prohibited by organization's policy"     | A VPC Service Controls perimeter blocks requests from where `coscientist` runs                                                            | The user, or the project's admin          | The request came from outside the project's security perimeter. Run it from inside the perimeter, or ask the project's admin
403 "not entitled to run the CoScientist default agent"                   | The Co-Scientist agent is not enabled in this app, not shared with the user, or `--engine`/`--location` is wrong                          | Gemini Enterprise admin / You             | Run `coscientist check`; if the engine exists, ask the app's Gemini Enterprise admin to enable Co-Scientist and give you access
404 engine not found                                                      | Wrong engine id, location or project                                                                                                      | You, with the user                        | Re-run `coscientist config engines` in each location and pick the right app
403 mentioning a license or subscription                                  | The user has no active Gemini Enterprise license on this app                                                                              | Gemini Enterprise admin                   | Ask your Gemini Enterprise admin to assign you a license for this app
403 `PERMISSION_DENIED` naming a `discoveryengine.*` permission           | The user lacks a Discovery Engine IAM role on the project                                                                                 | Project admin                             | Ask a project admin to grant you a Discovery Engine role that lets you use the app
403 naming `serviceusage.services.use`                                    | No permission to bill quota to the quota project                                                                                          | Project admin                             | Ask for `roles/serviceusage.serviceUsageConsumer` on the quota project, or unset `COSCIENTIST_QUOTA_PROJECT` and clear a saved one with `coscientist config set --quota-project ""`
403 `SERVICE_DISABLED` or "API has not been used in project"              | The Discovery Engine API is disabled                                                                                                      | Project admin (or the user, if permitted) | Enable it: `gcloud services enable discoveryengine.googleapis.com --project <P>`
429 `RESOURCE_EXHAUSTED`; `check` shows a tier not startable              | Quota for that tier is used up                                                                                                            | The user / account team                   | Choose a startable tier, try later, or ask the account team about quota
DNS failure, connection refused, timeout                                  | Network or proxy                                                                                                                          | The user                                  | Check the network or proxy; this is the only network-problem case

## Notes

-   `coscientist check` reports which tiers can start now (`tiers[].startable`).
    A tier that is not startable cannot be used for a new run at the moment; it
    does not mean the project lacks access to Co-Scientist.
-   Do not retry a failed access check with other projects or apps on your own.
    Ask the user.
-   Do not state prices or quota amounts; the account team can.
-   If the user's organization has a support contact for Google Cloud, they can
    use it too, but access to the preview itself goes through the account team.
