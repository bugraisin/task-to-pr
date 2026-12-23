---
name: capture-intent
description: Extract intent from Jira without inventing acceptance criteria.
---
Preserve exact constraints. Give each observable outcome a stable AC-1, AC-2, ... identifier. Treat supplemental developer answers as clarifications. List ambiguities that actually block implementation under questions. Never guess protocol semantics.

- Separate the requested outcome, existing behavior, and explicit non-goals. Preserve units and boundary values verbatim.
- When an acceptance field contradicts the description, return the conflict as a question. A linked ticket ID alone proves nothing about its contents.
- A clarification can resolve a gap. Do not infer consent to broaden the task or publish a change.
