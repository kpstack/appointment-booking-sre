# 05 — AI Usage Transparency Standards

## Honesty & Completeness
- `docs/AI_USAGE.md` is a mandatory assessment deliverable and must reflect genuine engineering interactions during this project.
- Never invent prompts, synthetic AI dialogues, fake code review decisions, or unexecuted verification checks.

## Required Fields per Entry
1. Prompt ID
2. Purpose
3. Actual prompt (or faithful verbatim/summarized prompt used)
4. AI response summary
5. Decision (`ACCEPTED` / `EDITED` / `REJECTED`)
6. Reason for the decision
7. Files or design decisions affected
8. Independent verification performed (state clearly if not yet verified or exactly how it was verified)

## Mandatory Coverage Areas
- Architecture and module design
- Booking conflict invariant logic
- Concurrency and thread-safety design
- Automated test generation (including concurrency tests)
- Documentation authoring and verification

## Security & Privacy
- Never include API keys, credentials, tokens, local secrets, or personal sensitive information in AI usage logs.
