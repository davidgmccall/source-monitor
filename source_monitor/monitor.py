"""Rate-limited, settled snapshots of explicitly selected project sources."""
import math
import os
from pathlib import Path
import time


_IGNORED = frozenset({".git", "__pycache__", "node_modules", "tests", "benchmarks",
                      "documentation", "htmlcov", "coverage", "dist", "build",
                      "venv", ".venv"})


def _names(values):
    """Freeze a collection of literal basenames, not paths or glob patterns."""
    if isinstance(values, str):
        values = (values,)
    result = frozenset(values)
    for name in result:
        if (not isinstance(name, str) or name in ("", ".", "..")
                or any(char in name for char in ("/", "\\", "\x00"))):
            raise ValueError("expected literal basenames")
    return result


def _suffixes(values):
    """Normalize a single suffix or an iterable of suffixes."""
    if isinstance(values, str):
        values = (values,)
    result = tuple(values)
    for suffix in _names(result):
        if not suffix.startswith("."):
            raise ValueError("suffixes must start with a dot")
    return result


class SourceMonitor:
    """Detect a stable change once; leave logging and restarting to the caller.

    Watch root-level files by suffix (Python by default), named root files and explicitly selected
    top-level directories (recursively, by suffix). Ignore symlinks, hidden
    entries, generated directories and caller-specified basenames.
    Call poll at startup to establish the baseline, then from the event loop.
    An OSError propagates to the caller; no incomplete snapshot is accepted.
    """

    def __init__(self, root, *, directories=None, root_suffixes=(".py",),
                 extra_files=(), exclude_names=(), check_interval=5.0,
                 settle_time=10.0, clock=time.monotonic):
        if not math.isfinite(check_interval) or check_interval <= 0:
            raise ValueError("check_interval must be finite and positive")
        if not math.isfinite(settle_time) or settle_time < 0:
            raise ValueError("settle_time must be finite and nonnegative")
        if not callable(clock):
            raise TypeError("clock must be callable")
        self.root = Path(root).absolute()
        self.directories = {name: _suffixes(suffixes)
                            for name, suffixes in dict(directories or {}).items()}
        _names(self.directories)
        self.root_suffixes = _suffixes(root_suffixes)
        self.extra_files = _names(extra_files)
        self.excluded = _IGNORED.union(_names(exclude_names))
        self.check_interval = check_interval
        self.settle_time = settle_time
        self.clock = clock
        self._next_check = None
        self._baseline = None
        self._candidate = None
        self._candidate_since = None

    def _scan(self, directory, suffixes, snapshot, *, root=False):
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                if name.startswith(".") or name in self.excluded:
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if not root or name in self.directories:
                        nested = self.directories[name] if root else suffixes
                        self._scan(Path(entry.path), nested, snapshot)
                elif entry.is_file(follow_symlinks=False):
                    if name.endswith(suffixes) or (root and name in self.extra_files):
                        stat = entry.stat(follow_symlinks=False)
                        relative = Path(entry.path).relative_to(self.root).as_posix()
                        snapshot[relative] = (stat.st_mtime_ns, stat.st_ctime_ns,
                                              stat.st_size, stat.st_dev, stat.st_ino)

    def _snapshot(self):
        snapshot = {}
        self._scan(self.root, self.root_suffixes, snapshot, root=True)
        return snapshot

    def _clear_candidate(self):
        self._candidate = None
        self._candidate_since = None

    def poll(self):
        """Return sorted changed relative paths once settled, otherwise ().

        OSError means the scan was incomplete; callers should log and retry
        without restarting. The next successful scan must settle afresh.
        """
        now = self.clock()
        if self._next_check is not None and now < self._next_check:
            return ()
        self._next_check = now + self.check_interval
        try:
            current = self._snapshot()
        except OSError:
            self._clear_candidate()
            raise
        if self._baseline is None:
            self._baseline = current
            return ()
        if current == self._baseline:
            self._clear_candidate()
            return ()
        if current != self._candidate:
            self._candidate = current
            self._candidate_since = now
        if now - self._candidate_since < self.settle_time:
            return ()
        changed = tuple(sorted(
            name for name in self._baseline.keys() | current.keys()
            if self._baseline.get(name) != current.get(name)
        ))
        self._baseline = current
        self._clear_candidate()
        return changed
