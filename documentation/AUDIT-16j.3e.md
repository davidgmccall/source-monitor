# Phase 16j.3e — Security and performance audit

No runtime or test implementation changes are included. Run the regression suite,
then `bash source-monitor_audit.bash dist/development-8hGI2b0R` against the
previously built development distributions. The audit uses the existing Bandit,
Gitleaks and pip-audit executables and the dedicated Pushover build environment.
Override `AUDIT`, `GITLEAKS`, `BUILD_PYTHON` or `PYTHON` if needed.

- Snapshot all Git-visible files without staging them. Reject links, special
  files and unexpected generated/private paths. Scan the runtime, benchmark and
  distribution verifier with Bandit; scan all copied files and Git history with
  Gitleaks, with redaction and no fingerprint exclusions.
- Audit the installed build environment and the exact installed coverage version.
  This checks the tools needed by this project, not all unrelated packages in the
  primary Python environment. The distribution has no external runtime dependencies.
- Verify the existing checksum manifest, strict archive-member allowlists,
  package metadata and byte equality with current packaged inputs. Copy only
  approved member bytes into a private temporary directory for secret scanning.
  Do not install or execute anything from an unverified archive.
- Measure 100 full scans and 100,000 throttled polls of a synthetic tree with
  500 monitored and 500 ignored files. Use a simulated monotonic clock; there
  are no sleeps, notifications, or restarts. Measure traced allocation growth
  across two 200-scan windows and compare Linux file-descriptor counts. The
  allocation guard allows up to 256 KiB steady-state growth; timing is reported,
  not used as a machine-independent pass threshold. Tracemalloc measures Python
  allocations rather than whole-process RSS; initial caches are reported separately.

## Local preparation results (Python 3.13.5)

23 regression tests passed; 91 statements and 40 branches, all covered.
The verifier passed on the earlier local smoke-build distributions and matched
current packaged inputs. The supported Python 3.14.4 development distributions
remain on the user's machine and must be verified there. The Bash script passed
syntax checking; Bandit, Gitleaks and pip-audit were unavailable locally, so
no security scan result is claimed for this phase yet.

Representative measurement: median 7.723 ms, p95 9.434 ms, maximum 19.571 ms;
throttled poll 0.122 microseconds, estimated scan wall-time duty cycle 0.154%.
The first traced 200 scans retained approximately 3.8 MB; diagnostic snapshots
attributed the allocation to Python 3.13 pathlib internals. The next 200 scans
retained only 64 additional bytes and descriptors remained 4 -> 4. This is not
proof of absence of leaks on other Python versions or on network storage.

The monitor's metadata approach does not detect transient changes entirely
between scans, and a quiet interval does not guarantee a deployment is complete.
Application-specific integration must still address cache freshness and restart
failure handling. No automatic application restart is enabled by these tools.
