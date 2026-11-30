# Source Monitor

Dependency-free Python source-change detection for long-running applications.
The monitor reports settled changes; the application decides whether and how to
restart. It does not launch processes, send notifications or start threads.

## Development status

Initial standalone repository, based on the Phase 16j.2 monitor. The public API
and packaging are under review before the first release. Python 3.13 and 3.14
are the intended supported versions. No distribution has been published yet.

## Usage from a checkout

```python
from pathlib import Path
from source_monitor import SourceMonitor

monitor = SourceMonitor(
    Path(__file__).resolve().parent,
    directories={"my_package": (".py",), "webserver": (".js", ".html", ".css")},
    extra_files=("app.ini",),
    exclude_names=("private_config.py",),
)
monitor.poll()  # Establish baseline at startup.

# Call periodically from the application's owning event-loop thread.
# Handle OSError by logging and retrying; do not restart on a scan failure.
changed = monitor.poll()
if changed:
    print("Settled source changes:", changed)
```

`poll()` returns a sorted tuple of changed paths relative to the root, or an
empty tuple. Root Python files, explicitly named root files, and matching files
in selected top-level directories are scanned. Directories are recursive; hidden
entries, symlinks and common generated directories are ignored. Callers must
exclude private and developer-only root Python files explicitly. New top-level
packages need to be added to the directory selection. The root must be trusted.

Default scan interval: five seconds. Default settling time: ten seconds.
Both are configurable. Changes to metadata (including inode, size, modification
and status-change time) are detected without reading file contents. Metadata-only
changes may trigger an event. The settling window is a heuristic, not an atomic
deployment guarantee. An incomplete scan raises `OSError`, clears pending
changes and retains the last complete baseline. The caller must handle it.
The monitor is intended for a single owning thread. After reporting an event,
it advances its baseline; restart failure recovery is the caller's responsibility.

## Tests

Use an environment with coverage.py installed. To install test dependencies in
a virtual environment, run `python3 -m pip install -r requirements-dev.txt`.

```bash
./source-monitor_test.bash
```

Tests use temporary directories and an injected clock, without actual restarts,
network access or notifications. The script enforces 100% statement and branch
coverage and writes `htmlcov/index.html`.

## License

MIT. See [LICENSE](LICENSE).
