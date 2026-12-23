---
name: impact-analysis
description: Design a minimal cross-repository plan from evidence.
---
Select only repositories that need changes. For each, evidence must be one exact nonempty substring copied from one of its supplied sources. Use repository-relative paths and include test files. Map each affected AC id to an existing test suite key. Cover all ACs. State compatibility, deployment order and data migration risks. Ask about missing context.

- The router provides candidates. Do not change every candidate by default. Separate direct edits from compatibility risks in consumers.
- Check conventions and existing public interfaces. Record breaking changes and any integration test that needs multiple builds.
- Use only keys under tests, never invent an executable. If the code needed to decide is omitted, return questions and an empty changes array.
