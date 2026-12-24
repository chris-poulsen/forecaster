---
description: Record a technical or data decision in docs/decisions. Use when a design choice is made or reversed, or when asked to document why something was done.
---

# Record a decision

1. Read `docs/decisions/README.md` and take the next number.
2. Create `docs/decisions/NNNN-short-title.md` with these parts, in under a page:
   - **Status:** Proposed or Accepted, with the month
   - **Context:** the problem and the facts that mattered
   - **Decision:** what we chose, stated directly
   - **Consequences:** what gets easier, what gets harder and what we gave up
3. Mark it Accepted only if the repository owner has agreed. Otherwise use Proposed.
4. If it replaces an earlier decision, change that file's status to "Replaced by NNNN" and leave the rest as it was.
5. Add it to the table in `docs/decisions/README.md`.
