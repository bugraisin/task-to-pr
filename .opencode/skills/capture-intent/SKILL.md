---
name: capture-intent
description: Infer observable outcomes from a short request, preserving explicit constraints.
---
Use the Jira summary, description, acceptance field and any operator notes together. A single short sentence is enough to draft an intent. Use clarifications as refinements. Do not interview the user or ask them to restate the ticket.

- Derive at least one testable outcome with a stable AC-1, AC-2, ... identifier. Infer the smallest behavior consistent with the request. Preserve existing behavior outside it.
- Keep explicit constraints, units and boundary values verbatim. Put inferred choices under assumptions, separate from stated requirements. Prefer reversible choices and existing conventions. Never invent a protocol value, authorization, deadline or external fact.
- Default questions to []. Only mention a material unresolved conflict if a conservative option cannot resolve it. Still supply a useful draft. No answer is required.
- Never infer consent to expand scope or publish a change.
