---
description: Suggest a new public data source for a person to approve before it loads. Use when asked to find, propose or suggest data that might improve a forecast.
---

# Suggest a data source

A suggestion is one TOML file in `src/forecaster/suggestions/library/`. Copy an existing one. A
person approves it in the app, so write for someone who is not technical.

Suggest it only if you can answer all four with evidence:

1. **Public.** An `https` file on a `.gov` site that anyone can download with no key or sign-in.
2. **Free to reuse.** Read the current terms. If they forbid our use or are unclear, do not
   suggest it. Record what they allow and the date you read them.
3. **No personal data.** Totals by state and period only. Look at the file itself.
4. **Likely to help a forecast.** Say which forecast and why. Say plainly if it is untested.

Then:

- Download the real file and check the column definitions before naming columns. Check which date
  each figure refers to, how late it is published, and what zeros mean.
- Do not commit the file. Test with a few made-up rows.
- Add it to the table in `docs/data-sources.md`.
- Do not approve it, and do not add it to `SOURCES`. That is the person's choice.
- Do not suggest again what someone turned down, unless something has changed. Ask what was said.

The reader handles weekly or monthly counts by state in one CSV file. For anything else, say what
is needed and ask before extending it.
