# Locust: version notes, layout and run commands

Written for **Locust 2.48** (latest stable release, 2026-12-02; it needs Python 3.11 or newer, and
supports 3.11 to 3.14). Read the version notes first: the repo may have an older release, and
generated code must run on what is installed. Check with `locust -V`.

Every path, endpoint, host and environment variable below is a placeholder. Replace it with the
repo's real value, or flag it `<!-- REVIEW -->`.

## Version notes

Use the modern form when the installed version has it; otherwise use the right-hand column.

| Modern form | Since | Before that version |
|---|---|---|
| `--processes N` starts a master and N workers in one command (`-1` = one per core; not on Windows) | 2.19.0 | Start `--master` and `--worker` processes by hand |
| `[tool.locust]` in `pyproject.toml` as a config file, next to `locust.conf` | 2.24.0 | `locust.conf` only |
| `--csv` failures file with `First Seen` and `Last Seen` columns | 2.44.0 | Columns absent; the parser accepts both layouts |
| `--processes` together with `--csv-full-history` | 2.47.0 | The stats-history writer could crash on workers: use one process, or leave full history off (phases then show counts and rates, not percentiles) |
| `FastHttpUser`: `request_name`, `rename_request` to group URLs | 2.46.7 | Pass `name=` on every call |
| Percentile columns such as `55.0%` named consistently; final stats written to the CSV files on shutdown | 2.48.0 | The parser accepts both label styles; the last seconds of a run may be missing from the CSV files |
| `StopTest` raised from a task to end the run | 2.43.0 | Not available |

Python 3.9 support was dropped in 2.34.1, and the current release needs 3.11. On an older Python,
tell the user which Locust release it can take rather than upgrading anything.

**Never generate**: nothing in Locust's documented surface is experimental, but do not use the
web UI's endpoints (`/stop` and `/stats/reset` became POST-only in 2.47.0), the hosted-service
integrations, or a user class that opens its own sockets to bypass the request events: the
measurements would disappear.

**HTTP client choice.** `FastHttpUser` (the default here) uses geventhttpclient, needs less CPU per
request, and by default does **not verify TLS certificates** (`insecure = True`): say so in the
report notes when the target uses HTTPS. `HttpUser` uses `requests`, is slower per core, and is the
one to pick when the test needs `requests` behaviour (sessions, auth helpers, an environment
proxy). Neither makes an individual request faster.

## Layout (greenfield)

Under `load.scripts_dir` (default `tests/load`):

```
tests/load/
├── locustfile.py      user class and tasks, one task per endpoint or journey step
├── spike_shape.py     a LoadTestShape, loaded only for spike runs
└── locust.conf        defaults shared by every run
```

Install the release this reference was checked against, pinned, in the repo's usual way:
`pip install "locust==2.48.0"` (or `uv tool install "locust==2.48.0"`). Ask first.

### locustfile.py

```python
"""API load test. The endpoints below are placeholders: replace them with the real ones."""
import os

from locust import FastHttpUser, between, tag, task


# The credential comes from the environment, never from the file.
TOKEN = os.environ.get("API_TOKEN")


class LibraryApiUser(FastHttpUser):
    # `host` is not set here: pass --host, or set it in locust.conf, per environment.
    wait_time = between(1, 3)
    default_headers = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else None

    @tag("books")
    @task(3)
    def list_books(self):
        # `name` groups requests whose URL contains an id, so each endpoint is one row in the report.
        with self.client.get("/books", name="GET /books", catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"unexpected status {resp.status_code}")

    @tag("books")
    @task(2)
    def get_book(self):
        with self.client.get("/books/17", name="GET /books/:id", catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"unexpected status {resp.status_code}")
```

Tags select a subset without editing the file: `--tags books`, `--exclude-tags slow`. `name=` keeps
URLs with ids in one report row. A task that sends a body takes it from a data file or a factory,
never an invented literal.

### spike_shape.py

```python
"""A spike shape: baseline, a near-instant surge, recovery. Load it next to the locustfile with -f."""
import os

from locust import LoadTestShape


class SpikeShape(LoadTestShape):
    base = int(os.environ.get("BASE_USERS", "5"))
    peak = int(os.environ.get("PEAK_USERS", "50"))
    # (end of phase in seconds, users). Spawn rate is high so the surge is near-instant.
    phases = [(30, base), (60, peak), (120, base)]

    def tick(self):
        run_time = self.get_run_time()
        for end, users in self.phases:
            if run_time < end:
                return users, max(users, 10)
        return None  # stop the test
```

A shape controls the run: with one loaded, pass none of `-u`, `-r` or `-t`; the shape returns `None`
to stop. Plan windows for the report that skip the first seconds of each ramp, for example baseline
`5-30`, surge `32-60`, recovery `65-120`.

### locust.conf

```ini
# Defaults for every run from this folder. Command-line flags win over this file.
headless = true
users = 20
spawn-rate = 2
run-time = 5m
csv-full-history = true
```

Locust reads `~/.locust.conf`, `./locust.conf` and `./pyproject.toml`, then `--config`, then
environment variables, then flags, and later sources win. Do not put `host` or credentials in the
file: the host comes from the chosen environment, the credential from the environment.

## Running

Always headless, always with CSV output, one run per step, a unique `--csv` prefix per step. Take
timestamps from the shell (`date +%F`), never invent them.

```
locust -f <scripts_dir>/locustfile.py --headless --host <api_url> \
  -u <users> -r <spawn_rate> -t <duration> \
  --csv <out_dir>/<prefix> --csv-full-history --only-summary [--tags <tag> ...] [--processes N]
```

| Test | Command shape |
|---|---|
| load, soak | One run: `-u`, `-r`, `-t` as planned |
| stress, scalability | One run per step: `<prefix>` = `step-u<users>`, `-r` = users / 10, `-t` = the step duration |
| spike | `-f <scripts_dir>/locustfile.py,<scripts_dir>/spike_shape.py`, no `-u`, `-r`, `-t`, env `BASE_USERS` and `PEAK_USERS` |
| smoke run | `-u 1 -r 1 -t 10s` |

- `-t` takes `30s`, `5m`, `2h`. `-s 10s` (`--stop-timeout`) lets running tasks finish their iteration.
- Locust exits with code **1** when any request failed. That is a result: read the CSV files.
  `--exit-code-on-error 0` changes it; the skill does not need to.
- For many users: one Locust process uses one CPU core. Use `--processes <cores>` and watch the
  generator's own CPU. If CPU is saturated, latencies are the generator's, not the API's.
- Soak: run in the background, never leave it unattended without telling the user how to stop it.

## What the CSV files contain

| File | Rows |
|---|---|
| `<prefix>_stats.csv` | One per endpoint plus `Aggregated`: counts, response-time statistics, percentiles (absolute milliseconds), requests per second |
| `<prefix>_failures.csv` | One per distinct error and endpoint: `Method`, `Name`, `Error`, `Occurrences` (and `First Seen`, `Last Seen` since 2.44) |
| `<prefix>_exceptions.csv` | Python exceptions raised by the script itself: test bugs, not API failures |
| `<prefix>_stats_history.csv` | A snapshot every ~2 seconds. With `--csv-full-history` it has one row per endpoint and rolling ~10 s percentiles; without it, only `Aggregated`, with percentiles since the start. The parser drops percentiles it cannot trust |

Percentiles are computed from response times rounded to two or three significant figures, so they
are approximate.

## Proxied or sandboxed environments

Symptom: 100 % of requests fail with `PermissionError(1, 'Operation not permitted')` (or a connection
error) while `curl` to the same host works, and a proxy variable is set. `HttpUser` sets
`self.client.trust_env = False` when it builds its session, so `requests` ignores the proxy
variables and tries a direct connection. The fix never edits the user's locustfile: load this extra
file next to it (`-f locustfile.py,proxy_shim.py`), write it to the temporary folder, not the repo.

```python
# proxy_shim.py: make HttpUser honour HTTP_PROXY / HTTPS_PROXY / NO_PROXY
from locust import HttpUser

_original_init = HttpUser.__init__


def _init_with_proxy(self, *args, **kwargs):
    _original_init(self, *args, **kwargs)
    if getattr(self, "client", None) is not None:
        self.client.trust_env = True


HttpUser.__init__ = _init_with_proxy
```

It applies to `HttpUser`. For `FastHttpUser`, set the `proxy_host` and `proxy_port` attributes on
the user class. If a one-user, ten-second probe still fails, the environment does not let the
generator reach the target: report that and stop, do not report a failed API.

If Locust fails at start-up with `greenlet is being finalized` or similar gevent errors, the Python
build is not one this Locust release supports: use Python 3.11 to 3.13 in a virtual environment.

Numbers measured through a proxy include the proxy detour. They prove the pipeline works; they are
not a clean server figure. Say so in the report `notes`.

## What Locust can and cannot say

- **Can**: response-time percentiles, throughput, failures and their causes, as the client sees them.
- **Cannot**: server CPU, memory, database or downstream behaviour, or which tier is the bottleneck.
  A slow p95 shows where users wait, not why. Suggest what to watch on the server side.
- Results depend on the generator's machine and the network path to the target. A local target hides
  real latency. The first seconds of a run are ramp-up, not steady state.
- It is a load generator, not a functional test: it shows how the API behaves under volume, not
  whether its answers are right.
