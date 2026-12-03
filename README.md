# Source Monitor

Dependency-free Python source-change detection for long-running applications.
The monitor reports settled changes; the application decides whether and how to
restart. It does not launch processes, send notifications or start threads.

## Release version

Version `1.0.0` is the initial standalone release of Source Monitor. Python
3.13 and 3.14 are the supported versions. GitHub and GitLab run regression
and packaging CI on both versions. The monitor has no runtime dependencies.

## Installation and building

The distribution is named `dgm-source-monitor`; the import remains
`from source_monitor import SourceMonitor`. There are no runtime dependencies
or command-line entry points. The build backend requires setuptools 84.1.0 or
newer. Use a virtual environment for development, or an existing application
environment for installation.

### Install directly from GitHub or GitLab

Use Python 3.13 or later (tested on Linux with Python 3.13 and 3.14), Git,
and pip in a virtual environment or the intended application environment.
Choose one of the following commands; PyPI publication is not required.
The build may download setuptools (84.1.0 or newer).

**GitHub (latest default-branch source):**

```bash
python3 -m pip install "git+https://github.com/davidgmccall/source-monitor.git"
```

**GitLab (latest default-branch source):**

```bash
python3 -m pip install "git+https://gitlab.com/davidgmccall-group/source-monitor.git"
```

For reproducible release selection, use a release tag instead (choose either mirror):

```bash
python3 -m pip install "git+https://github.com/davidgmccall/source-monitor.git@v1.0.0"
python3 -m pip install "git+https://gitlab.com/davidgmccall-group/source-monitor.git@v1.0.0"
```

Verify the installation:

```bash
python3 -m pip show dgm-source-monitor
python3 -m pip check
python3 -c 'from source_monitor import SourceMonitor'
```

A Git installation builds from source; it is not the checksum-verified release
wheel. For audited deployments, prefer the published wheel and verify its
SHA-256 checksum. To upgrade to a newer released version, select its tag and
add `--upgrade`. An unchanged package version may require
`--force-reinstall` to refresh development code.

### Public installation release checks

Maintainers can verify both public mirrors and the current release tag from
fresh environments after publishing and synchronizing them:

```bash
PYTHON=python3.13 bash verify_git_install.bash all both
PYTHON=python3.14 bash verify_git_install.bash all both
```

Selectors: `main|release|all` and `github|gitlab|both`.
The expected package version comes from the checkout's `pyproject.toml`.
HTTPS tests disable interactive Git authentication and credential helpers.
Network-dependent checks run separately from ordinary CI.
See [Phase 17 verification](documentation/GIT-INSTALL-17.md) for recorded results.

### Development installation and building

From the repository root, with approved build dependencies available:

```bash
python3 -m pip install -e .
```

Build a wheel and source distribution in a dedicated build environment with
`build` and the required setuptools version installed:

```bash
python3 -m build --no-isolation
```

Install the wheel from the build output (adjust the path to its location):

```bash
python3 -m pip install --no-index --no-deps dist/dgm_source_monitor-1.0.0-py3-none-any.whl
```

The source distribution includes only the package's Python modules, packaging
metadata, README and license (plus backend-generated metadata). Tests and
phase documentation remain in the repository. Published distributions and
SHA-256 checksums are provided through the project release pages:

- [GitHub releases](https://github.com/davidgmccall/source-monitor/releases)
- [GitLab releases](https://gitlab.com/davidgmccall-group/source-monitor/-/releases)

Download the wheel and `SHA256SUMS` together with the source distribution,
then run `sha256sum -c SHA256SUMS` from the download directory before installing.
No PyPI publication is planned for this release.

### Reproducible distribution builds

On Linux x86_64 with Python 3.13 or 3.14, run from a clean, trusted checkout:

```bash
bash verify_reproducibility.bash
```

This performs two independent audited packaging builds, verifies their checksum
manifests and requires identical wheel and source distribution bytes. The
packaging scripts use pinned build tools and derive `SOURCE_DATE_EPOCH` from
the Git commit. GitHub and GitLab CI also compare Python 3.13 and 3.14 artifacts
within each service.

Compare existing artifact directories without rebuilding:

```bash
bash verify_reproducibility.bash /path/to/first /path/to/second
```

Before publishing a new release, require green pipelines on both mirrors and
compare their artifacts from the same commit. See
[reproducible builds and release checklist](documentation/REPRODUCIBLE-BUILDS-18.md)
for details and limitations. Previously published release assets are unchanged.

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

## Public API

`SourceMonitor(root, *, directories=None, root_suffixes=(".py",),
extra_files=(), exclude_names=(), check_interval=5.0, settle_time=10.0,
clock=time.monotonic)`

| Argument | Meaning |
| --- | --- |
| `root` | Trusted project directory, made absolute at construction. |
| `directories` | Mapping of top-level directory basenames to suffixes scanned recursively. |
| `root_suffixes` | Root-level filename suffixes; use `()` for named files only. |
| `extra_files` | Additional literal root-level filenames. |
| `exclude_names` | Literal basenames excluded at every level. |
| `check_interval` | Finite positive scan interval in seconds. |
| `settle_time` | Finite nonnegative settling interval in seconds. |
| `clock` | Callable returning monotonic seconds, primarily for testing. |

Suffix and name options accept either a single string or a collection of
strings. Suffixes must start with a dot. Names are literal basenames rather
than paths; invalid options raise an exception during construction. Input
collections are copied; do not mutate the monitor's configuration after
construction. Timing values should be ordinary integers or floats.

For a narrowly scoped project, explicitly name root files instead of watching
all root-level Python files:

```python
monitor = SourceMonitor(
    project_root,
    root_suffixes=(),
    extra_files=("main.py", "settings.ini"),
    directories={"app": ".py"},
)
monitor.poll()
```

The first successful `poll()` establishes the baseline. Call it before starting
normal application work, then poll from the same owning thread. A fresh monitor
never reports a change solely because a file timestamp predates or exceeds the
process start time. After an event, the snapshot becomes the new baseline.
The caller must decide what to do if restart fails. To monitor another project
root (for example an editable dependency), use a second monitor and coordinate
settling and restart decisions in the application.

### Boundaries

The scanner is not a filesystem security sandbox or a transactional deployment
mechanism. It ignores symlink entries during ordinary scans; the root and its
contents must be trusted. An observed filesystem exception discards the pending
candidate, but a concurrent update can still produce a mixed snapshot. Polling
can miss changes that appear and disappear between scans. File metadata changes
can trigger a restart even when content is unchanged, and content changes not
reflected in the sampled metadata are not guaranteed to be detected. Source
monitoring does not ensure that replacement code is syntactically valid or that
Python's bytecode cache is fresh. These deployment concerns and graceful restart
handling belong to the application integration.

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
