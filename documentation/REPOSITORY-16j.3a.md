# Phase 16j.3a — Independent source-monitor repository

The source monitor and unit tests are carried over unchanged from Phase 16j.2.
The previous archive was never applied to either display application. The two
applications therefore need no cleanup and will later import one installed
package rather than keeping duplicate implementations.

This bootstrap introduces README, MIT license consistent with the companion
projects, ignore rules, a coverage configuration and an executable test runner.
No application-specific code, configuration, credentials or restart policy is
included. The Phase 16j.2 document records historical development context; its
proposed duplicate installation and integration sequence are superseded here.

The planned distribution name is `dgm-source-monitor`; import name is
`source_monitor`. The planned initial release is v1.0.0. Public API review,
packaging, security review, Python 3.14 validation, CI and release are subsequent
phases. No hosted repository or tag is created by this archive.
