# Phase 18 — Reproducible distributions

## Scope and recorded verification

Linux x86_64, Python 3.13 and 3.14. The existing wheel and source distribution
allowlists, isolated installation tests and credential scans remain mandatory.
Phase 18d established identical independent local builds. Phase 18e compared
local and CI distributions; Phase 18f added mandatory repeat-build and
cross-Python-version comparisons on both hosting services. Local verification
and GitHub Actions passed, and the maintainer confirmed green GitLab pipelines.

Phase 18f verification commit: `9b09b5db025ff91042c5ed5751f5f6985a089355`.

## Build environment

Run from a trusted, clean checkout of the intended commit. The packaging script
derives SOURCE_DATE_EPOCH from the checkout's Git commit timestamp, exports
TZ=UTC and LC_ALL=C, and uses fresh temporary build environments and allowlisted
inputs. It pins pip 26.3 and setuptools 84.2.1, build 1.6.1, packaging 26.4 and pyproject_hooks 1.3.3.
Gitleaks 8.30.1 is downloaded and checked against its pinned SHA-256 digest.
Network access is required for tool downloads; build/install steps use the
prepared local wheelhouse where applicable.

Wheel timestamps are controlled by SOURCE_DATE_EPOCH. The source archive
normalizer rewrites tar ordering, timestamps, permissions, ownership and gzip
metadata without changing member payloads. It rejects unexpected member types,
duplicate names and noncanonical paths, and checks normalization idempotence.
The normalized archive is checked by the existing distribution verifier.

## Local verification

```bash
git status --short
git diff --check
bash -n packaging_ci.bash
bash -n verify_reproducibility.bash
bash verify_reproducibility.bash
```

Use the intended Python 3.13 or 3.14 interpreter as python3 on PATH. Both builds
must complete successfully. The verifier discovers the two freshly generated
artifact directories from the packaging logs, checks their exact file sets and
SHA256SUMS entries, and compares the wheel and source archive bytes. A nonzero
exit is a failure. Successful runs print PASS: reproducibility verified.

To compare two existing artifact sets, including extracted CI downloads:

```bash
bash verify_reproducibility.bash /path/to/first /path/to/second
```

Each directory must contain exactly one SHA256SUMS manifest in its directory
tree; its containing directory must contain the expected wheel, source archive
and manifest only. The verifier uses the version in the checkout's pyproject.toml.

## Continuous integration

Each hosting service runs packaging on Python 3.13 and 3.14, with two independent
audited builds per version. Only one verified set per version is uploaded.
A separate reproducibility job downloads both sets and compares them. Any build
or comparison failure fails the pipeline. Ordinary regression, coverage and
security checks remain separate and must also pass.

For cross-host verification, download the packaging artifacts from successful
GitHub and GitLab runs for the same commit, extract each into a separate
directory, and compare the sets using the two-directory command above.
CI does not automatically compare artifacts between hosting services.

## Release checklist

1. Prepare the intended version, changelog and release documentation; commit all
   changes, including README changes. Ensure the working tree is clean.
2. Run the regression suite, coverage gate and full local security audit.
3. Run the independent-build verifier. Record the commit and artifact checksums.
4. Synchronize the same commit to both mirrors and require green test, packaging
   and reproducibility jobs on both services.
5. Compare the GitHub and GitLab artifact sets with the verified local artifacts.
   Verify SHA256SUMS in the selected release directory:
   `(cd /path/to/verified-artifacts && sha256sum -c SHA256SUMS)`.
6. Create the new release tag on the verified commit and push it to both mirrors.
   Publish the same verified wheel, source archive and SHA256SUMS to both release
   pages. Do not rebuild from a different commit or replace historical assets.
7. Verify the published downloads and run public Git installation checks using
   `verify_git_install.bash` for the intended release and supported Python versions.

## Limits

The demonstrated guarantee concerns audited distribution bytes for the same
commit and compatible pinned build toolchains on tested Linux environments.
Commit timestamps and packaged README content change when new commits are made;
checksums need not match older commits or pre-Phase-18 release assets. Python
patch releases, compression implementations and future build tools may affect
bytes; investigate mismatches rather than weakening the checks. Ordinary pip
source builds are not guaranteed byte-identical to the audited wheel. Checksums
detect differences, not publisher authenticity, and reproducibility does not
replace security review. Existing release tags and published assets are unchanged.
