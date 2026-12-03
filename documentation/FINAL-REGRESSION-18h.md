# Phase 18h — Final regression and security verification

Date: 2026-12-03
Verified development commit: `e91a2f4b64d40ef43a32580401a5fe447b285a52`.
Local interpreter: Python 3.14.4 on Linux.

## Regression

- 24 tests passed.
- 91 production statements and 40 branches: 100% coverage, no missing statements or partial branches.
- GitHub Actions and GitLab CI: successful, with Python 3.13 and 3.14 packaging and reproducibility gates (GitLab confirmed by maintainer).

## Security and performance

- Bandit: no findings in the scanned scope.
- Gitleaks: no findings in scanned working-tree snapshot, history or distributions.
- pip check: no broken requirements.
- pip-audit: no known vulnerabilities in audited packages.
- The build environment and pinned coverage dependency were audited; advisory pip-audit warnings did not cause failure.
- Benchmark: 500 monitored and 500 ignored files; median 9.505 ms, p95 10.548 ms, maximum 13.795 ms. Throttled poll 0.168 us/call; sustained retained allocation growth 32 bytes; descriptors 4 to 4. Growth guards passed.

## Reproducibility

Two independent local packaging builds passed the permanent verifier, including SHA-256 manifest validation and byte-for-byte wheel and source archive comparisons. Both CI services enforce independent repeat builds and cross-Python-version comparisons. Cross-host comparison remains a separate operation.

## Repository verification

The main branch matched on GitHub and GitLab at the verified development commit. All published annotated release tag objects and peeled commits matched between mirrors.
Source Monitor release v1.0.0 remains unchanged (tag object 07a9622e3db33af8657194bf035f2051d7012149; commit e4adf8029a69a499c33e40ad3a8850c651cacf30). A local untracked diagnostic log appeared in the repository verification; the subsequent audit log reported no status entries.

## Conclusion

Phase 18 technical acceptance checks passed on the verified development revision. No application source, runtime dependencies, package versions or published release assets are changed by this report. This documentation commit changes the Git timestamp used for subsequent builds, so its artifacts will have new checksums. Synchronize the report commit to both mirrors and require green CI before closing the phase.

See [REPRODUCIBLE-BUILDS-18.md](REPRODUCIBLE-BUILDS-18.md) for the ongoing release checklist and reproducibility limits.
