# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


"""Where the CLI finds its project, location, engine and run folders.

Each value comes from, in order: a command-line flag, a `COSCIENTIST_*`
environment variable, the config file (`coscientist config set` writes it), or a
default. The config file is `$COSCIENTIST_CONFIG`, else
`$XDG_CONFIG_HOME/coscientist/config.json`, else
`~/.config/coscientist/config.json`. Standard library only.
"""

import json
import os
import re
import urllib.parse

KEYS = (
    "project",
    "location",
    "collection",
    "engine",
    "endpoint",
    "quota_project",
    "workspace",
)
ENV = {key: "COSCIENTIST_" + key.upper() for key in KEYS}
DEFAULTS = {
    "location": "global",
    "collection": "default_collection",
    "workspace": ".",
}
# What each value is, for `--help` and error messages.
DESCRIPTIONS = {
    "project": "Google Cloud project id that holds the engine",
    "location": "engine location: global, us or eu",
    "collection": (
        "engine collection (default_collection unless told otherwise)"
    ),
    "engine": "engine id, or projects/*/locations/*/collections/*/engines/*",
    "endpoint": "API base URL; derived from the location when unset",
    "quota_project": (
        "project billed for API quota; the engine's project by default"
    ),
    "workspace": (
        "directory holding coscientist/run-<N>/; the current directory by"
        " default"
    ),
}

ENGINE_NAME_RE = re.compile(
    r"^projects/([^/\s]+)/locations/([^/\s]+)/collections/([^/\s]+)"
    r"/engines/([^/\s]+)$"
)
_VALID = {
    "project": re.compile(r"^[a-z0-9][a-z0-9:.-]*[a-z0-9]$"),
    "location": re.compile(r"^[a-z0-9-]+$"),
    "collection": re.compile(r"^[A-Za-z0-9_-]+$"),
    "engine": re.compile(r"^[A-Za-z0-9_-]+$"),
    "quota_project": re.compile(r"^[a-z0-9][a-z0-9:.-]*[a-z0-9]$"),
}
# Left in a value when a template or an example was copied instead of the
# real value.
_PLACEHOLDER_MARKS = ("{{", "<", ">")
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
# Every request carries the user's access token, so an endpoint must be one of
# Discovery Engine's hosts: global, <location>-, regional (.rep) and Private
# Service Connect (.p) forms.
_DISCOVERY_ENGINE_HOST_RE = re.compile(
    r"^(?:"
    r"(?:[a-z0-9-]+-)?discoveryengine"
    r"|discoveryengine\.[a-z0-9-]+\.rep"
    r"|(?:[a-z0-9-]+-)?discoveryengine-[a-z0-9-]+\.p"
    r")\.googleapis\.com$"
)


class ConfigFileError(Exception):
  """The config file exists but could not be read or parsed."""


def config_path():
  """Returns the config file's path."""
  explicit = os.environ.get("COSCIENTIST_CONFIG", "").strip()
  if explicit:
    return os.path.expanduser(explicit)
  base = os.environ.get("XDG_CONFIG_HOME", "").strip() or os.path.join(
      os.path.expanduser("~"), ".config"
  )
  return os.path.join(base, "coscientist", "config.json")


def _read(path):
  """Returns (values, status, error) for the config file.

  Args:
    path: the config file's path.

  Returns:
    (values, status, error), where status is "ok", "missing", "unreadable"
    (PermissionError, e.g. a sandbox that allows stat but not open), or "error"
    (broken UTF-8/JSON, non-object JSON, or another OSError).
  """
  try:
    with open(path, encoding="utf-8") as f:
      values = json.load(f)
  except FileNotFoundError:
    return {}, "missing", ""
  except PermissionError as e:
    return {}, "unreadable", f"config file at {path} cannot be read ({e})"
  except UnicodeDecodeError as e:
    return {}, "error", f"config file {path} is not valid UTF-8 ({e})"
  except json.JSONDecodeError as e:
    return {}, "error", f"config file {path} is not valid JSON ({e})"
  except OSError as e:
    return {}, "error", f"config file {path} could not be read ({e})"
  if not isinstance(values, dict):
    return {}, "error", f"config file {path} must be a JSON object"
  return (
      {
          k: str(v).strip()
          for k, v in values.items()
          if k in KEYS and isinstance(v, (str, int)) and str(v).strip()
      },
      "ok",
      "",
  )


def read_file(path=None):
  """Returns the config file's values, {} when it is missing or unreadable."""
  return _read(path or config_path())[0]


def write_file(updates, path=None):
  """Merges updates into the config file and returns its path.

  Args:
    updates: key -> value; an empty value removes the key.
    path: the file to write; config_path() when None.

  Returns:
    The path written.

  Raises:
    ValueError: an update names an unknown config key.
    ConfigFileError: the existing config file could not be read or parsed.
  """
  for key in updates:
    if key not in KEYS:
      raise ValueError(f"unknown config key: {key}")
  path = path or config_path()
  values, _, error = _read(path)
  if error:
    raise ConfigFileError(error)
  for key, value in updates.items():
    value = (value or "").strip()
    if value:
      values[key] = value
    else:
      values.pop(key, None)
  os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
  with open(path, "w", encoding="utf-8") as f:
    json.dump(dict(sorted(values.items())), f, indent=2)
    f.write("\n")
  return path


def resolve(flags=None, environ=None, file_values=None):
  """Returns (values, sources) for every key.

  Args:
    flags: key -> value from the command line; empty values are ignored.
    environ: the environment; os.environ when None.
    file_values: the config file's values; read_file() when None.

  Returns:
    values: key -> value ("" when unset). A full engine resource name is split
      into its project, location, collection and engine id, which then win
      over the values from elsewhere.
    sources: key -> where the value came from: flag, env, file, engine (split
      from a full engine name), default, or unset.
  """
  flags = flags or {}
  environ = os.environ if environ is None else environ
  file_values = read_file() if file_values is None else file_values
  values, sources = {}, {}
  for key in KEYS:
    for source, value in (
        ("flag", flags.get(key)),
        ("env", environ.get(ENV[key])),
        ("file", file_values.get(key)),
        ("default", DEFAULTS.get(key)),
    ):
      value = (value or "").strip()
      if value:
        values[key], sources[key] = value, source
        break
    else:
      values[key], sources[key] = "", "unset"
  m = ENGINE_NAME_RE.match(values["engine"].rstrip("/"))
  if m:
    for key, part in zip(
        ("project", "location", "collection", "engine"), m.groups()
    ):
      values[key] = part
      if key != "engine":
        sources[key] = "engine"
  return values, sources


def endpoint_for(location):
  """Returns the API base URL for an engine location."""
  if not location or location == "global":
    return "https://discoveryengine.googleapis.com"
  return f"https://{location}-discoveryengine.googleapis.com"


def endpoint(values):
  """Returns the API base URL: the configured one, else the location's."""
  return (
      values.get("endpoint") or endpoint_for(values.get("location"))
  ).rstrip("/")


def engine_name(values):
  """Returns the engine's resource name, or "" when project or engine is unset."""
  if not values.get("project") or not values.get("engine"):
    return ""
  return (
      f"projects/{values['project']}/locations/{values['location']}"
      f"/collections/{values['collection']}/engines/{values['engine']}"
  )


def quota_project(values):
  """Returns the project sent as x-goog-user-project."""
  return values.get("quota_project") or values.get("project", "")


def problems(values, need_engine=True, any_endpoint_host=False):
  """Returns what is missing or malformed, as (key, message) pairs.

  Args:
    values: the resolved configuration.
    need_engine: whether the collection and engine must be set.
    any_endpoint_host: accept an endpoint host that is not Discovery Engine's;
      only a Python caller may ask for it, never the command line, environment
      or config file.
  """
  out = []
  path = config_path()
  _, status, file_error = _read(path)
  if status == "error":
    out.append(("config_file", file_error))
  keys = ["project", "location"]
  if need_engine:
    keys += ["collection", "engine"]
  # Said once, on the first unset value: a sandbox can hide an existing file,
  # or let it be seen but not read.
  if status == "missing":
    not_found = f"; config file not found at {path}"
  elif status == "unreadable":
    not_found = f"; config file at {path} cannot be read"
  else:
    not_found = ""
  for key in keys:
    value = values.get(key, "")
    if not value:
      out.append((key, f"{key} is not set ({DESCRIPTIONS[key]}){not_found}"))
      not_found = ""
    elif any(mark in value for mark in _PLACEHOLDER_MARKS):
      out.append((key, f"{key} is a placeholder, not a real value: {value!r}"))
    elif key in _VALID and not _VALID[key].match(value):
      out.append((key, f"{key} is malformed: {value!r}"))
  if values.get("quota_project") and not _VALID["quota_project"].match(
      values["quota_project"]
  ):
    out.append(("quota_project", "quota_project is malformed"))
  url = values.get("endpoint", "")
  if url:
    out += [("endpoint", m) for m in endpoint_problems(url, any_endpoint_host)]
  return out


def endpoint_problems(url, any_host=False):
  """Returns why the token must not be sent to an endpoint URL, or [].

  Args:
    url: the endpoint.
    any_host: accept a host that is not Discovery Engine's, on any port.
  """
  parts = urllib.parse.urlsplit(url)
  try:
    port = parts.port
  except ValueError:
    return [f"endpoint is malformed: {url!r}"]
  host = parts.hostname or ""
  local = host in _LOCAL_HOSTS
  if (
      parts.scheme not in ("http", "https")
      or not host
      or parts.path not in ("", "/")
      or parts.query
      or parts.fragment
      or "?" in url
      or "#" in url
  ):
    return [f"endpoint must be a scheme and host only: {url!r}"]
  if "@" in parts.netloc:
    return [f"endpoint must not carry a user name or password: {url!r}"]
  if parts.scheme == "http" and not local:
    return ["endpoint must use https://"]
  if local or any_host:
    return []
  if not _DISCOVERY_ENGINE_HOST_RE.match(host):
    return [
        "endpoint must be a Discovery Engine host"
        " (discoveryengine.googleapis.com or <location>-discoveryengine"
        ".googleapis.com), since every request carries your access token:"
        f" {url!r}. Never change the endpoint unless the user asked for it."
    ]
  if port not in (None, 443):
    return [f"endpoint must use the default port 443: {url!r}"]
  return []
