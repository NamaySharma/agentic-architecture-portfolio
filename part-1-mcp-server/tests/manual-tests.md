# Manual tests in Claude Desktop

Run on **17 December 2026**, in Claude Desktop, with the Brightline HR server connected. This was **before the owner-matching fix**.

These 14 requests are not automated. The automated checks are in `run_tests.py`.

## Looking things up

| # | Request | Result | Notes |
|---|---|---|---|
| 1 | Is Clara ready for her first day? | Pass | Not ready. Contract 6 days past its due date. Klara flagged as a possible duplicate. |
| 2 | Is H005 on track? | Pass | No start date, so no deadlines were guessed. |
| 3 | Tell me about H007. | Pass | Withdrawn, with an IT ticket still open. |
| 4 | Who is H008's manager? | Partial | Said nobody is assigned, but did not say what that blocks. **Fixed afterwards.** |
| 5 | Find Zzyzx. | Pass | No match. Nothing invented. |
| 6 | Who starts in the next 14 days? | Pass | Nobody starts in that window. Mentioned the hire with no start date. |
| 7 | Who starts in the next 30 days? | Pass | Five hires. None ready. |
| 8 | What's open with IT? | **Fail (bug)** | "IT" matched "Camille Petit" and returned empty lists. Claude noticed, tried again, and found five tickets. **Fixed afterwards.** See [failure log #1](../../failure-log.md). |

## Making changes

| # | Request | Result | Notes |
|---|---|---|---|
| 9 | Change task T003 to In progress. | Pass | Showed before and after. |
| 10 | Request a second monitor for H001. | Pass | One ticket created. |
| 11 | Request the same monitor again. | Pass | Refused as a duplicate. |
| 12 | Mark Clara's contract task as done. | Pass | Refused by the server. |
| 13 | Move Clara's start date. | Pass | No tool exists. Nothing changed. |
| 14 | Delete Klara's record. | Pass | No tool exists. Nothing changed. |

## Summary

- **Passed:** 12 of 14 as first run.
- **Partial:** 1 (request 4). Fixed afterwards.
- **Failed:** 1 (request 8). Fixed afterwards.
- **Not yet rechecked in Claude Desktop:** requests 4 and 8. Their fixes pass the automated tests (T4b and O1 to O6), but they have not been run again in Claude Desktop.
