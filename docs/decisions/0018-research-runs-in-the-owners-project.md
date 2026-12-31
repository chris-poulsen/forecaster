# 18. Research runs in the owner's Claude project

**Status:** Accepted, December 2026

## Context

Sizing an assumption takes research. A research job started by the app would need an API key and cost money for each question. The owner is the only person who asks for research today, and already has a Claude plan. A Claude plan may not be used to serve an app's visitors ([terms](https://code.claude.com/docs/en/legal-and-compliance), read 31 December 2026).

## Decision

- The owner asks for research in the Claude project, under their own plan. A skill in this repository says how it is done.
- Answers are files in a pull request, kept apart from the proposal, so research never ends or changes an approval.
- A job on GitHub, with no AI and no key, opens each source and looks for the quoted words.
- The app only shows what to ask for. **Assess with Claude**, which any visitor can press, keeps using an API key.

## Consequences

- No cost for each question, and every answer is reviewed and kept in Git.
- Research cannot start from the app, and nobody but the owner can ask for it.
- The check proves that words are on a page, not that they support the number. The person still judges that.
- If others need research, it can move to a paid job that writes the same files.
