# Phase 17 — Public Git installation verification

Recorded local results, 2026-12-03, Linux, Python 3.14.4, using the initial
combined Phase 17 verification script: four installations for this project
passed, with no failures (eight total across both projects).

| Reference | GitHub | GitLab | Resolved commit on both |
| --- | --- | --- | --- |
| Default branch | PASS | PASS | `0dc6900059246000c4d702170824d4e2a519dd80` |
| v1.0.0 | PASS | PASS | `07a9622e3db33af8657194bf035f2051d7012149` |

Fresh virtual environments confirmed the installed distribution version,
module location, public API import, no declared runtime dependencies and
successful pip check.
Wheel hashes differed across independent builds; reproducibility was not
established. These results do not establish anonymous access independently
of the original machine's Git credential settings.

## Repeatable release verification

After publishing and synchronizing both mirrors and their tags, run:

```bash
PYTHON=python3.13 bash verify_git_install.bash all both
PYTHON=python3.14 bash verify_git_install.bash all both
```

Use `main` or `release` and `github` or `gitlab` for narrower checks.
The script reads the expected version from the local pyproject.toml;
use a checkout matching the published version. It uses HTTPS and disables
Git credential helpers and interactive prompts, isolates HOME and XDG state,
and removes temporary environments on exit. It requires network access
and a reachable build dependency index. Run separately from ordinary CI.
The new standalone script must itself be verified; prior results above
were obtained with the combined script, not this revision.

No application code, package versions or release tags changed.
