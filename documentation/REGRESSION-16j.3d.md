# Phase 16j.3d — Behavioral regression tests

Phase 16j.3c's development wheel and source distribution built successfully
on the deployment machine with Python 3.14.4, pip 26.3, setuptools 84.2.1,
build 1.6.1, packaging 26.4 and pyproject_hooks 1.3.3. Offline wheel import
and dependency checks passed. These versions remain subject to the Phase
16j.3e dependency audit.

## Changes

Add eight deterministic tests in `tests/test_source_monitor_regression.py`.
No production source, public API, packaging metadata or existing tests change.

- Nested directory scan failure retains the last complete baseline and resets settling.
- A file disappearing before stat raises an error, not a partial change event.
- A tree with 500 monitored files and 500 ignored dependency files reports only relevant changes.
- Repeated atomic replacements with unchanged size and mtime reset settling.
- Nested symbolic links, a symlink cycle and a named pipe are ignored.
- A relative root stays bound to the original directory after a working-directory change.
- Metadata-only changes are reported even when contents are unchanged.
- Independent monitors maintain separate snapshots and settling state.

## Verification

Python 3.13.5: all 23 tests passed, 91 statements and 40 branches covered
(100% each). Tests use temporary project trees, injected clocks, and controlled
filesystem failures; no sleeps, actual process restarts, notifications or network
requests. The named-pipe test targets the supported Linux environment.
Python 3.14 deployment verification is pending.

These tests demonstrate behavior for observed filesystem errors and sampled
changes; they do not guarantee detection of changes between scans, a coherent
snapshot under all concurrent writes, or transactional deployment safety.
Performance measurements and security audits are deferred to Phase 16j.3e.
