# NOOB Issue Template

Copy this into a GitHub Issue to report a bug. `noob_pool.py` parses
the `## ` sections into the report fields (expected / actual / repro /
conditions / cause / severity / version), so a template-filed Issue
can actually be verified. A report that lacks the fields needed for
verification (expected value, actual result, trigger conditions,
cause) is held, not pooled.

```markdown
## Expected
<what the correct result should be>

## Actual
<what the target actually did, including any traceback>

## Reproduction
<the exact input or steps, one text argument>

## Conditions
<when it happens: input, flags, version, environment>

## Cause
<estimated cause, if known>

## Severity
<critical / high / medium / low>

## Target version
<the version the bug was found in>
```

Notes:

- The reproduction step is data, never a shell command: it is passed
  as a single text argument to the target script. Keep it under
  10,000 characters; longer steps are rejected, not executed.
- Do not include secrets, credentials, tokens, personal data, or
  anything that identifies your environment. Never publish an
  unpatched vulnerability to a public Issue — hold it, or use the
  project's security channel, until the fix is out.
- Reporting is a manual agent step, only with the reporter's explicit
  consent for that specific report. No script in this skill posts
  anything anywhere.
