# Phase 16j.2 — Standalone source monitor

## Scope

Add the dependency-free `source_monitor` package and deterministic unit tests.
The two display repositories receive identical package and test files. This phase
has no application startup, restart, Pushover, CLI or configuration behavior
changes. Picture-frame's coverage report allowlist also includes the package.

## Interface

```python
from source_monitor import SourceMonitor

monitor = SourceMonitor(
    project_root,
    directories={"application_package": (".py",)},
    extra_files=("application.ini",),
    exclude_names=("private_config.py",),
)
monitor.poll()  # Establish baseline during startup.
# In the GUI poll loop, not every frame on disk:
changed = monitor.poll()
```

`poll()` returns an empty tuple when there is no settled change, or a sorted tuple
of changed project-relative paths when a change has settled. The event is emitted
once and the baseline advances. The caller owns notification, cleanup, restart,
and recovery if process replacement fails. Construct a fresh monitor per process.
Call `poll()` from one owning thread; the monitor is not a concurrent service.

Root-level `.py` files, explicitly named root files, and files with matching
suffixes in explicitly designated top-level directories are monitored. The
selected directories are scanned recursively; unrelated directories, hidden
entries, symlinks, caches, tests, benchmarks, build output and documentation are
ignored. The caller must exclude any deployment-specific private Python files
and developer-only root scripts. New packages at the root require a scope update;
new modules inside a watched directory are discovered automatically.

Each signature records nanosecond modification and status-change timestamps,
size, device and inode. This is metadata-only detection, not content hashing.
Atomic replacements and preserved-mtime updates can be detected without reading
file contents. Metadata-only updates can also trigger an event. The root should
be a trusted, locally accessible project directory. Symlink targets are not
monitored. The scanner does not guarantee atomic snapshots during concurrent
filesystem updates.

Checks are throttled to five seconds using a monotonic clock. A candidate must
remain unchanged for ten seconds across successful observations; later changes
reset its settling timer. Typical detection is 10–15 seconds after the last
observed update, plus event-loop delays. This is a debounce heuristic, not a
transactional guarantee that a deployment has completed. A complete return to
the baseline cancels the candidate. A scan `OSError` is propagated for the caller
to log and retry; it clears any pending candidate and does not advance the
baseline. Startup scan errors can be retried to establish the initial baseline.

## Validation

The standalone suite was run under Python 3.13.5 with coverage.py 7.13.3:
11 tests passed, 68 statements and 24 branches, 100% statement/branch coverage.
The tests use temporary directories and an injected clock, with no actual
restarts, notifications, GUI, network access or sleeps. Full project suites,
Python 3.14 validation, deployment-specific scope selection and integration
remain for subsequent phases.

## Next phases

Integrate Holiday_display with its existing seasonal JSON behavior preserved,
then Picture-frame using its current process restart path. Test the restart
notification, disable flag, absolute entry point, cleanup, scan-error handling,
and event-loop scheduling before release. No Git commit or push in this phase.
