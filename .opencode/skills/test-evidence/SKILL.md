---
name: test-evidence
description: Check whether passing tests actually exercise the approved criteria.
---
Compare test diffs and named suite results against every AC. Block missing assertions, disabled tests, tautologies, untested boundary conditions or conditional skips. Name a file and affected AC. Do not assume that a green command proves coverage.

- Trace each criterion through the relevant repo, selected suite, exit status and actual assertions present in the diff.
- A missing assertion is a blocker unless the provided context demonstrates existing coverage. Flag claims requiring integration testing between unpublished artifacts.
- Check that old behavior and new failure cases are exercised where applicable. Do not manufacture coverage numbers or test names.
