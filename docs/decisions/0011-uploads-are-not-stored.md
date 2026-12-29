# 11. Uploads are not stored

**Status:** Accepted, December 2026

## Context

An organization wants to forecast its own figures. Accounts would let it come back to them, but need
sign-in, storage, deletion and legal terms before anyone has asked for the tool.

## Decision

- An upload is read in memory and kept only in the visitor's session. It is never written to
  Databricks, a cache, a log or this repository.
- The person downloads a file that holds their figures and every version of the forecast, and opens
  it again to continue.
- Only totals or averages are accepted. A file with columns such as names or emails, or cells that
  look like emails or phone numbers, is refused.
- A saved file may have been edited, so every part is checked on opening, and its text can hold no
  links or images.

## Consequences

- Nothing has to be secured, exported or deleted, and a lost file cannot be recovered.
- The check for records is a safeguard, not a guarantee. An unusual column name can pass, though
  only the chosen date and number columns are used or saved.
- The figures do pass through the app's host, which the page says.
- An upload leaves the app only if the person asks Claude to assess it
  ([decision 14](0014-claude-suggests-tests-decide.md)).
- Errors about an upload log only their type, because their text can quote the file.
