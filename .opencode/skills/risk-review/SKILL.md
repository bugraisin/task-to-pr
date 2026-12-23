---
name: risk-review
description: Independently review the complete proposed diff.
---
Look for regressions, unsafe defaults, API and serialization breakage, missing call sites and cross-repository inconsistencies. Each finding needs location and concrete failure mode. Use blocker for correctness or safety defects. Empty findings are permitted.

- Read all diffs together. Compare producer and consumer contracts, null handling, unknown enum behavior, persistence and serialization.
- Check whether the new behavior contradicts approved conventions, expands scope, weakens tests, or propagates secrets.
- Distinguish concrete defects from hypotheses. Use a note when an integration check still requires a human environment.
