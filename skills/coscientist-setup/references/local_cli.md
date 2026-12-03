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

# The `coscientist` CLI

Configuration and setup commands of the `coscientist` CLI. The run commands,
their output and the run folder are in the `coscientist-runner` skill's
`references/cli_reference.md` (the monitor and review skills have the same
file).

## Configuration

### Flags

Accepted before or after the command.

Flag              | Meaning
----------------- | -------
`--project`       | Google Cloud project id that holds the Gemini Enterprise app
`--location`      | `global`, `us` or `eu`: the app's location
`--collection`    | Collection id (default `default_collection`)
`--engine`        | Engine (app) id, or the full `projects/.../engines/<id>` name
`--endpoint`      | API base URL override (normally derived from the location). Only Discovery Engine hosts on `https://` are accepted (plus `localhost`, `127.0.0.1` and `::1`, over `http://` too, for local development), since every request carries the user's access token; set it only to a value the user gave
`--quota-project` | Project billed for API quota (default: the engine's project)
`--workspace`     | Directory that holds `coscientist/run-<N>/` (default: the current directory)
`--max-chars`     | Print at most this many characters; the rest is read in parts (see "Long output" in the `coscientist-runner` skill's `references/cli_reference.md`)

### Environment variables

Variable                    | Meaning
--------------------------- | -------
`COSCIENTIST_PROJECT`       | Same as `--project`
`COSCIENTIST_LOCATION`      | Same as `--location`
`COSCIENTIST_COLLECTION`    | Same as `--collection`
`COSCIENTIST_ENGINE`        | Same as `--engine`
`COSCIENTIST_ENDPOINT`      | Same as `--endpoint`
`COSCIENTIST_WORKSPACE`     | Same as `--workspace`
`COSCIENTIST_ACCESS_TOKEN`  | Use this access token instead of asking gcloud for one
`COSCIENTIST_QUOTA_PROJECT` | Project billed for quota (sent as the quota project header); default: the engine's project
`COSCIENTIST_CONFIG`        | Path of the config file
`COSCIENTIST_SPILL_DIR`     | Directory for `full_output_file` (default: `.spill/` in the command's run folder, else `coscientist/.spill/` in the workspace)

Config file: `$COSCIENTIST_CONFIG`, else
`$XDG_CONFIG_HOME/coscientist/config.json`, else
`~/.config/coscientist/config.json`; written by `coscientist config set`.
Precedence: flags, then environment variables, then the config file, then the
defaults (`global`, `default_collection`, the current directory). A full engine
name given anywhere sets the project, location and collection too.

### Setup commands

Command                                                                                                                                    | Output
------------------------------------------------------------------------------------------------------------------------------------------ | ------
`coscientist version`                                                                                                                      | `{"version": "..."}`
`coscientist config`                                                                                                                       | `values` and their `sources` (flag, env, file, engine, default, unset), `config_file`, `engine_name`, `endpoint`, `quota_project`, and `problems` when something is missing or malformed
`coscientist config set [--project P] [--location L] [--collection C] [--engine E] [--endpoint URL] [--quota-project P] [--workspace DIR]` | Writes the given values to the config file (`written`). A project id is looked up and saved as the project number, which the API needs (`project_id`, `note`); an empty value (`--engine ""`) removes a setting
`coscientist config engines [--project P] [--location L]`                                                                                  | `engines`: the project's Gemini Enterprise apps in that location, with `engine_id`, `display_name` and `name` for each
`coscientist check`                                                                                                                        | `{"ok", "checks": [{"name", "ok", "detail"}], "tiers": [{"tier", "startable"}], "hint"}`: the checks `config`, `credentials`, `engine` and `coscientist_access`, in that order, stopping at the first that fails. `tiers` comes with `"ok": true`; `hint` with a failure. Exit 0 when ok, 1 for a config failure, 2 when credentials are missing or a request failed. Read-only; starts no research
