# Phase 16j.3c — Standard Python packaging

- Distribution: `dgm-source-monitor`; import: `source_monitor`.
- Development version: `1.0.0.dev0`; planned release: `1.0.0`.
- Setuptools build backend, minimum 84.1.0, aligned with Pushover.
- Python >=3.13; target validation on 3.13 and 3.14.
- Explicit single-package selection; no runtime dependencies or console entry point.
- Source distribution explicitly includes the two Python modules, packaging
  metadata, README and MIT license; generated setuptools metadata is expected.
- No changes to monitor source, tests, or consumer projects.

Use a dedicated approved build environment and build without isolation to reuse
its pinned, audited tools. Inspect both distributions and test wheel installation
outside the checkout. A development build is not a release artifact. Full
packaging security, CI and release verification remain subsequent phases.
