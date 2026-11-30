# Phase 16j.3g.1 — Version 1.0.0 release preparation

The development packaging CI passed on Python 3.14.4, including all 23 source
and installed-wheel tests, 100% statement and branch coverage, distribution
allowlists, secret scans, offline installation and uninstallation.

This phase changes only release metadata and documentation. The public API,
monitor implementation, tests, packaging CI and audit tools are unchanged.

## Release gates

- Run source regression and coverage checks.
- Run `bash packaging_ci.bash` to build and verify version 1.0.0. Record the
  exact output directory printed by that successful run; do not substitute a
  fresh build or any previous development distributions.
- Run `bash source-monitor_audit.bash ARTIFACT_DIRECTORY` against that exact
  directory. Record the two SHA-256 digests and retain the checksum manifest.
- Before committing, verify the final distributions against the exact staged
  source and scan the staged tree. Commit only the reviewed files.
- Push main to both remotes, verify all eight hosted CI jobs, then tag the
  audited commit. Publish the exact audited wheel, sdist and SHA256SUMS on
  both hosts, and download and compare every asset.

No tag, commit, publication or application integration is performed by this
incremental archive. Full release verification is a prerequisite for
integration into Holiday Display and Picture-frame.
