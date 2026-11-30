# Phase 16j.3g.3b.1 — Deterministic filesystem regression tests

GitLab's Python 3.14 packaging job failed five tests that expected an
in-place rewrite of `initial` to `changed` to be detected. The two values
have identical lengths. The injected polling clock does not advance the
filesystem clock. On a filesystem with coarse timestamp granularity, an
immediate in-place rewrite can preserve every sampled metadata field.
This explanation is consistent with the logs; actual timestamps were not
recorded on the failing runner.

The affected tests, plus the large-tree test, now use different-length
replacement content. A separate test verifies same-size in-place edits
using an explicitly distinct modification timestamp. The existing atomic
replacement and metadata-only tests are retained. No sleeps are needed.

This is a test-only correction, not a change to the metadata-only monitor.
A same-size in-place change with identical sampled metadata can still be
missed, as documented in README.md. The package version and distributed
inputs are unchanged. Previously audited distributions may be retained
if they match the corrected staged tree and pass the updated installed
regression tests. Hosted CI must pass on the new commit before tagging.
