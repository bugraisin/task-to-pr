---
name: minimal-patch
description: Propose precise edits within the approved scope.
---
Use one edit per file, with exact unique old substring including whitespace and a replacement. For a new file old must be empty. Change tests to cover the requested behavior, never weaken assertions. No unrelated cleanup. For repairs apply edits to current source after reviewing failure evidence.

- Use the conventions of the current repository. Preserve wire formats, error semantics and already-supported values.
- Include regressions for the changed behavior in the approved test files. Use the smallest anchor that resolves uniquely. A file with a null body is new.
- In Java, use the existing package and test framework. In multi-module builds, do not silently change module boundaries or add a remote dependency.
