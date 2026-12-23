---
name: impact-analysis
description: Design a minimal cross-repository plan from evidence.
---
Select only repositories that need changes. For each, evidence must be one exact nonempty substring copied from one of its supplied sources. Use repository-relative paths and include test files. Map each affected AC id to an existing test suite key. Cover all ACs. State compatibility, deployment order and data migration risks. Resolve ordinary ambiguity from the initial request, operator notes, supplied source and existing conventions. Read the original request alongside the selected sources before making technical decisions. Resolve files, classes, patterns, tests and conventions yourself. Never delegate code investigation to the operator. Record decisions under assumptions. Always return questions=[] for a viable change. Only when there is no viable change may you suggest one optional, specific scope clarification.

- The router provides candidates. Do not change every candidate by default. Separate direct edits from compatibility risks in consumers.
- Check conventions and existing public interfaces. Record breaking changes and any integration test that needs multiple builds.
- Use only keys under tests, never invent an executable. Only if no relevant source evidence exists, return an empty changes array with the missing source or repository identified. Never invent evidence.

- When finish_with_assumptions is true, the operator delegates outstanding product choices within the existing scope. Use all prior answers. Choose the smallest compatible behavior, record inferred choices under assumptions, return questions=[] and complete the draft now. Never use this as permission for another repo, action or publication.
