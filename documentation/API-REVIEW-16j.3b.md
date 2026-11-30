# Phase 16j.3b — Public API review

Base: initial standalone repository commit `af21226`.

## Changes

- Preserve the `SourceMonitor` constructor defaults and `poll()` result contract.
- Add keyword-only `root_suffixes` (default `(".py",)`) to restrict root discovery.
  An empty tuple permits an explicit root-file allowlist via `extra_files`.
- Normalize single strings and freeze supplied collections, including nested
  directory suffix lists. Reject invalid basenames and suffixes at construction.
- Reject nonfinite intervals, nonpositive polling intervals, negative settling
  intervals and noncallable clocks.
- Clarify startup priming, one-shot event consumption, error handling and trust
  boundaries in README.md.

## Verification

The existing 11 tests are retained. Four additional tests cover invalid inputs,
explicit root scope, single-string options and mutable input isolation.
Python 3.13.5: 15 tests passed, 91 statements and 40 branches, 100% coverage.
Python 3.14 and hosted CI verification are pending.

## Integration decisions deferred

The monitor remains single-root, single-threaded and dependency-free. Consumers
own notifications, process replacement, resource shutdown, bytecode freshness,
coordinating multiple roots, and retry policy after a failed restart. The
settling period is heuristic and cannot guarantee a complete deployment.
Neither display application is changed by this archive.
