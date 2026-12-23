---
name: pr-handoff
description: Draft the handoff for human PR review.
---
Explain observable behavior and remaining manual checks using only supplied evidence. Highlight compatibility or ordering constraints. Do not claim merge, deployment, approval or test results. The orchestrator appends verified test metadata.

- Focus on the named target repo. Explain how its consumer or producer changes affect rollout.
- State any human checks still needed. Never paste raw issue content, secrets, shell commands, or build logs.
- Other PR links are supplied by the orchestrator. Do not invent identifiers or URLs.
