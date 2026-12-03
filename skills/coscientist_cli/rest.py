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


"""REST transport to Discovery Engine's CoscientistService, with gcloud ADC.

`Session.call` takes a method's snake_case name (for example
`get_coscientist_goal`) and its request message as JSON, sends it over the
method's REST binding (`https://<host>/v1alpha/...`), and returns the response
message. It keeps every request of a command within the command's deadline and
retries a failure as its arguments say. A failure is raised as the caller's own
error type, built from (HTTP status, body, url).

Credentials: `COSCIENTIST_ACCESS_TOKEN` when set, else the Application Default
Credentials of the gcloud CLI (`gcloud auth application-default
print-access-token`). Every request also names the quota project in
`x-goog-user-project`, which ADC user credentials need. Standard library only.
"""

import http.client
import json
import math
import os
import shutil
import socket
import subprocess
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request

from . import version

API_VERSION = "v1alpha"
USER_AGENT = f"coscientist-cli/{version.__version__}"

# Method -> (HTTP verb, the request field naming the resource in the path, the
# path's suffix after that resource, the request field sent as the body: "*"
# for every field not in the path, None for no body), as the API's REST
# bindings define them.
ROUTES = {
    "create_coscientist_goal": (
        "POST",
        "parent",
        "/coscientistGoals",
        "coscientistGoal",
    ),
    "get_coscientist_goal": ("GET", "name", "", None),
    "list_coscientist_goals": ("GET", "parent", "/coscientistGoals", None),
    "start_coscientist_goal": ("POST", "name", ":start", "*"),
    "fork_coscientist_goal": ("POST", "name", ":fork", "*"),
    "get_coscientist_instance": ("GET", "name", "", None),
    "stop_coscientist_instance": ("POST", "name", ":stop", "*"),
    "resume_coscientist_instance": ("POST", "name", ":resume", "*"),
    "list_coscientist_commands": (
        "GET",
        "parent",
        "/coscientistCommands",
        None,
    ),
    "create_coscientist_command": (
        "POST",
        "parent",
        "/coscientistCommands",
        "coscientistCommand",
    ),
    "list_coscientist_ideas": ("GET", "parent", "/coscientistIdeas", None),
    "get_coscientist_idea": ("GET", "name", "", None),
    "create_coscientist_idea": (
        "POST",
        "parent",
        "/coscientistIdeas",
        "coscientistIdea",
    ),
    "review_coscientist_idea": ("POST", "name", ":review", "*"),
    "check_coscientist_quota": (
        "GET",
        "engine",
        ":checkCoscientistQuota",
        None,
    ),
    # EngineService: `coscientist config engines`, and the engine's project
    # number.
    "list_engines": ("GET", "parent", "/engines", None),
    "get_engine": ("GET", "name", "", None),
    # DataStoreService and CollectionService: the engine's data stores and the
    # connectors they belong to, for `coscientist data-sources`.
    "get_data_store": ("GET", "name", "", None),
    "list_collections": ("GET", "parent", "/collections", None),
}

# Statuses of a failure that may pass when the request is sent again: no reply
# (0), rate-limited, or a server error.
RETRYABLE = frozenset({0, 429, 500, 502, 503, 504})
_TIMEOUT_ERRORS = (TimeoutError, socket.timeout)
# urlopen leaves errors after the request is sent (read timeouts, dropped
# connections) unwrapped.
_TRANSPORT_ERRORS = _TIMEOUT_ERRORS + (
    ConnectionError,
    http.client.HTTPException,
)
_GCLOUD_TIMEOUT_S = 30


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
  """Fails on a 3xx instead of resending the bearer token to its Location."""

  def redirect_request(self, req, fp, code, msg, headers, newurl):
    raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)


_OPENER = urllib.request.build_opener(_RefuseRedirects)


class HttpError(Exception):
  """A failed request: its HTTP status, 0 for no reply, and parsed body."""

  def __init__(self, status: int, body: Any, url: str = ""):
    super().__init__(f"HTTP {status}")
    self.status = status
    self.body = body
    self.url = url


class AuthError(Exception):
  """No access token could be obtained; the message says how to fix it."""


def parse(raw: bytes) -> Any:
  """Returns a reply body as JSON, as text when it is not JSON, or {}."""
  if not raw:
    return {}
  try:
    return json.loads(raw)
  except ValueError:
    return raw.decode(errors="replace")


def _query_items(fields: dict[str, Any]) -> list[tuple[str, str]]:
  """Flattens request fields into query parameters, repeating list values."""
  items = []
  for key, value in fields.items():
    values = value if isinstance(value, list) else [value]
    for v in values:
      if isinstance(v, bool):
        v = "true" if v else "false"
      elif isinstance(v, (dict, list)):
        raise ValueError(f"cannot send {key} as a query parameter")
      items.append((key, str(v)))
  return items


def build_request(
    endpoint: str, method: str, request: dict[str, Any]
) -> tuple[str, str, bytes | None]:
  """Returns (HTTP verb, URL, body) for a method's request message.

  Args:
    endpoint: the API base URL, scheme and host only.
    method: a key of ROUTES.
    request: the request message as JSON.

  Returns:
    The verb, the full URL with any query parameters, and the JSON body or
    None.

  Raises:
    KeyError: an unknown method.
    ValueError: the resource field is missing or has a `.` or `..` segment.
  """
  verb, path_field, suffix, body_field = ROUTES[method]
  fields = dict(request)
  resource = str(fields.pop(path_field, "") or "").strip("/")
  if not resource:
    raise ValueError(f"{method}: {path_field} is required")
  # A dot segment would let a resource name walk to another API path.
  if {".", ".."} & {urllib.parse.unquote(s) for s in resource.split("/")}:
    raise ValueError(f"{method}: {path_field} has a . or .. segment")
  body = None
  if body_field == "*":
    body, fields = fields, {}
  elif body_field:
    body = fields.pop(body_field, {})
  url = (
      f"{endpoint.rstrip('/')}/{API_VERSION}/"
      f"{urllib.parse.quote(resource, safe='/')}{suffix}"
  )
  query = _query_items(fields)
  if query:
    url += "?" + urllib.parse.urlencode(query)
  data = None if body is None else json.dumps(body).encode()
  return verb, url, data


def media_url(endpoint: str, file: str) -> str:
  """Returns the URL that downloads a session file's bytes.

  The route is the session's `downloadFile` method, which
  `CoscientistInstance.Artifact.file` documents, on its media path: the plain
  path only redirects there, and `send` follows no redirect.

  Args:
    endpoint: the API base URL, scheme and host only.
    file: the file's resource name, `<session>/files/<file id>`.

  Raises:
    ValueError: file is not a session file's name, or has a `.` or `..`
      segment.
  """
  session, sep, file_id = str(file or "").strip("/").rpartition("/files/")
  segments = {urllib.parse.unquote(s) for s in session.split("/")}
  if (
      not sep
      or not file_id
      or "/" in file_id
      or "/sessions/" not in session
      or {".", ".."} & (segments | {urllib.parse.unquote(file_id)})
  ):
    raise ValueError(f"not a session file: {str(file)[:200]!r}")
  query = urllib.parse.urlencode({"fileId": file_id, "alt": "media"})
  return (
      f"{endpoint.rstrip('/')}/download/{API_VERSION}/"
      f"{urllib.parse.quote(session, safe='/')}:downloadFile?{query}"
  )


def send(
    verb: str,
    url: str,
    data: bytes | None,
    headers: dict[str, str],
    timeout: float,
) -> Any:
  """Sends one HTTP request once; returns the parsed reply.

  Args:
    verb: the HTTP method.
    url: the full URL.
    data: the JSON body, or None.
    headers: the request's headers.
    timeout: seconds to wait for a connection and for the reply.

  Returns:
    The parsed reply body.

  Raises:
    HttpError: the reply's status was not 2xx (a redirect is not followed), or
      no reply came (status 0, with `transport_error`, and `timed_out` when the
      wait ran out).
  """
  body = parse(send_media(verb, url, data, headers, timeout))
  if not isinstance(body, dict):
    # A 2xx that is not the API's JSON: a proxy or a sign-in page.
    raise HttpError(200, body, url)
  return body


def send_media(
    verb: str,
    url: str,
    data: bytes | None,
    headers: dict[str, str],
    timeout: float,
) -> bytes:
  """As `send`, but returns a 2xx reply's bytes as they came."""
  req = urllib.request.Request(url, data=data, headers=headers, method=verb)
  try:
    with _OPENER.open(req, timeout=timeout) as resp:
      return resp.read()
  except urllib.error.HTTPError as e:
    raise HttpError(e.code, parse(e.read()), url) from None
  except urllib.error.URLError as e:
    # A connect timeout arrives wrapped; a read timeout (below) does not.
    failure: dict[str, Any] = {"transport_error": str(e.reason)}
    if isinstance(e.reason, _TIMEOUT_ERRORS):
      failure["timed_out"] = True
    raise HttpError(0, failure, url) from None
  except _TRANSPORT_ERRORS as e:
    failure: dict[str, Any] = {"transport_error": repr(e)}
    if isinstance(e, _TIMEOUT_ERRORS):
      failure["timed_out"] = True
    raise HttpError(0, failure, url) from None


def transient(status: int, body: Any, timeouts: bool = True) -> bool:
  """Returns whether a failed call may pass when it is sent again.

  Args:
    status: the failure's HTTP status, 0 for no reply.
    body: its body.
    timeouts: whether a request whose reply did not come in time counts.

  Returns:
    True for a retryable status.
  """
  if status not in RETRYABLE:
    return False
  return timeouts or not (isinstance(body, dict) and body.get("timed_out"))


def rpc_status(body: Any) -> str:
  err = body.get("error") if isinstance(body, dict) else None
  return err.get("status", "") if isinstance(err, dict) else ""


def gcloud_token(run=subprocess.run) -> str:
  """Returns an access token from gcloud's Application Default Credentials.

  Args:
    run: subprocess.run, replaced by tests.

  Raises:
    AuthError: gcloud is missing, or has no Application Default Credentials.
  """
  gcloud = shutil.which("gcloud")
  if not gcloud:
    raise AuthError(
        "The gcloud CLI was not found. Install it"
        " (https://docs.cloud.google.com/sdk/docs/install-sdk), then run"
        " `gcloud auth application-default login`."
    )
  try:
    proc = run(
        [gcloud, "auth", "application-default", "print-access-token"],
        capture_output=True,
        text=True,
        timeout=_GCLOUD_TIMEOUT_S,
        check=False,
    )
  except (OSError, subprocess.SubprocessError) as e:
    raise AuthError(f"Could not run gcloud: {e}") from None
  token = (proc.stdout or "").strip().splitlines()
  if proc.returncode != 0 or not token:
    # gcloud ends with generic advice; its ERROR: line says what failed.
    lines = [l.strip() for l in (proc.stderr or "").splitlines() if l.strip()]
    detail = next((l for l in lines if l.startswith("ERROR:")), None) or (
        lines[-1] if lines else ""
    )
    raise AuthError(
        "gcloud has no usable Application Default Credentials. Run"
        " `gcloud auth application-default login` and try again."
        + (f" gcloud said: {detail}" if detail else "")
    )
  return token[-1].strip()


class Credentials:
  """The access token of one command, fetched once and refreshed on a 401."""

  def __init__(self, fetch: Callable[[], str] | None = None):
    self._fetch = fetch
    self._token = None

  @property
  def from_env(self) -> bool:
    return bool(os.environ.get("COSCIENTIST_ACCESS_TOKEN", "").strip())

  def token(self) -> str:
    if self._token is None:
      explicit = os.environ.get("COSCIENTIST_ACCESS_TOKEN", "").strip()
      self._token = explicit or (self._fetch or gcloud_token)()
    return self._token

  def invalidate(self) -> bool:
    """Forgets the token; returns whether a fresh one can be fetched."""
    if self.from_env:
      return False
    self._token = None
    return True


class Session:
  """One command's calls to the CoscientistService REST API.

  Attributes:
    endpoint: the API base URL.
    quota_project: sent as x-goog-user-project, or "" for none.
    credentials: supplies the bearer token.
    error: builds the exception a failure is raised as.
    timeout: seconds each request may wait, unless a call says otherwise.
    attempts: tries of a call that keeps failing in a way that may pass.
    first_backoff_s: seconds before the second try; each later wait doubles.
    sleep: waits between attempts.
    clock: monotonic clock.
    deadline: the clock() reading past which no request is sent.
    transport: sends one request: (verb, url, data, headers, timeout) -> parsed
      reply, raising HttpError; `send` unless replaced, as a test fake does.
    media_transport: as transport, for `download`, returning the reply's bytes;
      `send_media` unless replaced.
  """

  def __init__(
      self,
      endpoint: str,
      quota_project: str,
      error: Callable[[int, Any, str], Exception],
      *,
      credentials: Credentials | None = None,
      timeout: float,
      deadline_s: float | None = None,
      attempts: int = 1,
      first_backoff_s: float = 1,
      sleep: Callable[[float], Any] | None = None,
      clock: Callable[[], float] = time.monotonic,
  ):
    self.endpoint = endpoint.rstrip("/")
    self.quota_project = quota_project
    self.credentials = credentials or Credentials()
    self.error = error
    self.timeout = timeout
    self.attempts = attempts
    self.first_backoff_s = first_backoff_s
    self.sleep = sleep if sleep is not None else time.sleep
    self.clock = clock
    self.deadline = math.inf if deadline_s is None else clock() + deadline_s
    self.transport = send
    self.media_transport = send_media

  def remaining(self) -> float:
    """Returns the seconds left before the deadline."""
    return self.deadline - self.clock()

  def headers(self) -> dict[str, str]:
    headers = {
        "Authorization": "Bearer " + self.credentials.token(),
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
        "x-goog-api-client": USER_AGENT,
    }
    if self.quota_project:
      headers["x-goog-user-project"] = self.quota_project
    return headers

  def call(
      self,
      method: str,
      request: dict[str, Any],
      *,
      retry: bool = True,
      retry_aborted: bool = False,
      retry_timeouts: bool = True,
      timeout: float | None = None,
  ) -> dict[str, Any]:
    """Calls a CoscientistService method and returns its response.

    Args:
      method: a key of ROUTES.
      request: the request message as JSON.
      retry: whether a failure that may pass (`transient`) is retried. Pass
        False for a write that a lost reply may already have applied. A 401 is
        retried once either way, with a fresh token.
      retry_aborted: whether an ABORTED reply is retried too, for a call that is
        idempotent and refused while the server settles a state.
      retry_timeouts: whether a request whose reply did not come in time is
        retried.
      timeout: seconds this call's requests may wait; the session's timeout when
        None. The deadline still bounds them.

    Returns:
      The response message.

    Raises:
      AuthError: no token could be obtained.
      The session's error type: the call failed.
    """
    verb, url, data = build_request(self.endpoint, method, request)
    return self._with_fresh_token(
        url,
        lambda: self._attempts(
            verb, url, data, retry, retry_aborted, retry_timeouts, timeout
        ),
    )

  def download(self, file: str, *, timeout: float | None = None) -> bytes:
    """Returns a session file's bytes, retried as a read.

    Args:
      file: the file's resource name (see `media_url`).
      timeout: seconds each request may wait; the session's timeout when None.
        The deadline still bounds them.

    Raises:
      ValueError: file is not a session file's name.
      AuthError: no token could be obtained.
      The session's error type: the download failed.
    """
    url = media_url(self.endpoint, file)
    return self._with_fresh_token(
        url,
        lambda: self._attempts(
            "GET", url, None, True, False, True, timeout, self.media_transport
        ),
    )

  def _with_fresh_token(self, url: str, attempts: Callable[[], Any]) -> Any:
    """Runs attempts, once more with a fresh token after a 401."""
    try:
      try:
        return attempts()
      except HttpError as e:
        # A 401 is refused before the API handles the request, so even a
        # write is safe to repeat with a fresh token.
        if (
            e.status != 401
            or not self.credentials.invalidate()
            or self.remaining() <= 1
        ):
          raise
      return attempts()
    except HttpError as e:
      raise self.error(e.status, e.body, e.url or url) from None

  def _send(self, verb, url, data, timeout, transport=None):
    """Sends one request within the deadline; raises HttpError on failure."""
    timeout = min(
        self.timeout if timeout is None else timeout, self.remaining()
    )
    if timeout <= 0:
      raise HttpError(
          0,
          {"transport_error": "the command ran out of time", "timed_out": True},
          url,
      )
    return (transport or self.transport)(
        verb, url, data, self.headers(), timeout
    )

  def _attempts(
      self,
      verb,
      url,
      data,
      retry,
      retry_aborted,
      retry_timeouts,
      timeout,
      transport=None,
  ):
    """Sends the request, retrying a failure as `call` says."""
    for attempt in range(1, self.attempts + 1):
      try:
        return self._send(verb, url, data, timeout, transport)
      except HttpError as e:
        retryable = transient(e.status, e.body, retry_timeouts) or (
            retry_aborted and rpc_status(e.body) == "ABORTED"
        )
        backoff = self.first_backoff_s * 2 ** (attempt - 1)
        if (
            not retry
            or not retryable
            or attempt == self.attempts
            or self.remaining() <= backoff
        ):
          raise
        self.sleep(backoff)
    raise AssertionError("unreachable")
