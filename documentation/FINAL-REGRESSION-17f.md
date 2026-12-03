# Phase 17f — Final regression and security verification

Date: 2026-12-03

## Results

The maintainer reported that the final local regression, 100% coverage,
packaging and security commands completed successfully, including the
Source Monitor audit after correcting the artifact-directory selection
command. The two permanent public Git installation scripts each reported
four passing tests and no failures. The earlier combined verification
also reported eight passing tests on Python 3.14.4.

| Check | Result |
| --- | --- |
| Public GitHub and GitLab default-branch installation | PASS |
| Public GitHub and GitLab tagged-release installation | PASS |
| Permanent credential-isolated verification script | PASS (maintainer reported) |
| Local regression and coverage checks | PASS (maintainer reported) |
| Local packaging and security audit | PASS (maintainer reported) |
| GitHub Actions on verified HEAD | Success |
| GitHub/GitLab HEAD and release tag comparison | Identical |
| GitLab CI | Not independently confirmed |

## Verified Git references

Both public mirrors reported identical references before this
documentation commit:

- HEAD: `e65db817ff977e7d0d5f49b4b2bbb833e2ddf57e`
- Annotated tag v1.0.0: `07a9622e3db33af8657194bf035f2051d7012149`
- Dereferenced tag commit: `e4adf8029a69a499c33e40ad3a8850c651cacf30`


The earlier Phase 17 installation record lists the ref identifiers printed
by pip. The explicit SSH ref comparison above distinguishes annotated
tag objects from the commits they reference.

## Closure

No application code changes, version bump or release retagging are
required. The local acceptance checks and public installation verification
are complete. The final documentation commit must be synchronized to
GitLab, and the resulting CI status should be checked on both hosts.
The local audit results are maintainer-reported; raw complete audit logs
were not independently inspected for this record.

See [Phase 17 installation verification](GIT-INSTALL-17.md) for the
repeatable installation procedure.
