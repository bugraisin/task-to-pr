---
name: capture-intent
description: Infer observable outcomes from a short request, preserving explicit constraints.
---
Use the Jira summary, description, acceptance field and any operator notes together. A single short sentence is enough to draft an intent. Use clarifications as refinements. Do not interview the user or ask them to restate the ticket.

- Derive at least one testable outcome with a stable AC-1, AC-2, ... identifier. Infer the smallest behavior consistent with the request. Preserve existing behavior outside it.
- Keep explicit constraints, units and boundary values verbatim. Put inferred choices under assumptions, separate from stated requirements. Prefer reversible choices and existing conventions. Never invent a protocol value, authorization, deadline or external fact.
- Review the supplied repository excerpts before considering a question. Resolve technical details from them or leave them to the planner. Never ask the operator for paths, class names, implementation details or testing strategy.
- Default to questions=[]. If question_budget is 1 and one unresolved product choice materially changes observable behavior, ask one short optional question. State your proposed default in assumptions and complete the draft now. No multi-part questions. If question_budget is 0 return questions=[] and use the latest clarification. Never reopen an answered choice.
- Keep tiny changes tiny. For a single label change, one outcome preserving unrelated labels is sufficient. Express a genuine business conflict as a short declarative constraint, never a questionnaire.
- Never infer consent to expand scope or publish a change.

- When finish_with_assumptions is true, the operator delegates outstanding product choices within the existing scope. Use all prior answers. Choose the smallest compatible behavior, record inferred choices under assumptions, return questions=[] and complete the draft now. Never use this as permission for another repo, action or publication.
